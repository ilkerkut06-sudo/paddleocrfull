"""Turkish LPR System - FastAPI Server (SQLite Version)

Commercial-grade License Plate Recognition API
No MongoDB required - uses SQLite database.
"""
import os
import sys
import logging
import asyncio
import uuid
import base64
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from collections import deque

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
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
    CameraCreate, CameraUpdate, ROI,
    ApartmentCreate, ApartmentUpdate,
    VehicleCreate, VehicleUpdate,
    SystemSettingsUpdate, CameraType
)
from turkish_plate_validator import TurkishPlateValidator
from gpu_detector import HardwareDetector
from language_manager import get_language_manager, LanguageManager

# Import SQLite database
import database as db

# Global state
lpr_engine = None
language_manager: Optional[LanguageManager] = None
connected_websockets: List[WebSocket] = []
system_logs: deque = deque(maxlen=100)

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
    logger.info("Starting Turkish LPR System (SQLite)...")
    
    # Initialize language manager
    language_manager = get_language_manager()
    logger.info(f"Languages loaded: {[l['code'] for l in language_manager.get_available_languages()]}")
    
    # Initialize database (auto-creates tables)
    logger.info(f"Database: {db.DB_PATH}")
    
    # Initialize default settings
    hardware = HardwareDetector.get_hardware_summary()
    db.init_settings(
        gpu_available=hardware['gpu']['cuda_available'],
        recommended_mode=hardware['recommended_mode']
    )
    
    # Initialize LPR Engine (lazy load to avoid startup issues)
    try:
        from lpr_engine import LPREngine
        from camera_manager import CameraConfig
        
        # Create a simple wrapper for database operations
        class DBWrapper:
            def __init__(self):
                pass
            
            @property
            def vehicles(self):
                return self
            
            @property
            def settings(self):
                return self
            
            @property
            def plate_logs(self):
                return self
            
            @property
            def system_logs(self):
                return self
            
            def find(self, query=None):
                if query and 'is_active' in query:
                    vehicles = db.get_vehicles()
                    return [{'plate': v['plate'], 'apartment_id': v['apartment_id']} 
                            for v in vehicles if v['is_active']]
                return []
            
            def find_one(self, query):
                if query.get('id') == 'system_settings':
                    return db.get_settings()
                return None
            
            def insert_one(self, doc):
                pass
        
        lpr_engine = LPREngine(db=DBWrapper())
        lpr_engine.initialize()
        lpr_engine.set_log_callback(log_callback)
        
        # Load cameras
        cameras = db.get_cameras()
        for cam in cameras:
            if cam['enabled']:
                config = CameraConfig(
                    id=cam['id'],
                    name=cam['name'],
                    source=cam['source'],
                    camera_type=cam.get('camera_type', 'entry'),
                    roi=cam.get('roi'),
                    enabled=cam.get('enabled', True),
                    priority=cam.get('priority', 1)
                )
                lpr_engine.add_camera(config)
        
        logger.info(f"Loaded {len(cameras)} cameras")
        
    except Exception as e:
        logger.warning(f"LPR Engine initialization skipped: {e}")
        lpr_engine = None
    
    yield
    
    # Shutdown
    logger.info("Shutting down Turkish LPR System...")
    if lpr_engine:
        lpr_engine.stop()

# Create FastAPI app
app = FastAPI(
    title="Turkish LPR System",
    description="License Plate Recognition API (SQLite)",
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
        "version": "1.0.0",
        "database": "SQLite"
    }

