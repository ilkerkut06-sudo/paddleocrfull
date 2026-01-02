"""SQLite Database Module for Turkish LPR System

Simple SQLite database - no installation required!
Database file: lpr_database.db
"""
import os
import sqlite3
import json
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
import threading

# Database file path
DB_PATH = os.path.join(os.path.dirname(__file__), 'lpr_database.db')

# Thread-local storage for connections
_local = threading.local()

def get_connection():
    """Get thread-local database connection"""
    if not hasattr(_local, 'connection') or _local.connection is None:
        _local.connection = sqlite3.connect(DB_PATH, check_same_thread=False)
        _local.connection.row_factory = sqlite3.Row
    return _local.connection

@contextmanager
def get_db():
    """Context manager for database operations"""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e

def init_database():
    """Initialize database tables"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Cameras table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cameras (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                source TEXT NOT NULL,
                camera_type TEXT DEFAULT 'entry',
                roi TEXT DEFAULT '{}',
                enabled INTEGER DEFAULT 1,
                priority INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        
        # Apartments table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS apartments (
                id TEXT PRIMARY KEY,
                block TEXT NOT NULL,
                number TEXT NOT NULL,
                owner_name TEXT NOT NULL,
                phone TEXT,
                vehicle_quota INTEGER DEFAULT 2,
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        
        # Vehicles table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vehicles (
                id TEXT PRIMARY KEY,
                plate TEXT NOT NULL,
                apartment_id TEXT,
                brand TEXT,
                model TEXT,
                color TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT,
                FOREIGN KEY (apartment_id) REFERENCES apartments(id)
            )
        ''')
        
        # Plate logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS plate_logs (
                id TEXT PRIMARY KEY,
                plate TEXT NOT NULL,
                camera_id TEXT,
                camera_name TEXT,
                camera_type TEXT,
                confidence REAL,
                is_valid INTEGER,
                is_authorized INTEGER,
                apartment_id TEXT,
                gate_triggered INTEGER DEFAULT 0,
                processing_time_ms REAL,
                timestamp TEXT
            )
        ''')
        
        # System logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS system_logs (
                id TEXT PRIMARY KEY,
                level TEXT,
                message TEXT,
                source TEXT,
                details TEXT,
                timestamp TEXT
            )
        ''')
        
        # Settings table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                id TEXT PRIMARY KEY,
                performance_mode TEXT DEFAULT 'low_end',
                gpu_available INTEGER DEFAULT 0,
                gpu_enabled INTEGER DEFAULT 0,
                active_cameras INTEGER DEFAULT 1,
                gate_api_url TEXT,
                gate_api_enabled INTEGER DEFAULT 0,
                auto_gate_trigger INTEGER DEFAULT 1,
                log_retention_days INTEGER DEFAULT 30,
                updated_at TEXT
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_vehicles_plate ON vehicles(plate)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_plate_logs_timestamp ON plate_logs(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_plate_logs_plate ON plate_logs(plate)')
        
        conn.commit()
        print(f"[OK] Database initialized: {DB_PATH}")

def row_to_dict(row) -> Optional[Dict]:
    """Convert sqlite3.Row to dictionary"""
    if row is None:
        return None
    return dict(row)

def rows_to_list(rows) -> List[Dict]:
    """Convert list of rows to list of dictionaries"""
    return [dict(row) for row in rows]

# ==================== CAMERA OPERATIONS ====================

def get_cameras() -> List[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM cameras ORDER BY priority, name')
        rows = cursor.fetchall()
        result = []
        for row in rows:
            d = dict(row)
            d['roi'] = json.loads(d['roi']) if d['roi'] else {}
            d['enabled'] = bool(d['enabled'])
            result.append(d)
        return result

def get_camera(camera_id: str) -> Optional[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM cameras WHERE id = ?', (camera_id,))
        row = cursor.fetchone()
        if row:
            d = dict(row)
            d['roi'] = json.loads(d['roi']) if d['roi'] else {}
            d['enabled'] = bool(d['enabled'])
            return d
        return None

def create_camera(data: Dict) -> Dict:
    camera_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    roi = json.dumps(data.get('roi', {'x': 0, 'y': 0, 'width': 800, 'height': 480, 'enabled': True}))
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO cameras (id, name, source, camera_type, roi, enabled, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (camera_id, data['name'], data['source'], data.get('camera_type', 'entry'),
              roi, 1, data.get('priority', 1), now, now))
    
    return get_camera(camera_id)

def update_camera(camera_id: str, data: Dict) -> bool:
    now = datetime.utcnow().isoformat()
    updates = []
    values = []
    
    for key in ['name', 'source', 'camera_type', 'priority']:
        if key in data and data[key] is not None:
            updates.append(f'{key} = ?')
            values.append(data[key])
    
    if 'roi' in data and data['roi'] is not None:
        updates.append('roi = ?')
        values.append(json.dumps(data['roi']))
    
    if 'enabled' in data and data['enabled'] is not None:
        updates.append('enabled = ?')
        values.append(1 if data['enabled'] else 0)
    
    if not updates:
        return False
    
    updates.append('updated_at = ?')
    values.append(now)
    values.append(camera_id)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f'UPDATE cameras SET {", ".join(updates)} WHERE id = ?', values)
        return cursor.rowcount > 0

def delete_camera(camera_id: str) -> bool:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM cameras WHERE id = ?', (camera_id,))
        return cursor.rowcount > 0

# ==================== APARTMENT OPERATIONS ====================

def get_apartments() -> List[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM apartments ORDER BY block, number')
        apartments = rows_to_list(cursor.fetchall())
        
        # Add vehicle count
        for apt in apartments:
            cursor.execute('SELECT COUNT(*) as count FROM vehicles WHERE apartment_id = ? AND is_active = 1', (apt['id'],))
            apt['vehicle_count'] = cursor.fetchone()['count']
        
        return apartments

def get_apartment(apartment_id: str) -> Optional[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM apartments WHERE id = ?', (apartment_id,))
        row = cursor.fetchone()
        if row:
            apt = dict(row)
            cursor.execute('SELECT * FROM vehicles WHERE apartment_id = ?', (apartment_id,))
            apt['vehicles'] = rows_to_list(cursor.fetchall())
            return apt
        return None

def create_apartment(data: Dict) -> Dict:
    apartment_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO apartments (id, block, number, owner_name, phone, vehicle_quota, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (apartment_id, data['block'], data['number'], data['owner_name'],
              data.get('phone'), data.get('vehicle_quota', 2), now, now))
    
    return get_apartment(apartment_id)

def update_apartment(apartment_id: str, data: Dict) -> bool:
    now = datetime.utcnow().isoformat()
    updates = []
    values = []
    
    for key in ['block', 'number', 'owner_name', 'phone', 'vehicle_quota']:
        if key in data and data[key] is not None:
            updates.append(f'{key} = ?')
            values.append(data[key])
    
    if not updates:
        return False
    
    updates.append('updated_at = ?')
    values.append(now)
    values.append(apartment_id)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f'UPDATE apartments SET {", ".join(updates)} WHERE id = ?', values)
        return cursor.rowcount > 0

def delete_apartment(apartment_id: str) -> bool:
    with get_db() as conn:
        cursor = conn.cursor()
        # Delete vehicles first
        cursor.execute('DELETE FROM vehicles WHERE apartment_id = ?', (apartment_id,))
        cursor.execute('DELETE FROM apartments WHERE id = ?', (apartment_id,))
        return cursor.rowcount > 0

# ==================== VEHICLE OPERATIONS ====================

def get_vehicles(apartment_id: str = None) -> List[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        if apartment_id:
            cursor.execute('SELECT * FROM vehicles WHERE apartment_id = ? ORDER BY plate', (apartment_id,))
        else:
            cursor.execute('SELECT * FROM vehicles ORDER BY plate')
        
        vehicles = []
        for row in cursor.fetchall():
            v = dict(row)
            v['is_active'] = bool(v['is_active'])
            # Get apartment name
            cursor.execute('SELECT block, number FROM apartments WHERE id = ?', (v['apartment_id'],))
            apt = cursor.fetchone()
            if apt:
                v['apartment_name'] = f"{apt['block']}-{apt['number']}"
            vehicles.append(v)
        
        return vehicles

def get_vehicle(vehicle_id: str) -> Optional[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM vehicles WHERE id = ?', (vehicle_id,))
        row = cursor.fetchone()
        if row:
            v = dict(row)
            v['is_active'] = bool(v['is_active'])
            return v
        return None

def get_vehicle_by_plate(plate: str) -> Optional[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM vehicles WHERE plate = ? AND is_active = 1', (plate,))
        row = cursor.fetchone()
        if row:
            v = dict(row)
            v['is_active'] = bool(v['is_active'])
            return v
        return None

def create_vehicle(data: Dict) -> Dict:
    vehicle_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO vehicles (id, plate, apartment_id, brand, model, color, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
        ''', (vehicle_id, data['plate'], data['apartment_id'], data.get('brand'),
              data.get('model'), data.get('color'), now, now))
    
    return get_vehicle(vehicle_id)

def update_vehicle(vehicle_id: str, data: Dict) -> bool:
    now = datetime.utcnow().isoformat()
    updates = []
    values = []
    
    for key in ['plate', 'apartment_id', 'brand', 'model', 'color']:
        if key in data and data[key] is not None:
            updates.append(f'{key} = ?')
            values.append(data[key])
    
    if 'is_active' in data and data['is_active'] is not None:
        updates.append('is_active = ?')
        values.append(1 if data['is_active'] else 0)
    
    if not updates:
        return False
    
    updates.append('updated_at = ?')
    values.append(now)
    values.append(vehicle_id)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f'UPDATE vehicles SET {", ".join(updates)} WHERE id = ?', values)
        return cursor.rowcount > 0

def delete_vehicle(vehicle_id: str) -> bool:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM vehicles WHERE id = ?', (vehicle_id,))
        return cursor.rowcount > 0

def get_vehicle_count(apartment_id: str) -> int:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM vehicles WHERE apartment_id = ? AND is_active = 1', (apartment_id,))
        return cursor.fetchone()['count']

def get_all_authorized_plates() -> Dict[str, str]:
    """Get all authorized plates with their apartment IDs"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT plate, apartment_id FROM vehicles WHERE is_active = 1')
        return {row['plate']: row['apartment_id'] for row in cursor.fetchall()}

