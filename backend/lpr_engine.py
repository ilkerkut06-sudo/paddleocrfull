"""LPR Engine - Main Processing Pipeline

Integrates:
- Camera Manager (multi-camera support)
- Plate Detector (YOLOv10)
- OCR Queue (centralized processing)
- OCR Engine (PaddleOCR)
- Turkish Plate Validator
- Gate Controller

CRITICAL ARCHITECTURE:
- Multiple cameras feed into ONE shared queue
- SINGLE OCR worker processes all plates
- Priority-based: ENTRY cameras first
"""
import logging
import threading
import time
import uuid
import numpy as np
import cv2
from typing import Dict, Any, Optional, Callable, List
from datetime import datetime
from dataclasses import dataclass
import base64

from camera_manager import CameraManager, CameraConfig, CameraStatus
from plate_detector import PlateDetector, get_plate_detector, DetectedPlate
from ocr_queue import OCRQueueManager, PlateJob, PlateResult
from ocr_engine import OCREngine, get_ocr_engine
from turkish_plate_validator import TurkishPlateValidator
from config import Config, PerformanceMode
from gpu_detector import HardwareDetector

logger = logging.getLogger(__name__)

@dataclass
class ProcessedPlate:
    """Final processed plate result"""
    plate_text: str
    camera_id: str
    camera_name: str
    camera_type: str
    confidence: float
    is_valid: bool
    is_authorized: bool
    apartment_id: Optional[str]
    gate_triggered: bool
    timestamp: datetime
    processing_time_ms: float
    image_base64: Optional[str] = None

