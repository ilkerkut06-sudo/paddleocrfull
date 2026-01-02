"""Plate Detector Module using YOLOv10

Detects license plates in video frames with ROI support.
CPU-optimized with automatic GPU detection.
"""
import logging
import numpy as np
import cv2
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from threading import Lock
import os

logger = logging.getLogger(__name__)

@dataclass
class DetectedPlate:
    """Detected plate information"""
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    confidence: float
    crop: np.ndarray
    center: Tuple[int, int]

class PlateDetector:
    """
    License Plate Detector using YOLO.
    Supports ROI-based detection for CPU optimization.
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls, *args, **kwargs):
        """Singleton pattern"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(
        self,
        model_path: str = None,
        use_gpu: bool = False,
        confidence_threshold: float = 0.5
    ):
        """Initialize plate detector"""
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self._model = None
        self._use_gpu = use_gpu
        self._confidence_threshold = confidence_threshold
        self._model_path = model_path
        self._processing_lock = Lock()
        self._initialized = False
        
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize YOLO model"""
        try:
            from ultralytics import YOLO
            
            # Use default YOLOv8n model for object detection
            # In production, use a fine-tuned license plate model
            model_name = self._model_path or "yolov8n.pt"
            
            logger.info(f"Loading YOLO model: {model_name}")
            
            self._model = YOLO(model_name)
            
            # Set device
            if self._use_gpu:
                try:
                    import torch
                    if torch.cuda.is_available():
                        self._device = 'cuda'
                    else:
                        self._device = 'cpu'
                        self._use_gpu = False
                except:
                    self._device = 'cpu'
                    self._use_gpu = False
            else:
                self._device = 'cpu'
            
            self._initialized = True
            logger.info(f"YOLO model loaded (device: {self._device})")
            
        except Exception as e:
            logger.error(f"Failed to initialize YOLO: {e}")
            self._initialized = False
            raise
    
    def reinitialize(self, use_gpu: bool, confidence_threshold: float = None):
        """Reinitialize with new settings"""
        with self._processing_lock:
            self._use_gpu = use_gpu
            if confidence_threshold is not None:
                self._confidence_threshold = confidence_threshold
            self._initialized = False
            self._model = None
            self._initialize_model()
    
    def detect(
        self,
        frame: np.ndarray,
        roi: Optional[Dict[str, int]] = None
    ) -> List[DetectedPlate]:
        """
        Detect license plates in frame.
        
        Args:
            frame: Video frame (BGR)
            roi: Optional region of interest {x, y, width, height}
            
        Returns:
            List of detected plates
        """
        if not self._initialized or self._model is None:
            return []
        
        with self._processing_lock:
            try:
                # Apply ROI if specified
                roi_offset = (0, 0)
                if roi and roi.get('enabled', True):
                    x = roi.get('x', 0)
                    y = roi.get('y', 0)
                    w = roi.get('width', frame.shape[1])
                    h = roi.get('height', frame.shape[0])
                    
                    # Clip to frame bounds
                    x = max(0, min(x, frame.shape[1]))
                    y = max(0, min(y, frame.shape[0]))
                    w = min(w, frame.shape[1] - x)
                    h = min(h, frame.shape[0] - y)
                    
                    if w > 0 and h > 0:
                        frame = frame[y:y+h, x:x+w]
                        roi_offset = (x, y)
                
                # Run detection
                results = self._model.predict(
                    frame,
                    device=self._device,
                    conf=self._confidence_threshold,
                    verbose=False,
                    imgsz=640  # Standard size for speed
                )
                
                detected_plates = []
                
                for result in results:
                    boxes = result.boxes
                    if boxes is not None:
                        for box in boxes:
                            # Get class - looking for vehicles or plate-like objects
                            cls = int(box.cls[0])
                            conf = float(box.conf[0])
                            
                            # Classes that might contain plates (car, truck, bus, motorcycle)
                            # COCO classes: 2=car, 5=bus, 7=truck, 3=motorcycle
                            vehicle_classes = [2, 3, 5, 7]
                            
                            # For now, detect all objects with high confidence
                            # In production, use a specialized plate detection model
                            if conf >= self._confidence_threshold:
                                # Get bounding box
                                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                                x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                                
                                # Adjust for ROI offset
                                x1 += roi_offset[0]
                                y1 += roi_offset[1]
                                x2 += roi_offset[0]
                                y2 += roi_offset[1]
                                
                                # Extract plate crop from original frame
                                # (get the crop from current detection area)
                                crop_x1 = max(0, x1 - roi_offset[0])
                                crop_y1 = max(0, y1 - roi_offset[1])
                                crop_x2 = min(frame.shape[1], x2 - roi_offset[0])
                                crop_y2 = min(frame.shape[0], y2 - roi_offset[1])
                                
                                crop = frame[crop_y1:crop_y2, crop_x1:crop_x2].copy()
                                
                                if crop.size > 0:
                                    detected_plates.append(DetectedPlate(
                                        bbox=(x1, y1, x2, y2),
                                        confidence=conf,
                                        crop=crop,
                                        center=((x1 + x2) // 2, (y1 + y2) // 2)
                                    ))
                
                return detected_plates
                
            except Exception as e:
                logger.error(f"Detection error: {e}")
                return []
    
    def detect_plates_only(
        self,
        frame: np.ndarray,
        roi: Optional[Dict[str, int]] = None
    ) -> List[DetectedPlate]:
        """
        Detect only license plate regions using color/edge based detection.
        Fallback method when no specialized model is available.
        """
        detected_plates = []
        
        try:
            # Apply ROI if specified
            roi_offset = (0, 0)
            working_frame = frame.copy()
            
            if roi and roi.get('enabled', True):
                x = roi.get('x', 0)
                y = roi.get('y', 0)
                w = roi.get('width', frame.shape[1])
                h = roi.get('height', frame.shape[0])
                
                x = max(0, min(x, frame.shape[1]))
                y = max(0, min(y, frame.shape[0]))
                w = min(w, frame.shape[1] - x)
                h = min(h, frame.shape[0] - y)
                
                if w > 0 and h > 0:
                    working_frame = frame[y:y+h, x:x+w]
                    roi_offset = (x, y)
            
            # Convert to grayscale
            gray = cv2.cvtColor(working_frame, cv2.COLOR_BGR2GRAY)
            
            # Apply bilateral filter to reduce noise while keeping edges sharp
            blurred = cv2.bilateralFilter(gray, 11, 17, 17)
            
            # Edge detection
            edges = cv2.Canny(blurred, 30, 200)
            
            # Find contours
            contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            # Filter contours by aspect ratio and area (Turkish plates are roughly 4:1 ratio)
            for contour in contours:
                # Approximate the contour
                peri = cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
                
                # License plates are roughly rectangular (4 vertices)
                if len(approx) >= 4:
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # Check aspect ratio (Turkish plates: ~4.7:1)
                    aspect_ratio = w / h if h > 0 else 0
                    
                    # Valid plate aspect ratios (3:1 to 6:1)
                    if 2.5 <= aspect_ratio <= 6.0:
                        # Check minimum area
                        area = w * h
                        if area > 1000:  # Minimum plate area
                            # Adjust for ROI offset
                            abs_x = x + roi_offset[0]
                            abs_y = y + roi_offset[1]
                            
                            crop = working_frame[y:y+h, x:x+w].copy()
                            
                            if crop.size > 0:
                                detected_plates.append(DetectedPlate(
                                    bbox=(abs_x, abs_y, abs_x + w, abs_y + h),
                                    confidence=0.7,  # Default confidence for edge detection
                                    crop=crop,
                                    center=(abs_x + w // 2, abs_y + h // 2)
                                ))
            
            # Sort by area (largest first) and limit results
            detected_plates.sort(key=lambda p: (p.bbox[2] - p.bbox[0]) * (p.bbox[3] - p.bbox[1]), reverse=True)
            return detected_plates[:5]  # Return top 5 candidates
            
        except Exception as e:
            logger.error(f"Plate detection error: {e}")
            return []
    
    @property
    def is_ready(self) -> bool:
        """Check if detector is ready"""
        return self._initialized and self._model is not None
    
    @property
    def using_gpu(self) -> bool:
        """Check if GPU is being used"""
        return self._use_gpu


def get_plate_detector(
    use_gpu: bool = False,
    confidence_threshold: float = 0.5
) -> PlateDetector:
    """Get or create the singleton plate detector"""
    return PlateDetector(use_gpu=use_gpu, confidence_threshold=confidence_threshold)