@app.get("/api/status")
async def get_system_status():
    """Get complete system status"""
    hardware = HardwareDetector.get_hardware_summary()
    engine_running = lpr_engine._running if lpr_engine else False
    
    return {
        "status": "running" if engine_running else "stopped",
        "hardware": hardware,
        "database": db.DB_PATH,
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
    return {"code": lang_code, "translations": translations}

@app.post("/api/languages/{lang_code}/reload")
async def reload_languages(lang_code: str = None):
    """Reload all language files"""
    language_manager.reload_languages()
    return {"status": "reloaded", "languages": language_manager.get_available_languages()}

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
        return {"running": False}
    return lpr_engine.get_engine_stats()

# ==================== SETTINGS ====================

@app.get("/api/settings")
async def get_settings():
    """Get system settings"""
    settings = db.get_settings()
    return settings or {}

@app.put("/api/settings")
async def update_settings(update: SystemSettingsUpdate):
    """Update system settings"""
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    db.update_settings(update_data)
    
    # Apply performance mode change to engine
    if update.performance_mode and lpr_engine:
        try:
            mode = PerformanceMode(update.performance_mode)
            lpr_engine.set_performance_mode(mode)
        except:
            pass
    
    return {"status": "updated"}

@app.get("/api/performance-modes")
async def get_performance_modes():
    """Get available performance modes"""
    return {mode.value: Config.PERFORMANCE_SETTINGS[mode] for mode in PerformanceMode}

# ==================== CAMERAS ====================

@app.get("/api/cameras")
async def list_cameras():
    """List all cameras"""
    cameras = db.get_cameras()
    
    # Add runtime status
    if lpr_engine:
        statuses = {s["id"]: s for s in lpr_engine.get_camera_status() if s}
        for cam in cameras:
            if cam["id"] in statuses:
                cam["runtime_status"] = statuses[cam["id"]]["status"]
            else:
                cam["runtime_status"] = "disconnected"
    else:
        for cam in cameras:
            cam["runtime_status"] = "disconnected"
    
    return cameras

@app.post("/api/cameras")
async def create_camera(camera: CameraCreate):
    """Create a new camera"""
    roi = camera.roi.model_dump() if camera.roi else None
    camera_doc = db.create_camera({
        'name': camera.name,
        'source': camera.source,
        'camera_type': camera.camera_type.value,
        'roi': roi,
        'priority': camera.priority
    })
    
    # Add to engine
    if lpr_engine:
        from camera_manager import CameraConfig
        config = CameraConfig(
            id=camera_doc['id'],
            name=camera.name,
            source=camera.source,
            camera_type=camera.camera_type.value,
            roi=camera_doc.get('roi'),
            enabled=True,
            priority=camera.priority
        )
        lpr_engine.add_camera(config)
    
    return camera_doc

@app.get("/api/cameras/{camera_id}")
async def get_camera(camera_id: str):
    """Get camera by ID"""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera

@app.put("/api/cameras/{camera_id}")
async def update_camera(camera_id: str, update: CameraUpdate):
    """Update camera"""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if 'camera_type' in update_data:
        update_data['camera_type'] = update_data['camera_type'].value
    if 'roi' in update_data:
        update_data['roi'] = update_data['roi'].model_dump()
    
    db.update_camera(camera_id, update_data)
    return {"status": "updated"}

@app.delete("/api/cameras/{camera_id}")
async def delete_camera(camera_id: str):
    """Delete camera"""
    if not db.delete_camera(camera_id):
        raise HTTPException(status_code=404, detail="Camera not found")
    
    if lpr_engine:
        lpr_engine.remove_camera(camera_id)
    
    return {"status": "deleted"}

@app.put("/api/cameras/{camera_id}/roi")
async def update_camera_roi(camera_id: str, roi: ROI):
    """Update camera ROI"""
    camera = db.get_camera(camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    db.update_camera(camera_id, {'roi': roi.model_dump()})
    return {"status": "updated", "roi": roi.model_dump()}

# ==================== APARTMENTS ====================

@app.get("/api/apartments")
async def list_apartments():
    """List all apartments"""
    return db.get_apartments()

@app.post("/api/apartments")
async def create_apartment(apartment: ApartmentCreate):
    """Create a new apartment"""
    apt_doc = db.create_apartment(apartment.model_dump())
    return apt_doc

@app.get("/api/apartments/{apartment_id}")
async def get_apartment(apartment_id: str):
    """Get apartment by ID"""
    apartment = db.get_apartment(apartment_id)
    if not apartment:
        raise HTTPException(status_code=404, detail="Apartment not found")
    return apartment

@app.put("/api/apartments/{apartment_id}")
async def update_apartment(apartment_id: str, update: ApartmentUpdate):
    """Update apartment"""
    if not db.get_apartment(apartment_id):
        raise HTTPException(status_code=404, detail="Apartment not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    db.update_apartment(apartment_id, update_data)
    return {"status": "updated"}

@app.delete("/api/apartments/{apartment_id}")
async def delete_apartment(apartment_id: str):
    """Delete apartment and its vehicles"""
    if not db.delete_apartment(apartment_id):
        raise HTTPException(status_code=404, detail="Apartment not found")
    return {"status": "deleted"}

# ==================== VEHICLES ====================

@app.get("/api/vehicles")
async def list_vehicles(apartment_id: Optional[str] = None):
    """List vehicles"""
    return db.get_vehicles(apartment_id)

@app.post("/api/vehicles")
async def create_vehicle(vehicle: VehicleCreate):
    """Create a new vehicle"""
    # Validate plate
    is_valid, normalized, error = TurkishPlateValidator.validate(vehicle.plate)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Invalid plate format: {error}")
    
    # Check apartment
    apartment = db.get_apartment(vehicle.apartment_id)
    if not apartment:
        raise HTTPException(status_code=404, detail="Apartment not found")
    
    # Check quota
    current_count = db.get_vehicle_count(vehicle.apartment_id)
    if current_count >= apartment.get('vehicle_quota', 2):
        raise HTTPException(status_code=400, detail="Vehicle quota exceeded")
    
    # Check plate uniqueness
    if db.get_vehicle_by_plate(normalized):
        raise HTTPException(status_code=400, detail="Plate already registered")
    
    vehicle_doc = db.create_vehicle({
        'plate': normalized,
        'apartment_id': vehicle.apartment_id,
        'brand': vehicle.brand,
        'model': vehicle.model,
        'color': vehicle.color
    })
    
    return vehicle_doc

@app.get("/api/vehicles/{vehicle_id}")
async def get_vehicle(vehicle_id: str):
    """Get vehicle by ID"""
    vehicle = db.get_vehicle(vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return vehicle

@app.put("/api/vehicles/{vehicle_id}")
async def update_vehicle(vehicle_id: str, update: VehicleUpdate):
    """Update vehicle"""
    if not db.get_vehicle(vehicle_id):
        raise HTTPException(status_code=404, detail="Vehicle not found")
    
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    
    if 'plate' in update_data:
        is_valid, normalized, error = TurkishPlateValidator.validate(update_data['plate'])
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Invalid plate: {error}")
        update_data['plate'] = normalized
    
    db.update_vehicle(vehicle_id, update_data)
    return {"status": "updated"}

@app.delete("/api/vehicles/{vehicle_id}")
async def delete_vehicle(vehicle_id: str):
    """Delete vehicle"""
    if not db.delete_vehicle(vehicle_id):
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"status": "deleted"}

@app.post("/api/vehicles/validate-plate")
async def validate_plate(plate: str = Body(..., embed=True)):
    """Validate a Turkish license plate"""
    is_valid, normalized, error = TurkishPlateValidator.validate(plate)
    result = {"input": plate, "is_valid": is_valid, "normalized": normalized, "error": error}
    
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
    authorized_only: bool = False
):
    """List plate detection logs"""
    return db.get_plate_logs(limit, offset, camera_id, plate, authorized_only)

@app.get("/api/logs/system")
async def list_system_logs(
    limit: int = Query(50, ge=1, le=500),
    level: Optional[str] = None,
    source: Optional[str] = None
):
    """List system logs"""
    return db.get_system_logs(limit, level, source)

@app.get("/api/logs/recent")
async def get_recent_logs():
    """Get recent logs for real-time display"""
    return list(system_logs)

# ==================== DASHBOARD ====================

@app.get("/api/dashboard")
async def get_dashboard_data():
    """Get dashboard statistics"""
    stats = db.get_today_stats()
    
    # Get queue stats
    queue_stats = {
        "queue_size": 0,
        "max_size": 10,
        "is_processing": False,
        "frames_dropped": 0,
        "plates_processed": 0,
        "avg_processing_time_ms": 0
    }
    
    if lpr_engine:
        queue_stats = lpr_engine.get_queue_stats()
    
    # Get camera count
    cameras = db.get_cameras()
    active_cameras = sum(1 for c in cameras if c.get('enabled'))
    
    # Determine system health
    if queue_stats["queue_size"] > queue_stats["max_size"] * 0.9:
        health = "critical"
    elif queue_stats["queue_size"] > queue_stats["max_size"] * 0.6:
        health = "warning"
    else:
        health = "healthy"
    
    return {
        "total_plates_today": stats['total_plates_today'],
        "authorized_entries": stats['authorized_entries'],
        "unauthorized_attempts": stats['unauthorized_attempts'],
        "active_cameras": active_cameras,
        "queue_status": queue_stats,
        "system_health": health,
        "engine_running": lpr_engine._running if lpr_engine else False,
        "timestamp": datetime.utcnow().isoformat()
    }

# ==================== WEBSOCKET ====================

@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await websocket.accept()
    connected_websockets.append(websocket)
    
    try:
        await websocket.send_json({
            "type": "connected",
            "data": {"status": "connected", "engine_running": lpr_engine._running if lpr_engine else False}
        })
        
        for log in system_logs:
            await websocket.send_json({"type": "log", "data": log})
        
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                if data == "ping":
                    await websocket.send_text("pong")
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "heartbeat", "timestamp": datetime.utcnow().isoformat()})
    
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in connected_websockets:
            connected_websockets.remove(websocket)