# ==================== PLATE LOG OPERATIONS ====================

def create_plate_log(data: Dict) -> str:
    log_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO plate_logs (id, plate, camera_id, camera_name, camera_type, confidence,
                                   is_valid, is_authorized, apartment_id, gate_triggered, processing_time_ms, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (log_id, data['plate'], data.get('camera_id'), data.get('camera_name'),
              data.get('camera_type'), data.get('confidence', 0), 
              1 if data.get('is_valid') else 0, 1 if data.get('is_authorized') else 0,
              data.get('apartment_id'), 1 if data.get('gate_triggered') else 0,
              data.get('processing_time_ms', 0), data.get('timestamp', now)))
    
    return log_id

def get_plate_logs(limit: int = 50, offset: int = 0, camera_id: str = None, 
                   plate: str = None, authorized_only: bool = False) -> Dict:
    with get_db() as conn:
        cursor = conn.cursor()
        
        where_clauses = []
        values = []
        
        if camera_id:
            where_clauses.append('camera_id = ?')
            values.append(camera_id)
        if plate:
            where_clauses.append('plate LIKE ?')
            values.append(f'%{plate}%')
        if authorized_only:
            where_clauses.append('is_authorized = 1')
        
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        
        # Get total count
        cursor.execute(f'SELECT COUNT(*) as count FROM plate_logs {where_sql}', values)
        total = cursor.fetchone()['count']
        
        # Get logs
        cursor.execute(f'''
            SELECT * FROM plate_logs {where_sql}
            ORDER BY timestamp DESC LIMIT ? OFFSET ?
        ''', values + [limit, offset])
        
        logs = []
        for row in cursor.fetchall():
            log = dict(row)
            log['is_valid'] = bool(log['is_valid'])
            log['is_authorized'] = bool(log['is_authorized'])
            log['gate_triggered'] = bool(log['gate_triggered'])
            logs.append(log)
        
        return {'total': total, 'offset': offset, 'limit': limit, 'logs': logs}

