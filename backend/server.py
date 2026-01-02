"""Turkish LPR System - FastAPI Server

Commercial-grade License Plate Recognition API
CPU-optimized with centralized OCR architecture.
"""
import os
import sys
import logging
import asyncio
import uuid
import base64
import cv2
import numpy as np
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from collections import deque

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import LPR components
from config import Config, PerformanceMode
from models import (
    Camera, CameraCreate, CameraUpdate, ROI,
    Apartment, ApartmentCreate, ApartmentUpdate,
    Vehicle, VehicleCreate, VehicleUpdate,
    SystemSettings, SystemSettingsUpdate,
    PlateLog, SystemLogEntry, QueueStatus, DashboardStats,
    CameraType
)
from turkish_plate_validator import TurkishPlateValidator
from gpu_detector import HardwareDetector
from lpr_engine import LPREngine
from camera_manager import CameraConfig
from language_manager import get_language_manager, LanguageManager

# Global state
db = None
lpr_engine: Optional[LPREngine] = None
language_manager: Optional[LanguageManager] = None
connected_websockets: List[WebSocket] = []
system_logs: deque = deque(maxlen=100)  # Last 100 logs for real-time display

def get_db():
    """Get MongoDB database connection"""
    global db
    if db is None:
        mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017/turkish_lpr")
        client = MongoClient(mongo_url)
        db = client.get_database()
        
        # Create indexes
        db.cameras.create_index("id", unique=True)
        db.apartments.create_index("id", unique=True)
        db.vehicles.create_index("id", unique=True)
        db.vehicles.create_index("plate")
        db.plate_logs.create_index("timestamp")
        db.plate_logs.create_index("plate")
        db.system_logs.create_index("timestamp")
        
        logger.info("Database connection established")
    return db

async def broadcast_log(log_entry: dict):
    """Broadcast log entry to all connected WebSocket clients"""
    system_logs.append(log_entry)
    for ws in connected_websockets[:]:
        try:
            await ws.send_json({"type": "log", "data": log_entry})
        except:
            connected_websockets.remove(ws)

async def broadcast_plate(plate_data: dict):
    """Broadcast plate detection to all connected WebSocket clients"""
    for ws in connected_websockets[:]:
        try:
            await ws.send_json({"type": "plate", "data": plate_data})
        except:
            connected_websockets.remove(ws)

def log_callback(level: str, message: str, source: str, details: dict = None):
    """Callback for LPR engine logs"""
    log_entry = {
        "id": str(uuid.uuid4()),
        "level": level,
        "message": message,
        "source": source,
        "details": details,
        "timestamp": datetime.utcnow().isoformat()
    }
    asyncio.create_task(broadcast_log(log_entry))

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global lpr_engine, language_manager
    
    # Startup
    logger.info("Starting Turkish LPR System...")
    
    # Initialize language manager
    language_manager = get_language_manager()
    logger.info(f"Languages loaded: {[l['code'] for l in language_manager.get_available_languages()]}")
    
    # Initialize database
    get_db()
    
    # Initialize default settings if not exist
    init_default_settings()
    
    # Initialize LPR Engine
    lpr_engine = LPREngine(db=db)
    lpr_engine.initialize()
    lpr_engine.set_log_callback(log_callback)
    
    # Load cameras from database and add to engine
    cameras = list(db.cameras.find({"enabled": True}))
    for cam in cameras:
        config = CameraConfig(
            id=cam["id"],
            name=cam["name"],
            source=cam["source"],
            camera_type=cam.get("camera_type", "entry"),
            roi=cam.get("roi"),
            enabled=cam.get("enabled", True),
            priority=cam.get("priority", 1)
        )
        lpr_engine.add_camera(config)
    
    logger.info(f"Loaded {len(cameras)} cameras")
    
    # Don't auto-start the engine - let user control it
    # lpr_engine.start()
    
    yield
    
    # Shutdown
    logger.info("Shutting down Turkish LPR System...")
    if lpr_engine:
        lpr_engine.stop()

