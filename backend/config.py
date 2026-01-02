"""Configuration module for Turkish LPR System"""
import os
from dotenv import load_dotenv
from enum import Enum
from typing import Optional
import torch

load_dotenv()

class PerformanceMode(str, Enum):
    LOW_END = "low_end"      # i3, no GPU
    BALANCED = "balanced"    # Moderate performance
    HIGH = "high"            # GPU available

class CameraType(str, Enum):
    ENTRY = "entry"
    EXIT = "exit"

class Config:
    # MongoDB
    MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017/turkish_lpr")
    
    # Secret Key
    SECRET_KEY = os.getenv("SECRET_KEY", "turkish-lpr-secret-2025")
    
    # GPU Detection
    @staticmethod
    def detect_gpu() -> bool:
        """Automatically detect if GPU is available"""
        try:
            if torch.cuda.is_available():
                return True
            return False
        except:
            return False
    
    # Performance Settings by Mode
    PERFORMANCE_SETTINGS = {
        PerformanceMode.LOW_END: {
            "fps": 5,
            "frame_skip": 4,
            "ocr_batch_size": 1,
            "queue_max_size": 10,
            "detection_confidence": 0.5,
            "use_gpu": False,
            "description": "Intel i3 / No GPU - Maximum CPU optimization"
        },
        PerformanceMode.BALANCED: {
            "fps": 15,
            "frame_skip": 2,
            "ocr_batch_size": 2,
            "queue_max_size": 20,
            "detection_confidence": 0.4,
            "use_gpu": False,
            "description": "Balanced mode - Moderate performance"
        },
        PerformanceMode.HIGH: {
            "fps": 30,
            "frame_skip": 1,
            "ocr_batch_size": 4,
            "queue_max_size": 50,
            "detection_confidence": 0.3,
            "use_gpu": True,
            "description": "High Performance - GPU Enabled"
        }
    }
    
    # Turkish Plate Patterns
    # Format: NN AAA NNN (e.g., 34 ABC 123)
    # NN: City code (01-81)
    # AAA: 1-3 letters (no Turkish special chars)
    # NNN: 2-4 digits
    TURKISH_PLATE_PATTERN = r'^(0[1-9]|[1-7][0-9]|8[01])\s*[A-Z]{1,3}\s*\d{2,4}$'
    VALID_CITY_CODES = list(range(1, 82))  # 01 to 81
    
    # Camera Settings
    MAX_CAMERAS = 4
    DEFAULT_RESOLUTION = (800, 480)
    
    # Queue Settings
    QUEUE_TIMEOUT = 0.1  # seconds
    DROP_FRAMES_THRESHOLD = 0.8  # Drop when queue is 80% full