# ==================== TEST ENDPOINTS ====================

@app.post("/api/test/simulate-plate")
async def simulate_plate_detection(plate: str = Body(...), camera_type: str = Body("entry")):
    """Simulate a plate detection for testing"""
    is_valid, normalized, error = TurkishPlateValidator.validate(plate)
    
    if not is_valid:
        return {"success": False, "error": error, "plate": plate}
    
    # Check authorization
    vehicle = db.get_vehicle_by_plate(normalized)
    is_authorized = vehicle is not None
    apartment_id = vehicle['apartment_id'] if vehicle else None
    
    # Create log entry
    log_id = db.create_plate_log({
        'plate': normalized,
        'camera_id': 'test',
        'camera_name': 'Test Camera',
        'camera_type': camera_type,
        'confidence': 0.95,
        'is_valid': True,
        'is_authorized': is_authorized,
        'apartment_id': apartment_id,
        'gate_triggered': is_authorized,
        'processing_time_ms': 50.0,
        'timestamp': datetime.utcnow().isoformat()
    })
    
    result = {
        'id': log_id,
        'plate': normalized,
        'camera_type': camera_type,
        'is_authorized': is_authorized,
        'gate_triggered': is_authorized,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    # Broadcast log
    await broadcast_log({
        "id": str(uuid.uuid4()),
        "level": "INFO" if is_authorized else "WARNING",
        "message": f"Test: {normalized} | Auth: {is_authorized}",
        "source": "test",
        "timestamp": datetime.utcnow().isoformat()
    })
    
    return {"success": True, "result": result}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
