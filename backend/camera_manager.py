"""Camera Manager Module

Handles multiple camera streams with:
- USB webcams
- IP cameras (RTSP/HTTP)
- Video files
- ROI support
- Frame skipping for CPU optimization
"""
import logging
import threading
import time
import cv2
import numpy as np
from typing import Dict, Optional, Callable, List, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid
import queue

logger = logging.getLogger(__name__)

class CameraStatus(str, Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"

@dataclass
class CameraConfig:
    """Camera configuration"""
    id: str
    name: str
    source: str  # Device index, URL, or file path
    camera_type: str = "entry"  # entry or exit
    roi: Optional[Dict[str, Any]] = None
    enabled: bool = True
    priority: int = 1
    fps: int = 15
    frame_skip: int = 2

@dataclass 
class CameraState:
    """Camera runtime state"""
    config: CameraConfig
    status: CameraStatus = CameraStatus.DISCONNECTED
    capture: Optional[cv2.VideoCapture] = None
    thread: Optional[threading.Thread] = None
    running: bool = False
    last_frame: Optional[np.ndarray] = None
    last_frame_time: Optional[datetime] = None
    frame_count: int = 0
    error_message: Optional[str] = None

class CameraManager:
    """
    Manages multiple camera streams.
    Each camera runs in its own thread and sends plate crops to the central queue.
    """
    
    def __init__(
        self,
        max_cameras: int = 4,
        frame_callback: Optional[Callable] = None,
        plate_callback: Optional[Callable] = None
    ):
        self.max_cameras = max_cameras
        self.frame_callback = frame_callback  # Called with (camera_id, frame)
        self.plate_callback = plate_callback  # Called with (camera_id, plate_crop, confidence)
        
        self._cameras: Dict[str, CameraState] = {}
        self._lock = threading.Lock()
        self._global_running = False
        
        # Performance settings
        self._fps = 15
        self._frame_skip = 2
    
    def update_performance_settings(self, fps: int, frame_skip: int):
        """Update global performance settings"""
        self._fps = fps
        self._frame_skip = frame_skip
        logger.info(f"Camera performance updated: fps={fps}, frame_skip={frame_skip}")
    
    def add_camera(self, config: CameraConfig) -> bool:
        """Add a new camera"""
        with self._lock:
            if len(self._cameras) >= self.max_cameras:
                logger.warning(f"Maximum cameras ({self.max_cameras}) reached")
                return False
            
            if config.id in self._cameras:
                logger.warning(f"Camera {config.id} already exists")
                return False
            
            self._cameras[config.id] = CameraState(config=config)
            logger.info(f"Camera added: {config.name} ({config.id})")
            return True
    
    def remove_camera(self, camera_id: str) -> bool:
        """Remove a camera"""
        with self._lock:
            if camera_id not in self._cameras:
                return False
            
            # Stop camera if running
            self._stop_camera_internal(camera_id)
            del self._cameras[camera_id]
            logger.info(f"Camera removed: {camera_id}")
            return True
    
    def update_camera(self, camera_id: str, config: CameraConfig) -> bool:
        """Update camera configuration"""
        with self._lock:
            if camera_id not in self._cameras:
                return False
            
            was_running = self._cameras[camera_id].running
            
            # Stop if running
            if was_running:
                self._stop_camera_internal(camera_id)
            
            # Update config
            self._cameras[camera_id].config = config
            
            # Restart if was running
            if was_running:
                self._start_camera_internal(camera_id)
            
            return True
    
    def start_camera(self, camera_id: str) -> bool:
        """Start a specific camera"""
        with self._lock:
            return self._start_camera_internal(camera_id)
    
    def _start_camera_internal(self, camera_id: str) -> bool:
        """Internal method to start camera (called with lock held)"""
        if camera_id not in self._cameras:
            return False
        
        state = self._cameras[camera_id]
        if state.running:
            return True
        
        state.status = CameraStatus.CONNECTING
        state.running = True
        state.thread = threading.Thread(
            target=self._camera_loop,
            args=(camera_id,),
            name=f"Camera-{camera_id[:8]}",
            daemon=True
        )
        state.thread.start()
        return True
    
    def stop_camera(self, camera_id: str) -> bool:
        """Stop a specific camera"""
        with self._lock:
            return self._stop_camera_internal(camera_id)
    
    def _stop_camera_internal(self, camera_id: str) -> bool:
        """Internal method to stop camera (called with lock held)"""
        if camera_id not in self._cameras:
            return False
        
        state = self._cameras[camera_id]
        state.running = False
        
        if state.thread:
            state.thread.join(timeout=3.0)
            state.thread = None
        
        if state.capture:
            state.capture.release()
            state.capture = None
        
        state.status = CameraStatus.DISCONNECTED
        return True
    
    def start_all(self):
        """Start all enabled cameras"""
        self._global_running = True
        with self._lock:
            for camera_id, state in self._cameras.items():
                if state.config.enabled:
                    self._start_camera_internal(camera_id)
    
    def stop_all(self):
        """Stop all cameras"""
        self._global_running = False
        with self._lock:
            for camera_id in list(self._cameras.keys()):
                self._stop_camera_internal(camera_id)
    
    def _camera_loop(self, camera_id: str):
        """Main loop for a camera thread"""
        state = self._cameras.get(camera_id)
        if not state:
            return
        
        config = state.config
        
        try:
            # Open video capture
            source = config.source
            
            # Determine if source is a device index
            if source.isdigit():
                source = int(source)
            
            cap = cv2.VideoCapture(source)
            
            if not cap.isOpened():
                state.status = CameraStatus.ERROR
                state.error_message = "Failed to open camera source"
                logger.error(f"Failed to open camera: {config.name}")
                return
            
            # Set capture properties
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 800)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, self._fps)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize buffer for real-time
            
            state.capture = cap
            state.status = CameraStatus.CONNECTED
            logger.info(f"Camera connected: {config.name}")
            
            frame_interval = 1.0 / self._fps
            frame_count = 0
            
            while state.running and self._global_running:
                start_time = time.time()
                
                ret, frame = cap.read()
                
                if not ret:
                    # Try to reconnect for streams/files
                    if isinstance(source, str):
                        cap.release()
                        time.sleep(1.0)
                        cap = cv2.VideoCapture(source)
                        if cap.isOpened():
                            state.capture = cap
                            continue
                    
                    state.status = CameraStatus.ERROR
                    state.error_message = "Failed to read frame"
                    break
                
                frame_count += 1
                state.frame_count = frame_count
                
                # Frame skipping for CPU optimization
                if frame_count % (self._frame_skip + 1) != 0:
                    continue
                
                state.last_frame = frame
                state.last_frame_time = datetime.utcnow()
                
                # Send frame to callback
                if self.frame_callback:
                    try:
                        self.frame_callback(camera_id, frame, config)
                    except Exception as e:
                        logger.error(f"Frame callback error: {e}")
                
                # Maintain target FPS
                elapsed = time.time() - start_time
                sleep_time = frame_interval - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
        
        except Exception as e:
            logger.error(f"Camera loop error for {config.name}: {e}")
            state.status = CameraStatus.ERROR
            state.error_message = str(e)
        
        finally:
            if state.capture:
                state.capture.release()
                state.capture = None
            state.status = CameraStatus.DISCONNECTED
    
    def get_camera_status(self, camera_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific camera"""
        with self._lock:
            if camera_id not in self._cameras:
                return None
            
            state = self._cameras[camera_id]
            return {
                'id': camera_id,
                'name': state.config.name,
                'status': state.status.value,
                'camera_type': state.config.camera_type,
                'enabled': state.config.enabled,
                'frame_count': state.frame_count,
                'last_frame_time': state.last_frame_time.isoformat() if state.last_frame_time else None,
                'error': state.error_message,
                'roi': state.config.roi
            }
    
    def get_all_status(self) -> List[Dict[str, Any]]:
        """Get status of all cameras"""
        with self._lock:
            return [self.get_camera_status(cid) for cid in self._cameras.keys()]
    
    def get_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """Get the latest frame from a camera"""
        with self._lock:
            if camera_id in self._cameras:
                return self._cameras[camera_id].last_frame
            return None
    
    def get_all_frames(self) -> Dict[str, Optional[np.ndarray]]:
        """Get latest frames from all cameras"""
        with self._lock:
            return {
                cid: state.last_frame 
                for cid, state in self._cameras.items()
            }
    
    @property
    def camera_count(self) -> int:
        """Number of configured cameras"""
        return len(self._cameras)
    
    @property
    def active_camera_count(self) -> int:
        """Number of active/running cameras"""
        with self._lock:
            return sum(1 for s in self._cameras.values() if s.status == CameraStatus.CONNECTED)