# ==================== SYSTEM LOG OPERATIONS ====================

def create_system_log(level: str, message: str, source: str, details: Dict = None):
    log_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO system_logs (id, level, message, source, details, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (log_id, level, message, source, json.dumps(details) if details else None, now))

def get_system_logs(limit: int = 50, level: str = None, source: str = None) -> List[Dict]:
    with get_db() as conn:
        cursor = conn.cursor()
        
        where_clauses = []
        values = []
        
        if level:
            where_clauses.append('level = ?')
            values.append(level)
        if source:
            where_clauses.append('source = ?')
            values.append(source)
        
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        
        cursor.execute(f'''
            SELECT * FROM system_logs {where_sql}
            ORDER BY timestamp DESC LIMIT ?
        ''', values + [limit])
        
        logs = []
        for row in cursor.fetchall():
            log = dict(row)
            log['details'] = json.loads(log['details']) if log['details'] else None
            logs.append(log)
        
        return logs

# ==================== SETTINGS OPERATIONS ====================

def get_settings() -> Dict:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM settings WHERE id = ?', ('system_settings',))
        row = cursor.fetchone()
        if row:
            s = dict(row)
            s['gpu_available'] = bool(s['gpu_available'])
            s['gpu_enabled'] = bool(s['gpu_enabled'])
            s['gate_api_enabled'] = bool(s['gate_api_enabled'])
            s['auto_gate_trigger'] = bool(s['auto_gate_trigger'])
            return s
        return None