def init_default_settings():
    """Initialize default system settings"""
    if not db.settings.find_one({"id": "system_settings"}):
        hardware = HardwareDetector.get_hardware_summary()
        default_settings = {
            "id": "system_settings",
            "performance_mode": hardware["recommended_mode"],
            "gpu_available": hardware["gpu"]["cuda_available"],
            "gpu_enabled": hardware["gpu"]["cuda_available"],
            "active_cameras": 1,
            "gate_api_url": None,
            "gate_api_enabled": False,
            "auto_gate_trigger": True,
            "log_retention_days": 30,
            "updated_at": datetime.utcnow()
        }
        db.settings.insert_one(default_settings)
        logger.info("Default settings initialized")

# Create FastAPI app
app = FastAPI(
    title="Turkish LPR System",
    description="Commercial-grade License Plate Recognition API for Turkish plates",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== HEALTH & STATUS ====================

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }

@app.get("/api/status")
async def get_system_status():
    """Get complete system status"""
    hardware = HardwareDetector.get_hardware_summary()
    engine_stats = lpr_engine.get_engine_stats() if lpr_engine else {}
    
    return {
        "status": "running" if lpr_engine and lpr_engine._running else "stopped",
        "hardware": hardware,
        "engine": engine_stats,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/api/hardware")
async def get_hardware_info():
    """Get hardware detection results"""
    return HardwareDetector.get_hardware_summary()

# ==================== LANGUAGE ====================

@app.get("/api/languages")
async def get_languages():
    """Get available languages"""
    return language_manager.get_available_languages()

@app.get("/api/languages/{lang_code}")
async def get_language_translations(lang_code: str):
    """Get all translations for a language"""
    translations = language_manager.get_translations(lang_code)
    if not translations:
        raise HTTPException(status_code=404, detail=f"Language '{lang_code}' not found")
    return {
        "code": lang_code,
        "translations": translations
    }

@app.post("/api/languages/{lang_code}/reload")
async def reload_languages(lang_code: str = None):
    """Reload all language files"""
    language_manager.reload_languages()
    return {
        "status": "reloaded",
        "languages": language_manager.get_available_languages()
    }

@app.post("/api/languages/create")
async def create_language(lang_code: str = Body(...), base_lang: str = Body("en")):
    """Create a new language file based on existing one"""
    success = language_manager.create_language(lang_code, base_lang)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to create language")
    return {
        "status": "created",
        "language": lang_code,
        "languages": language_manager.get_available_languages()
    }

@app.put("/api/languages/{lang_code}/translation")
async def update_translation(lang_code: str, key: str = Body(...), value: str = Body(...)):
    """Add or update a single translation"""
    success = language_manager.add_translation(lang_code, key, value)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to update translation")
    return {"status": "updated", "key": key, "value": value}

# ==================== ENGINE CONTROL ====================

@app.post("/api/engine/start")
async def start_engine():
    """Start the LPR engine"""
    if not lpr_engine:
        raise HTTPException(status_code=500, detail="Engine not initialized")
    
    lpr_engine.start()
    return {"status": "started", "message": "LPR Engine started successfully"}

@app.post("/api/engine/stop")
async def stop_engine():
    """Stop the LPR engine"""
    if not lpr_engine:
        raise HTTPException(status_code=500, detail="Engine not initialized")
    
    lpr_engine.stop()
    return {"status": "stopped", "message": "LPR Engine stopped"}

@app.get("/api/engine/stats")
async def get_engine_stats():
    """Get engine statistics"""
    if not lpr_engine:
        return {}
    return lpr_engine.get_engine_stats()

# ==================== SETTINGS ====================

@app.get("/api/settings")
async def get_settings():
    """Get system settings"""
    settings = db.settings.find_one({"id": "system_settings"})
    if settings:
        settings.pop("_id", None)
    return settings or {}

@app.put("/api/settings")
async def update_settings(update: SystemSettingsUpdate):
    """Update system settings"""
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    db.settings.update_one(
        {"id": "system_settings"},
        {"$set": update_data}
    )
    
    # Apply performance mode change to engine
    if update.performance_mode and lpr_engine:
        try:
            mode = PerformanceMode(update.performance_mode)
            lpr_engine.set_performance_mode(mode)
        except:
            pass
    
    return {"status": "updated", "settings": update_data}

@app.get("/api/performance-modes")
async def get_performance_modes():
    """Get available performance modes"""
    return {
        mode.value: Config.PERFORMANCE_SETTINGS[mode]
        for mode in PerformanceMode
    }

# ==================== CAMERAS ====================

@app.get("/api/cameras")
async def list_cameras():
    """List all cameras"""
    cameras = list(db.cameras.find())
    for cam in cameras:
        cam.pop("_id", None)
    
    # Add runtime status
    if lpr_engine:
        statuses = {s["id"]: s for s in lpr_engine.get_camera_status() if s}
        for cam in cameras:
            if cam["id"] in statuses:
                cam["runtime_status"] = statuses[cam["id"]]["status"]
            else:
                cam["runtime_status"] = "disconnected"
    
    return cameras

@app.post("/api/cameras")
async def create_camera(camera: CameraCreate):
    """Create a new camera"""
    camera_id = str(uuid.uuid4())
    
    camera_doc = {
        "id": camera_id,
        "name": camera.name,
        "source": camera.source,
        "camera_type": camera.camera_type.value,
        "roi": camera.roi.model_dump() if camera.roi else {
            "x": 0, "y": 0, "width": 800, "height": 480, "enabled": True
        },
        "enabled": True,
        "priority": camera.priority,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    db.cameras.insert_one(camera_doc)
    
    # Add to engine
    if lpr_engine:
        config = CameraConfig(
            id=camera_id,
            name=camera.name,
            source=camera.source,
            camera_type=camera.camera_type.value,
            roi=camera_doc["roi"],
            enabled=True,
            priority=camera.priority
        )
        lpr_engine.add_camera(config)
    
    camera_doc.pop("_id", None)
    return camera_doc

@app.get("/api/cameras/{camera_id}")
async def get_camera(camera_id: str):
    """Get camera by ID"""
    camera = db.cameras.find_one({"id": camera_id})
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    camera.pop("_id", None)
    return camera

@app.put("/api/cameras/{camera_id}")
async def update_camera(camera_id: str, update: CameraUpdate):
    """Update camera"""
    camera = db.cameras.find_one({"id": camera_id})
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if "camera_type" in update_data:
        update_data["camera_type"] = update_data["camera_type"].value
    if "roi" in update_data:
        update_data["roi"] = update_data["roi"].model_dump()
    update_data["updated_at"] = datetime.utcnow()
    
    db.cameras.update_one({"id": camera_id}, {"$set": update_data})
    
    # Update in engine
    if lpr_engine:
        updated_camera = db.cameras.find_one({"id": camera_id})
        config = CameraConfig(
            id=camera_id,
            name=updated_camera["name"],
            source=updated_camera["source"],
            camera_type=updated_camera["camera_type"],
            roi=updated_camera.get("roi"),
            enabled=updated_camera.get("enabled", True),
            priority=updated_camera.get("priority", 1)
        )
        lpr_engine._camera_manager.update_camera(camera_id, config)
    
    return {"status": "updated"}

@app.delete("/api/cameras/{camera_id}")
async def delete_camera(camera_id: str):
    """Delete camera"""
    result = db.cameras.delete_one({"id": camera_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    # Remove from engine
    if lpr_engine:
        lpr_engine.remove_camera(camera_id)
    
    return {"status": "deleted"}

@app.post("/api/cameras/{camera_id}/start")
async def start_camera(camera_id: str):
    """Start a specific camera"""
    if not lpr_engine:
        raise HTTPException(status_code=500, detail="Engine not initialized")
    
    success = lpr_engine._camera_manager.start_camera(camera_id)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to start camera")
    
    return {"status": "started"}

@app.post("/api/cameras/{camera_id}/stop")
async def stop_camera(camera_id: str):
    """Stop a specific camera"""
    if not lpr_engine:
        raise HTTPException(status_code=500, detail="Engine not initialized")
    
    success = lpr_engine._camera_manager.stop_camera(camera_id)
    return {"status": "stopped"}

@app.put("/api/cameras/{camera_id}/roi")
async def update_camera_roi(camera_id: str, roi: ROI):
    """Update camera ROI"""
    camera = db.cameras.find_one({"id": camera_id})
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    db.cameras.update_one(
        {"id": camera_id},
        {"$set": {"roi": roi.model_dump(), "updated_at": datetime.utcnow()}}
    )
    
    return {"status": "updated", "roi": roi.model_dump()}

@app.get("/api/cameras/{camera_id}/frame")
async def get_camera_frame(camera_id: str):
    """Get current frame from camera as JPEG"""
    if not lpr_engine:
        raise HTTPException(status_code=500, detail="Engine not initialized")
    
    frame = lpr_engine.get_camera_frame(camera_id)
    if frame is None:
        raise HTTPException(status_code=404, detail="No frame available")
    
    # Encode as JPEG
    _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    
    return StreamingResponse(
        iter([buffer.tobytes()]),
        media_type="image/jpeg"
    )

# ==================== APARTMENTS ====================

@app.get("/api/apartments")
async def list_apartments():
    """List all apartments"""
    apartments = list(db.apartments.find())
    for apt in apartments:
        apt.pop("_id", None)
        # Count vehicles
        apt["vehicle_count"] = db.vehicles.count_documents({"apartment_id": apt["id"], "is_active": True})
    return apartments

@app.post("/api/apartments")
async def create_apartment(apartment: ApartmentCreate):
    """Create a new apartment"""
    apt_id = str(uuid.uuid4())
    
    apt_doc = {
        "id": apt_id,
        **apartment.model_dump(),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    db.apartments.insert_one(apt_doc)
    apt_doc.pop("_id", None)
    return apt_doc

@app.get("/api/apartments/{apartment_id}")
async def get_apartment(apartment_id: str):
    """Get apartment by ID"""
    apartment = db.apartments.find_one({"id": apartment_id})
    if not apartment:
        raise HTTPException(status_code=404, detail="Apartment not found")
    apartment.pop("_id", None)
    
    # Get vehicles
    vehicles = list(db.vehicles.find({"apartment_id": apartment_id}))
    for v in vehicles:
        v.pop("_id", None)
    apartment["vehicles"] = vehicles
    
    return apartment

@app.put("/api/apartments/{apartment_id}")
async def update_apartment(apartment_id: str, update: ApartmentUpdate):
    """Update apartment"""
    apartment = db.apartments.find_one({"id": apartment_id})
    if not apartment:
        raise HTTPException(status_code=404, detail="Apartment not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.utcnow()
    
    db.apartments.update_one({"id": apartment_id}, {"$set": update_data})
    return {"status": "updated"}

@app.delete("/api/apartments/{apartment_id}")
async def delete_apartment(apartment_id: str):
    """Delete apartment and its vehicles"""
    result = db.apartments.delete_one({"id": apartment_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Apartment not found")
    
    # Delete associated vehicles
    db.vehicles.delete_many({"apartment_id": apartment_id})
    
    # Refresh authorized plates
    if lpr_engine:
        lpr_engine.refresh_authorized_plates()
    
    return {"status": "deleted"}

# ==================== VEHICLES ====================

@app.get("/api/vehicles")
async def list_vehicles(apartment_id: Optional[str] = None):
    """List vehicles, optionally filtered by apartment"""
    query = {}
    if apartment_id:
        query["apartment_id"] = apartment_id
    
    vehicles = list(db.vehicles.find(query))
    for v in vehicles:
        v.pop("_id", None)
        # Get apartment info
        apt = db.apartments.find_one({"id": v["apartment_id"]})
        if apt:
            v["apartment_name"] = f"{apt['block']}-{apt['number']}"
    
    return vehicles

@app.post("/api/vehicles")
async def create_vehicle(vehicle: VehicleCreate):
    """Create a new vehicle"""
    # Validate and normalize plate
    is_valid, normalized, error = TurkishPlateValidator.validate(vehicle.plate)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Invalid plate format: {error}")
    
    # Check apartment exists
    apartment = db.apartments.find_one({"id": vehicle.apartment_id})
    if not apartment:
        raise HTTPException(status_code=404, detail="Apartment not found")
    
    # Check quota
    current_count = db.vehicles.count_documents({
        "apartment_id": vehicle.apartment_id,
        "is_active": True
    })
    if current_count >= apartment.get("vehicle_quota", 2):
        raise HTTPException(status_code=400, detail="Vehicle quota exceeded for this apartment")
    
    # Check plate uniqueness
    existing = db.vehicles.find_one({"plate": normalized, "is_active": True})
    if existing:
        raise HTTPException(status_code=400, detail="Plate already registered")
    
    vehicle_id = str(uuid.uuid4())
    vehicle_doc = {
        "id": vehicle_id,
        "plate": normalized,
        "apartment_id": vehicle.apartment_id,
        "brand": vehicle.brand,
        "model": vehicle.model,
        "color": vehicle.color,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    db.vehicles.insert_one(vehicle_doc)
    
    # Refresh authorized plates
    if lpr_engine:
        lpr_engine.refresh_authorized_plates()
    
    vehicle_doc.pop("_id", None)
    return vehicle_doc

@app.get("/api/vehicles/{vehicle_id}")
async def get_vehicle(vehicle_id: str):
    """Get vehicle by ID"""
    vehicle = db.vehicles.find_one({"id": vehicle_id})
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    vehicle.pop("_id", None)
    return vehicle

@app.put("/api/vehicles/{vehicle_id}")
async def update_vehicle(vehicle_id: str, update: VehicleUpdate):
    """Update vehicle"""
    vehicle = db.vehicles.find_one({"id": vehicle_id})
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    
    # Validate plate if being updated
    if "plate" in update_data:
        is_valid, normalized, error = TurkishPlateValidator.validate(update_data["plate"])
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Invalid plate format: {error}")
        update_data["plate"] = normalized
    
    update_data["updated_at"] = datetime.utcnow()
    
    db.vehicles.update_one({"id": vehicle_id}, {"$set": update_data})
    
    # Refresh authorized plates
    if lpr_engine:
        lpr_engine.refresh_authorized_plates()
    
    return {"status": "updated"}

@app.delete("/api/vehicles/{vehicle_id}")
async def delete_vehicle(vehicle_id: str):
    """Delete vehicle"""
    result = db.vehicles.delete_one({"id": vehicle_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    
    # Refresh authorized plates
    if lpr_engine:
        lpr_engine.refresh_authorized_plates()
    
    return {"status": "deleted"}

@app.post("/api/vehicles/validate-plate")
async def validate_plate(plate: str = Body(..., embed=True)):
    """Validate a Turkish license plate"""
    is_valid, normalized, error = TurkishPlateValidator.validate(plate)
    result = {
        "input": plate,
        "is_valid": is_valid,
        "normalized": normalized,
        "error": error
    }
    
    if is_valid and normalized:
        city_code = TurkishPlateValidator.extract_city_code(normalized)
        if city_code:
            result["city_code"] = city_code
            result["city_name"] = TurkishPlateValidator.get_city_name(city_code)
    
    return result

# ==================== PLATE LOGS ====================

@app.get("/api/logs/plates")
async def list_plate_logs(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    camera_id: Optional[str] = None,
    plate: Optional[str] = None,
    authorized_only: bool = False,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """List plate detection logs"""
    query = {}
    
    if camera_id:
        query["camera_id"] = camera_id
    if plate:
        query["plate"] = {"$regex": plate, "$options": "i"}
    if authorized_only:
        query["is_authorized"] = True
    if start_date:
        query["timestamp"] = {"$gte": datetime.fromisoformat(start_date)}
    if end_date:
        if "timestamp" in query:
            query["timestamp"]["$lte"] = datetime.fromisoformat(end_date)
        else:
            query["timestamp"] = {"$lte": datetime.fromisoformat(end_date)}
    
    total = db.plate_logs.count_documents(query)
    logs = list(db.plate_logs.find(query).sort("timestamp", -1).skip(offset).limit(limit))
    
    for log in logs:
        log.pop("_id", None)
        if isinstance(log.get("timestamp"), datetime):
            log["timestamp"] = log["timestamp"].isoformat()
    
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "logs": logs
    }

@app.get("/api/logs/system")
async def list_system_logs(
    limit: int = Query(50, ge=1, le=500),
    level: Optional[str] = None,
    source: Optional[str] = None
):
    """List system logs"""
    query = {}
    if level:
        query["level"] = level
    if source:
        query["source"] = source
    
    logs = list(db.system_logs.find(query).sort("timestamp", -1).limit(limit))
    
    for log in logs:
        log.pop("_id", None)
        if isinstance(log.get("timestamp"), datetime):
            log["timestamp"] = log["timestamp"].isoformat()
    
    return logs

@app.get("/api/logs/recent")
async def get_recent_logs():
    """Get recent logs for real-time display"""
    return list(system_logs)

# ==================== DASHBOARD ====================

@app.get("/api/dashboard")
async def get_dashboard_data():
    """Get dashboard statistics"""
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Count today's plates
    total_today = db.plate_logs.count_documents({"timestamp": {"$gte": today_start}})
    authorized = db.plate_logs.count_documents({
        "timestamp": {"$gte": today_start},
        "is_authorized": True
    })
    unauthorized = db.plate_logs.count_documents({
        "timestamp": {"$gte": today_start},
        "is_authorized": False
    })
    
    # Get queue stats
    queue_stats = lpr_engine.get_queue_stats() if lpr_engine else {
        "queue_size": 0,
        "max_size": 20,
        "is_processing": False,
        "frames_dropped": 0,
        "plates_processed": 0,
        "avg_processing_time_ms": 0
    }
    
    # Get camera count
    active_cameras = lpr_engine._camera_manager.active_camera_count if lpr_engine else 0
    
    # Determine system health
    if queue_stats["queue_size"] > queue_stats["max_size"] * 0.9:
        health = "critical"
    elif queue_stats["queue_size"] > queue_stats["max_size"] * 0.6:
        health = "warning"
    else:
        health = "healthy"
    
    return {
        "total_plates_today": total_today,
        "authorized_entries": authorized,
        "unauthorized_attempts": unauthorized,
        "active_cameras": active_cameras,
        "queue_status": queue_stats,
        "system_health": health,
        "engine_running": lpr_engine._running if lpr_engine else False,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/api/dashboard/activity")
async def get_activity_chart(hours: int = Query(24, ge=1, le=168)):
    """Get activity data for chart"""
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours)
    
    # Aggregate by hour
    pipeline = [
        {"$match": {"timestamp": {"$gte": start_time, "$lte": end_time}}},
        {"$group": {
            "_id": {
                "$dateToString": {"format": "%Y-%m-%d %H:00", "date": "$timestamp"}
            },
            "total": {"$sum": 1},
            "authorized": {"$sum": {"$cond": ["$is_authorized", 1, 0]}},
            "unauthorized": {"$sum": {"$cond": ["$is_authorized", 0, 1]}}
        }},
        {"$sort": {"_id": 1}}
    ]
    
    results = list(db.plate_logs.aggregate(pipeline))
    
    return {
        "period_hours": hours,
        "data": results
    }

# ==================== WEBSOCKET ====================

@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await websocket.accept()
    connected_websockets.append(websocket)
    
    try:
        # Send initial status
        await websocket.send_json({
            "type": "connected",
            "data": {
                "status": "connected",
                "engine_running": lpr_engine._running if lpr_engine else False
            }
        })
        
        # Send recent logs
        for log in system_logs:
            await websocket.send_json({"type": "log", "data": log})
        
        # Keep connection alive
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                # Handle ping/pong
                if data == "ping":
                    await websocket.send_text("pong")
            except asyncio.TimeoutError:
                # Send heartbeat
                await websocket.send_json({"type": "heartbeat", "timestamp": datetime.utcnow().isoformat()})
    
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in connected_websockets:
            connected_websockets.remove(websocket)

# ==================== TEST ENDPOINTS ====================

@app.post("/api/test/simulate-plate")
async def simulate_plate_detection(
    plate: str = Body(...),
    camera_type: str = Body("entry")
):
    """Simulate a plate detection for testing"""
    is_valid, normalized, error = TurkishPlateValidator.validate(plate)
    
    if not is_valid:
        return {
            "success": False,
            "error": error,
            "plate": plate
        }
    
    # Check authorization
    vehicle = db.vehicles.find_one({"plate": normalized, "is_active": True})
    is_authorized = vehicle is not None
    apartment_id = vehicle["apartment_id"] if vehicle else None
    
    # Create log entry
    log_entry = {
        "id": str(uuid.uuid4()),
        "plate": normalized,
        "camera_id": "test",
        "camera_name": "Test Camera",
        "camera_type": camera_type,
        "confidence": 0.95,
        "is_valid": True,
        "is_authorized": is_authorized,
        "apartment_id": apartment_id,
        "gate_triggered": is_authorized,
        "processing_time_ms": 50.0,
        "timestamp": datetime.utcnow()
    }
    
    db.plate_logs.insert_one(log_entry)
    log_entry.pop("_id", None)
    log_entry["timestamp"] = log_entry["timestamp"].isoformat()
    
    # Broadcast
    await broadcast_log({
        "id": str(uuid.uuid4()),
        "level": "INFO" if is_authorized else "WARNING",
        "message": f"Test: {normalized} | Auth: {is_authorized}",
        "source": "test",
        "timestamp": datetime.utcnow().isoformat()
    })
    
    return {
        "success": True,
        "result": log_entry
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