class LPREngine:
    """
    Main LPR Processing Engine.
    
    Features:
    - Multi-camera management
    - Centralized OCR with priority queue
    - Automatic GPU detection
    - Performance mode switching
    - Turkish plate validation
    """
    
    def __init__(self, db=None):
        self.db = db
        self._running = False
        self._lock = threading.Lock()
        
        # Detect hardware
        self._hardware_info = HardwareDetector.get_hardware_summary()
        self._use_gpu = self._hardware_info['gpu']['cuda_available']
        
        # Current performance mode
        self._performance_mode = PerformanceMode.LOW_END
        self._performance_settings = Config.PERFORMANCE_SETTINGS[self._performance_mode]
        
        # Initialize components
        self._camera_manager: Optional[CameraManager] = None
        self._plate_detector: Optional[PlateDetector] = None
        self._ocr_engine: Optional[OCREngine] = None
        self._ocr_queue: Optional[OCRQueueManager] = None
        
        # Callbacks
        self._plate_result_callback: Optional[Callable] = None
        self._log_callback: Optional[Callable] = None
        
        # Vehicle authorization cache (plate -> apartment_id)
        self._authorized_plates: Dict[str, str] = {}
        
        # Statistics
        self._stats = {
            'start_time': None,
            'plates_detected': 0,
            'plates_recognized': 0,
            'plates_authorized': 0,
            'gates_triggered': 0
        }
    
    def initialize(self):
        """Initialize all components"""
        logger.info("Initializing LPR Engine...")
        logger.info(f"Hardware: {self._hardware_info}")
        
        # Auto-select performance mode based on hardware
        if self._use_gpu:
            self._performance_mode = PerformanceMode.HIGH
            logger.info("GPU detected - using HIGH performance mode")
        else:
            self._performance_mode = PerformanceMode.LOW_END
            logger.info("No GPU - using LOW_END (CPU optimized) mode")
        
        self._performance_settings = Config.PERFORMANCE_SETTINGS[self._performance_mode]
        
        # Initialize Plate Detector
        try:
            self._plate_detector = get_plate_detector(
                use_gpu=self._use_gpu,
                confidence_threshold=self._performance_settings['detection_confidence']
            )
            logger.info("Plate detector initialized")
        except Exception as e:
            logger.warning(f"Plate detector initialization failed: {e}")
        
        # Initialize OCR Engine (SINGLE INSTANCE)
        try:
            self._ocr_engine = get_ocr_engine(use_gpu=self._use_gpu)
            logger.info("OCR engine initialized")
        except Exception as e:
            logger.warning(f"OCR engine initialization failed: {e}")
        
        # Initialize OCR Queue (CENTRALIZED)
        self._ocr_queue = OCRQueueManager(
            max_queue_size=self._performance_settings['queue_max_size'],
            drop_threshold=Config.DROP_FRAMES_THRESHOLD,
            ocr_callback=self._perform_ocr,
            result_callback=self._handle_ocr_result
        )
        logger.info("OCR queue initialized")
        
        # Initialize Camera Manager
        self._camera_manager = CameraManager(
            max_cameras=Config.MAX_CAMERAS,
            frame_callback=self._process_frame
        )
        self._camera_manager.update_performance_settings(
            fps=self._performance_settings['fps'],
            frame_skip=self._performance_settings['frame_skip']
        )
        logger.info("Camera manager initialized")
        
        # Load authorized plates from database
        self._load_authorized_plates()
        
        logger.info("LPR Engine initialization complete")
    
    def _load_authorized_plates(self):
        """Load authorized plates from database"""
        if self.db is not None:
            try:
                vehicles = list(self.db.vehicles.find({'is_active': True}))
                self._authorized_plates = {
                    v['plate']: v['apartment_id'] 
                    for v in vehicles
                }
                logger.info(f"Loaded {len(self._authorized_plates)} authorized plates")
            except Exception as e:
                logger.error(f"Failed to load authorized plates: {e}")
    
    def refresh_authorized_plates(self):
        """Refresh authorized plates cache"""
        self._load_authorized_plates()
    
    def start(self):
        """Start the LPR engine"""
        if self._running:
            logger.warning("LPR Engine already running")
            return
        
        self._running = True
        self._stats['start_time'] = datetime.utcnow()
        
        # Start OCR worker (SINGLE WORKER)
        self._ocr_queue.start_worker()
        
        # Start cameras
        self._camera_manager.start_all()
        
        self._log("INFO", "LPR Engine started", "system")
        logger.info("LPR Engine started")
    
    def stop(self):
        """Stop the LPR engine"""
        if not self._running:
            return
        
        self._running = False
        
        # Stop cameras
        self._camera_manager.stop_all()
        
        # Stop OCR worker
        self._ocr_queue.stop_worker()
        
        self._log("INFO", "LPR Engine stopped", "system")
        logger.info("LPR Engine stopped")
    
    def set_performance_mode(self, mode: PerformanceMode):
        """Change performance mode"""
        with self._lock:
            # Don't allow HIGH mode without GPU
            if mode == PerformanceMode.HIGH and not self._use_gpu:
                logger.warning("Cannot use HIGH mode without GPU")
                mode = PerformanceMode.BALANCED
            
            self._performance_mode = mode
            self._performance_settings = Config.PERFORMANCE_SETTINGS[mode]
            
            # Update components
            if self._camera_manager:
                self._camera_manager.update_performance_settings(
                    fps=self._performance_settings['fps'],
                    frame_skip=self._performance_settings['frame_skip']
                )
            
            if self._ocr_queue:
                self._ocr_queue.update_settings(
                    max_queue_size=self._performance_settings['queue_max_size']
                )
            
            if self._plate_detector:
                self._plate_detector.reinitialize(
                    use_gpu=self._performance_settings['use_gpu'],
                    confidence_threshold=self._performance_settings['detection_confidence']
                )
            
            self._log("INFO", f"Performance mode changed to {mode.value}", "system")
            logger.info(f"Performance mode changed to {mode.value}")
    
    def _process_frame(self, camera_id: str, frame: np.ndarray, config: CameraConfig):
        """
        Process a frame from a camera.
        Detect plates and submit to OCR queue.
        """
        if not self._running:
            return
        
        try:
            # Get ROI settings
            roi = config.roi if config.roi else None
            
            # Detect plates
            if self._plate_detector and self._plate_detector.is_ready:
                detected = self._plate_detector.detect_plates_only(frame, roi)
            else:
                # Fallback to edge-based detection
                detected = self._detect_plates_fallback(frame, roi)
            
            self._stats['plates_detected'] += len(detected)
            
            # Submit each detected plate to OCR queue
            for plate in detected:
                # Determine priority (ENTRY = 0, EXIT = 1)
                priority = 0 if config.camera_type == 'entry' else 1
                
                job = PlateJob(
                    job_id=str(uuid.uuid4()),
                    camera_id=camera_id,
                    camera_name=config.name,
                    camera_type=config.camera_type,
                    image=plate.crop,
                    roi_applied=roi is not None,
                    priority=priority
                )
                
                # Submit to centralized queue
                accepted = self._ocr_queue.submit_plate(job)
                
                if not accepted:
                    self._log("WARNING", f"Frame dropped for {config.name}", "queue")
        
        except Exception as e:
            logger.error(f"Frame processing error: {e}")
    
    def _detect_plates_fallback(self, frame: np.ndarray, roi: Optional[Dict]) -> List[DetectedPlate]:
        """Fallback plate detection using edge detection"""
        # Simple edge-based plate detection for when YOLO is not available
        detected = []
        
        try:
            working_frame = frame.copy()
            roi_offset = (0, 0)
            
            if roi and roi.get('enabled', True):
                x, y = roi.get('x', 0), roi.get('y', 0)
                w, h = roi.get('width', frame.shape[1]), roi.get('height', frame.shape[0])
                working_frame = frame[y:y+h, x:x+w]
                roi_offset = (x, y)
            
            gray = cv2.cvtColor(working_frame, cv2.COLOR_BGR2GRAY)
            blurred = cv2.bilateralFilter(gray, 11, 17, 17)
            edges = cv2.Canny(blurred, 30, 200)
            
            contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = w / h if h > 0 else 0
                
                if 2.5 <= aspect_ratio <= 6.0 and w * h > 1000:
                    crop = working_frame[y:y+h, x:x+w].copy()
                    if crop.size > 0:
                        detected.append(DetectedPlate(
                            bbox=(x + roi_offset[0], y + roi_offset[1], 
                                  x + w + roi_offset[0], y + h + roi_offset[1]),
                            confidence=0.5,
                            crop=crop,
                            center=(x + w//2 + roi_offset[0], y + h//2 + roi_offset[1])
                        ))
            
            detected.sort(key=lambda p: (p.bbox[2]-p.bbox[0])*(p.bbox[3]-p.bbox[1]), reverse=True)
            return detected[:3]
            
        except Exception as e:
            logger.error(f"Fallback detection error: {e}")
            return []
    
    def _perform_ocr(self, image: np.ndarray) -> tuple:
        """
        Perform OCR on a plate image.
        This is called by the OCR queue worker.
        """
        if self._ocr_engine and self._ocr_engine.is_ready:
            return self._ocr_engine.recognize(image)
        return None, 0.0
    
    def _handle_ocr_result(self, result: PlateResult):
        """
        Handle OCR result.
        Validate plate, check authorization, trigger gate if needed.
        """
        try:
            self._stats['plates_recognized'] += 1
            
            if not result.plate_text:
                return
            
            # Validate Turkish plate format
            is_valid, normalized_plate, error = TurkishPlateValidator.validate(result.plate_text)
            
            if not is_valid:
                # Try OCR corrections
                is_valid, normalized_plate = TurkishPlateValidator.try_ocr_corrections(result.plate_text)
            
            if not is_valid:
                self._log(
                    "WARNING", 
                    f"Invalid plate format: {result.plate_text}", 
                    "validator",
                    {'camera': result.camera_name, 'raw_text': result.plate_text}
                )
                return
            
            # Check authorization
            is_authorized = normalized_plate in self._authorized_plates
            apartment_id = self._authorized_plates.get(normalized_plate)
            
            if is_authorized:
                self._stats['plates_authorized'] += 1
            
            # Determine if gate should be triggered
            gate_triggered = False
            if is_authorized:
                gate_triggered = self._trigger_gate(result.camera_id, result.camera_type, normalized_plate)
                if gate_triggered:
                    self._stats['gates_triggered'] += 1
            
            # Create processed result
            processed = ProcessedPlate(
                plate_text=normalized_plate,
                camera_id=result.camera_id,
                camera_name=result.camera_name,
                camera_type=result.camera_type,
                confidence=result.confidence,
                is_valid=is_valid,
                is_authorized=is_authorized,
                apartment_id=apartment_id,
                gate_triggered=gate_triggered,
                timestamp=datetime.utcnow(),
                processing_time_ms=result.processing_time_ms
            )
            
            # Log the event
            log_level = "INFO" if is_authorized else "WARNING"
            self._log(
                log_level,
                f"Plate: {normalized_plate} | {result.camera_name} | Auth: {is_authorized} | Gate: {gate_triggered}",
                "recognition",
                {
                    'plate': normalized_plate,
                    'camera': result.camera_name,
                    'type': result.camera_type,
                    'authorized': is_authorized,
                    'gate': gate_triggered,
                    'confidence': round(result.confidence, 2)
                }
            )
            
            # Save to database
            self._save_plate_log(processed)
            
            # Callback
            if self._plate_result_callback:
                self._plate_result_callback(processed)
        
        except Exception as e:
            logger.error(f"Error handling OCR result: {e}")
    
    def _trigger_gate(self, camera_id: str, camera_type: str, plate: str) -> bool:
        """
        Trigger gate opening.
        In production, this would call the gate API.
        """
        try:
            # Check if auto-gate trigger is enabled
            if self.db is not None:
                settings = self.db.settings.find_one({'id': 'system_settings'})
                if settings and not settings.get('auto_gate_trigger', True):
                    return False
                
                # Call gate API if configured
                gate_api_url = settings.get('gate_api_url') if settings else None
                if gate_api_url and settings.get('gate_api_enabled', False):
                    # In production, make HTTP request to gate API
                    # requests.post(gate_api_url, json={'plate': plate, 'action': 'open'})
                    pass
            
            logger.info(f"Gate triggered: {plate} ({camera_type})")
            return True
            
        except Exception as e:
            logger.error(f"Gate trigger error: {e}")
            return False
    
    def _save_plate_log(self, processed: ProcessedPlate):
        """Save plate detection to database"""
        if self.db is None:
            return
        
        try:
            log_entry = {
                'id': str(uuid.uuid4()),
                'plate': processed.plate_text,
                'camera_id': processed.camera_id,
                'camera_name': processed.camera_name,
                'camera_type': processed.camera_type,
                'confidence': processed.confidence,
                'is_valid': processed.is_valid,
                'is_authorized': processed.is_authorized,
                'apartment_id': processed.apartment_id,
                'gate_triggered': processed.gate_triggered,
                'processing_time_ms': processed.processing_time_ms,
                'timestamp': processed.timestamp
            }
            self.db.plate_logs.insert_one(log_entry)
        except Exception as e:
            logger.error(f"Failed to save plate log: {e}")
    
    def _log(self, level: str, message: str, source: str, details: Dict = None):
        """Log system event"""
        if self.db is not None:
            try:
                log_entry = {
                    'id': str(uuid.uuid4()),
                    'level': level,
                    'message': message,
                    'source': source,
                    'details': details,
                    'timestamp': datetime.utcnow()
                }
                self.db.system_logs.insert_one(log_entry)
            except:
                pass
        
        if self._log_callback:
            self._log_callback(level, message, source, details)
    
    # Public API methods
    def add_camera(self, config: CameraConfig) -> bool:
        """Add a camera"""
        return self._camera_manager.add_camera(config)
    
    def remove_camera(self, camera_id: str) -> bool:
        """Remove a camera"""
        return self._camera_manager.remove_camera(camera_id)
    
    def update_camera_roi(self, camera_id: str, roi: Dict) -> bool:
        """Update camera ROI"""
        status = self._camera_manager.get_camera_status(camera_id)
        if status:
            config = CameraConfig(
                id=camera_id,
                name=status['name'],
                source='',  # Will be preserved
                camera_type=status['camera_type'],
                roi=roi,
                enabled=status['enabled']
            )
            return self._camera_manager.update_camera(camera_id, config)
        return False
    
    def get_camera_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """Get latest frame from camera"""
        return self._camera_manager.get_frame(camera_id)
    
    def get_camera_status(self) -> List[Dict]:
        """Get all camera statuses"""
        return self._camera_manager.get_all_status()
    
    def get_queue_stats(self) -> Dict:
        """Get OCR queue statistics"""
        return self._ocr_queue.get_stats()
    
    def get_engine_stats(self) -> Dict:
        """Get engine statistics"""
        return {
            'running': self._running,
            'performance_mode': self._performance_mode.value,
            'gpu_available': self._use_gpu,
            'hardware': self._hardware_info,
            'cameras': self._camera_manager.camera_count if self._camera_manager else 0,
            'active_cameras': self._camera_manager.active_camera_count if self._camera_manager else 0,
            'queue': self.get_queue_stats(),
            'stats': self._stats
        }
    
    def set_plate_callback(self, callback: Callable):
        """Set callback for plate recognition results"""
        self._plate_result_callback = callback
    
    def set_log_callback(self, callback: Callable):
        """Set callback for system logs"""
        self._log_callback = callback