def init_settings(gpu_available: bool, recommended_mode: str):
    """Initialize default settings if not exist"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM settings WHERE id = ?', ('system_settings',))
        if cursor.fetchone() is None:
            now = datetime.utcnow().isoformat()
            cursor.execute('''
                INSERT INTO settings (id, performance_mode, gpu_available, gpu_enabled, 
                                     active_cameras, auto_gate_trigger, log_retention_days, updated_at)
                VALUES (?, ?, ?, ?, 1, 1, 30, ?)
            ''', ('system_settings', recommended_mode, 1 if gpu_available else 0, 
                  1 if gpu_available else 0, now))
            print("[OK] Default settings initialized")

def update_settings(data: Dict) -> bool:
    now = datetime.utcnow().isoformat()
    updates = []
    values = []
    
    for key in ['performance_mode', 'active_cameras', 'gate_api_url', 'log_retention_days']:
        if key in data and data[key] is not None:
            updates.append(f'{key} = ?')
            values.append(data[key])
    
    for key in ['gpu_enabled', 'gate_api_enabled', 'auto_gate_trigger']:
        if key in data and data[key] is not None:
            updates.append(f'{key} = ?')
            values.append(1 if data[key] else 0)
    
    if not updates:
        return False
    
    updates.append('updated_at = ?')
    values.append(now)
    values.append('system_settings')
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(f'UPDATE settings SET {", ".join(updates)} WHERE id = ?', values)
        return cursor.rowcount > 0

# ==================== STATISTICS ====================

def get_today_stats() -> Dict:
    """Get today's statistics"""
    today = datetime.utcnow().strftime('%Y-%m-%d')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) as total FROM plate_logs 
            WHERE timestamp LIKE ?
        ''', (f'{today}%',))
        total = cursor.fetchone()['total']
        
        cursor.execute('''
            SELECT COUNT(*) as authorized FROM plate_logs 
            WHERE timestamp LIKE ? AND is_authorized = 1
        ''', (f'{today}%',))
        authorized = cursor.fetchone()['authorized']
        
        cursor.execute('''
            SELECT COUNT(*) as unauthorized FROM plate_logs 
            WHERE timestamp LIKE ? AND is_authorized = 0
        ''', (f'{today}%',))
        unauthorized = cursor.fetchone()['unauthorized']
        
        return {
            'total_plates_today': total,
            'authorized_entries': authorized,
            'unauthorized_attempts': unauthorized
        }

# Initialize on import
init_database()
