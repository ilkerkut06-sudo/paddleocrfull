"""MongoDB Models for Turkish LPR System"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

def generate_uuid() -> str:
    return str(uuid.uuid4())

class CameraType(str, Enum):
    ENTRY = "entry"
    EXIT = "exit"

class PerformanceMode(str, Enum):
    LOW_END = "low_end"
    BALANCED = "balanced"
    HIGH = "high"

# ROI Model
class ROI(BaseModel):
    x: int = 0
    y: int = 0
    width: int = 800
    height: int = 480
    enabled: bool = True

# Camera Model
class Camera(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    name: str
    source: str  # URL, device index, or file path
    camera_type: CameraType = CameraType.ENTRY
    roi: ROI = Field(default_factory=ROI)
    enabled: bool = True
    priority: int = 1  # Lower = higher priority
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class CameraCreate(BaseModel):
    name: str
    source: str
    camera_type: CameraType = CameraType.ENTRY
    roi: Optional[ROI] = None
    priority: int = 1

class CameraUpdate(BaseModel):
    name: Optional[str] = None
    source: Optional[str] = None
    camera_type: Optional[CameraType] = None
    roi: Optional[ROI] = None
    enabled: Optional[bool] = None
    priority: Optional[int] = None

# Apartment Model
class Apartment(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    block: str
    number: str
    owner_name: str
    phone: Optional[str] = None
    vehicle_quota: int = 2
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ApartmentCreate(BaseModel):
    block: str
    number: str
    owner_name: str
    phone: Optional[str] = None
    vehicle_quota: int = 2

class ApartmentUpdate(BaseModel):
    block: Optional[str] = None
    number: Optional[str] = None
    owner_name: Optional[str] = None
    phone: Optional[str] = None
    vehicle_quota: Optional[int] = None

# Vehicle Model
class Vehicle(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    plate: str
    apartment_id: str
    brand: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class VehicleCreate(BaseModel):
    plate: str
    apartment_id: str
    brand: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None

class VehicleUpdate(BaseModel):
    plate: Optional[str] = None
    apartment_id: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    color: Optional[str] = None
    is_active: Optional[bool] = None

# Plate Detection Log
class PlateLog(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    plate: str
    camera_id: str
    camera_name: str
    camera_type: CameraType
    confidence: float
    is_valid: bool
    is_authorized: bool
    apartment_id: Optional[str] = None
    gate_triggered: bool = False
    image_path: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# System Settings
class SystemSettings(BaseModel):
    id: str = "system_settings"
    performance_mode: PerformanceMode = PerformanceMode.LOW_END
    gpu_available: bool = False
    gpu_enabled: bool = False
    active_cameras: int = 1
    gate_api_url: Optional[str] = None
    gate_api_enabled: bool = False
    auto_gate_trigger: bool = True
    log_retention_days: int = 30
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class SystemSettingsUpdate(BaseModel):
    performance_mode: Optional[PerformanceMode] = None
    gpu_enabled: Optional[bool] = None
    active_cameras: Optional[int] = None
    gate_api_url: Optional[str] = None
    gate_api_enabled: Optional[bool] = None
    auto_gate_trigger: Optional[bool] = None
    log_retention_days: Optional[int] = None

# System Log Entry
class SystemLogEntry(BaseModel):
    id: str = Field(default_factory=generate_uuid)
    level: str  # INFO, WARNING, ERROR
    message: str
    source: str  # camera, ocr, gate, system
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# Queue Status
class QueueStatus(BaseModel):
    queue_size: int
    max_size: int
    is_processing: bool
    frames_dropped: int
    plates_processed: int
    avg_processing_time_ms: float

# Dashboard Stats
class DashboardStats(BaseModel):
    total_plates_today: int
    authorized_entries: int
    unauthorized_attempts: int
    active_cameras: int
    queue_status: QueueStatus
    system_health: str  # healthy, warning, critical
