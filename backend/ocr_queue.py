"""Centralized OCR Queue and Worker for Turkish LPR System

CRITICAL: This module implements the SINGLE OCR WORKER architecture.
- All cameras send plate crops to a shared queue
- ONE OCR worker processes sequentially
- No parallel OCR threads allowed
- CPU-friendly with batching and throttling
"""
import threading
import queue
import time
import logging
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, field
from datetime import datetime
import numpy as np
from collections import deque

logger = logging.getLogger(__name__)

@dataclass
class PlateJob:
    """A single plate recognition job"""
    job_id: str
    camera_id: str
    camera_name: str
    camera_type: str  # 'entry' or 'exit'
    image: np.ndarray
    roi_applied: bool
    priority: int  # Lower = higher priority (ENTRY cameras get priority)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def __lt__(self, other):
        # For priority queue: lower priority number = higher priority
        # ENTRY (priority 0) before EXIT (priority 1)
        return self.priority < other.priority

@dataclass
class PlateResult:
    """Result of plate recognition"""
    job_id: str
    camera_id: str
    camera_name: str
    camera_type: str
    plate_text: Optional[str]
    confidence: float
    is_valid: bool
    error: Optional[str] = None
    processing_time_ms: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)

class OCRQueueManager:
    """
    Centralized OCR Queue Manager
    
    Features:
    - Priority-based queue (ENTRY cameras first)
    - Frame dropping when queue is full
    - Single worker architecture
    - Performance monitoring
    """
    
    def __init__(
        self,
        max_queue_size: int = 20,
        drop_threshold: float = 0.8,  # Drop frames when 80% full
        ocr_callback: Optional[Callable] = None,
        result_callback: Optional[Callable] = None
    ):
        self.max_queue_size = max_queue_size
        self.drop_threshold = drop_threshold
        self.ocr_callback = ocr_callback  # Function to process OCR
        self.result_callback = result_callback  # Function to handle results
        
        # Priority queue for plate jobs
        self._queue = queue.PriorityQueue(maxsize=max_queue_size)
        
        # Worker control
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()
        
        # Statistics
        self._stats = {
            'frames_received': 0,
            'frames_dropped': 0,
            'plates_processed': 0,
            'processing_times': deque(maxlen=100),  # Last 100 processing times
            'start_time': None
        }
    
    @property
    def queue_size(self) -> int:
        """Current queue size"""
        return self._queue.qsize()
    
    @property
    def is_processing(self) -> bool:
        """Check if worker is running"""
        return self._running
    
    @property
    def should_drop_frames(self) -> bool:
        """Check if we should drop new frames"""
        return self.queue_size >= int(self.max_queue_size * self.drop_threshold)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics"""
        avg_time = 0.0
        if self._stats['processing_times']:
            avg_time = sum(self._stats['processing_times']) / len(self._stats['processing_times'])
        
        return {
            'queue_size': self.queue_size,
            'max_size': self.max_queue_size,
            'is_processing': self._running,
            'frames_received': self._stats['frames_received'],
            'frames_dropped': self._stats['frames_dropped'],
            'plates_processed': self._stats['plates_processed'],
            'avg_processing_time_ms': round(avg_time, 2),
            'drop_rate': round(
                self._stats['frames_dropped'] / max(1, self._stats['frames_received']) * 100, 2
            )
        }
    
    def submit_plate(self, job: PlateJob) -> bool:
        """
        Submit a plate crop for OCR processing.
        
        Returns:
            True if accepted, False if dropped
        """
        with self._lock:
            self._stats['frames_received'] += 1
            
            # Check if we should drop this frame
            if self.should_drop_frames:
                self._stats['frames_dropped'] += 1
                logger.debug(f"Frame dropped - queue at {self.queue_size}/{self.max_queue_size}")
                return False
            
            try:
                # Try to add to queue without blocking
                self._queue.put_nowait(job)
                return True
            except queue.Full:
                self._stats['frames_dropped'] += 1
                return False
    
    def start_worker(self):
        """Start the single OCR worker thread"""
        if self._running:
            logger.warning("OCR worker already running")
            return
        
        self._running = True
        self._stats['start_time'] = datetime.utcnow()
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            name="OCR-Worker",
            daemon=True
        )
        self._worker_thread.start()
        logger.info("OCR Worker started")
    
    def stop_worker(self):
        """Stop the OCR worker thread"""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=5.0)
            self._worker_thread = None
        logger.info("OCR Worker stopped")
    
    def _worker_loop(self):
        """Main worker loop - processes jobs sequentially"""
        logger.info("OCR Worker loop started")
        
        while self._running:
            try:
                # Get job from queue with timeout
                job = self._queue.get(timeout=0.1)
                
                # Process the job
                start_time = time.time()
                result = self._process_job(job)
                processing_time = (time.time() - start_time) * 1000  # ms
                
                # Update stats
                self._stats['plates_processed'] += 1
                self._stats['processing_times'].append(processing_time)
                result.processing_time_ms = processing_time
                
                # Send result to callback
                if self.result_callback:
                    try:
                        self.result_callback(result)
                    except Exception as e:
                        logger.error(f"Result callback error: {e}")
                
                self._queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"OCR Worker error: {e}")
                continue
        
        logger.info("OCR Worker loop ended")
    
    def _process_job(self, job: PlateJob) -> PlateResult:
        """Process a single plate job"""
        try:
            if self.ocr_callback:
                # Use the provided OCR callback
                plate_text, confidence = self.ocr_callback(job.image)
                
                return PlateResult(
                    job_id=job.job_id,
                    camera_id=job.camera_id,
                    camera_name=job.camera_name,
                    camera_type=job.camera_type,
                    plate_text=plate_text,
                    confidence=confidence,
                    is_valid=plate_text is not None
                )
            else:
                return PlateResult(
                    job_id=job.job_id,
                    camera_id=job.camera_id,
                    camera_name=job.camera_name,
                    camera_type=job.camera_type,
                    plate_text=None,
                    confidence=0.0,
                    is_valid=False,
                    error="No OCR callback configured"
                )
        except Exception as e:
            logger.error(f"OCR processing error: {e}")
            return PlateResult(
                job_id=job.job_id,
                camera_id=job.camera_id,
                camera_name=job.camera_name,
                camera_type=job.camera_type,
                plate_text=None,
                confidence=0.0,
                is_valid=False,
                error=str(e)
            )
    
    def clear_queue(self):
        """Clear all pending jobs from queue"""
        cleared = 0
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                cleared += 1
            except queue.Empty:
                break
        logger.info(f"Cleared {cleared} jobs from queue")
        return cleared
    
    def update_settings(self, max_queue_size: int = None, drop_threshold: float = None):
        """Update queue settings"""
        if max_queue_size is not None:
            self.max_queue_size = max_queue_size
        if drop_threshold is not None:
            self.drop_threshold = drop_threshold
        logger.info(f"Queue settings updated: max_size={self.max_queue_size}, drop_threshold={self.drop_threshold}")
