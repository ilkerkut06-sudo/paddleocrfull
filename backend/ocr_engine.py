"""OCR Engine Module using PaddleOCR

Single instance OCR engine optimized for Turkish license plates.
CPU-friendly with configurable settings.
"""
import logging
import numpy as np
from typing import Tuple, Optional, List
import cv2
from threading import Lock

logger = logging.getLogger(__name__)

class OCREngine:
    """
    Single-instance OCR Engine using PaddleOCR.
    Thread-safe with lock for sequential processing.
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls, *args, **kwargs):
        """Singleton pattern - only one OCR instance allowed"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, use_gpu: bool = False):
        """Initialize OCR engine"""
        if hasattr(self, '_initialized') and self._initialized:
            return
        
        self._initialized = False
        self._ocr = None
        self._use_gpu = use_gpu
        self._processing_lock = Lock()
        
        self._initialize_ocr()
    
    def _initialize_ocr(self):
        """Initialize PaddleOCR with optimal settings"""
        try:
            from paddleocr import PaddleOCR
            
            logger.info(f"Initializing PaddleOCR (GPU: {self._use_gpu})")
            
            self._ocr = PaddleOCR(
                use_angle_cls=False,  # Plates are usually horizontal
                lang='en',  # Turkish plates use Latin characters only
                use_gpu=self._use_gpu,
                show_log=False,
                det_db_box_thresh=0.3,
                rec_batch_num=1,  # Single batch for CPU optimization
                use_space_char=True,
                enable_mkldnn=True,  # Enable MKL-DNN for CPU optimization
            )
            
            self._initialized = True
            logger.info("PaddleOCR initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize PaddleOCR: {e}")
            self._initialized = False
            raise
    
    def reinitialize(self, use_gpu: bool):
        """Reinitialize OCR with new GPU setting"""
        with self._processing_lock:
            self._use_gpu = use_gpu
            self._initialized = False
            self._ocr = None
            self._initialize_ocr()
    
    def recognize(self, image: np.ndarray) -> Tuple[Optional[str], float]:
        """
        Recognize text from plate image.
        
        Args:
            image: Plate crop as numpy array (BGR)
            
        Returns:
            Tuple of (recognized_text, confidence)
        """
        if not self._initialized or self._ocr is None:
            return None, 0.0
        
        with self._processing_lock:
            try:
                # Preprocess image
                processed = self._preprocess_plate(image)
                
                # Run OCR
                result = self._ocr.ocr(processed, cls=False)
                
                if result and result[0]:
                    # Extract text and confidence
                    texts = []
                    confidences = []
                    
                    for line in result[0]:
                        if line and len(line) >= 2:
                            text = line[1][0]  # Text
                            conf = line[1][1]  # Confidence
                            texts.append(text)
                            confidences.append(conf)
                    
                    if texts:
                        # Combine all detected text
                        combined_text = ' '.join(texts)
                        avg_confidence = sum(confidences) / len(confidences)
                        
                        # Clean and normalize
                        cleaned = self._clean_plate_text(combined_text)
                        
                        return cleaned, avg_confidence
                
                return None, 0.0
                
            except Exception as e:
                logger.error(f"OCR recognition error: {e}")
                return None, 0.0
    
    def _preprocess_plate(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess plate image for better OCR accuracy.
        """
        if image is None or image.size == 0:
            return image
        
        try:
            # Convert to grayscale if color
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image
            
            # Resize to standard height while maintaining aspect ratio
            target_height = 64
            h, w = gray.shape[:2]
            if h > 0:
                scale = target_height / h
                new_width = int(w * scale)
                gray = cv2.resize(gray, (new_width, target_height), interpolation=cv2.INTER_LINEAR)
            
            # Apply CLAHE for contrast enhancement
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
            
            # Light denoising
            denoised = cv2.fastNlMeansDenoising(enhanced, h=10)
            
            # Convert back to 3 channel for PaddleOCR
            result = cv2.cvtColor(denoised, cv2.COLOR_GRAY2BGR)
            
            return result
            
        except Exception as e:
            logger.error(f"Preprocessing error: {e}")
            return image
    
    def _clean_plate_text(self, text: str) -> str:
        """
        Clean and normalize recognized text.
        """
        if not text:
            return ""
        
        # Convert to uppercase
        cleaned = text.upper()
        
        # Remove special characters except spaces
        cleaned = ''.join(c for c in cleaned if c.isalnum() or c == ' ')
        
        # Normalize whitespace
        cleaned = ' '.join(cleaned.split())
        
        return cleaned
    
    @property
    def is_ready(self) -> bool:
        """Check if OCR engine is ready"""
        return self._initialized and self._ocr is not None
    
    @property
    def using_gpu(self) -> bool:
        """Check if GPU is being used"""
        return self._use_gpu


# Global OCR instance getter
def get_ocr_engine(use_gpu: bool = False) -> OCREngine:
    """Get or create the singleton OCR engine"""
    return OCREngine(use_gpu=use_gpu)
