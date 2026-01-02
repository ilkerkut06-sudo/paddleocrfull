import React, { useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';
import './App.css';
import { LanguageProvider, useLanguage } from './LanguageContext';
import {
  Camera, Play, Square, Settings, Activity, Car, Building2,
  AlertTriangle, CheckCircle, XCircle, RefreshCw, Wifi, WifiOff,
  Cpu, HardDrive, Monitor, Clock, ChevronDown, ChevronUp,
  Plus, Trash2, Edit, Eye, BarChart3, List, Grid, Maximize2,
  Shield, ShieldAlert, ShieldCheck, Gauge, Zap, Server, Globe
} from 'lucide-react';

const API_URL = process.env.REACT_APP_BACKEND_URL || '';

// API client
const api = axios.create({
  baseURL: API_URL,
  timeout: 10000,
});

// ==================== COMPONENTS ====================

// Status Badge Component
const StatusBadge = ({ status }) => {
  const colors = {
    healthy: 'bg-green-500/20 text-green-400 border-green-500/30',
    warning: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
    critical: 'bg-red-500/20 text-red-400 border-red-500/30',
    connected: 'bg-green-500/20 text-green-400 border-green-500/30',
    disconnected: 'bg-gray-500/20 text-gray-400 border-gray-500/30',
    error: 'bg-red-500/20 text-red-400 border-red-500/30',
    running: 'bg-green-500/20 text-green-400 border-green-500/30',
    stopped: 'bg-gray-500/20 text-gray-400 border-gray-500/30',
  };

  return (
    <span className={`px-2 py-1 rounded-full text-xs font-medium border ${colors[status] || colors.disconnected}`}>
      {status?.toUpperCase()}
    </span>
  );
};

// Stat Card Component
const StatCard = ({ icon: Icon, label, value, subValue, color = 'blue' }) => {
  const colors = {
    blue: 'from-blue-500/20 to-blue-600/10 border-blue-500/30',
    green: 'from-green-500/20 to-green-600/10 border-green-500/30',
    red: 'from-red-500/20 to-red-600/10 border-red-500/30',
    yellow: 'from-yellow-500/20 to-yellow-600/10 border-yellow-500/30',
    purple: 'from-purple-500/20 to-purple-600/10 border-purple-500/30',
  };

  const iconColors = {
    blue: 'text-blue-400',
    green: 'text-green-400',
    red: 'text-red-400',
    yellow: 'text-yellow-400',
    purple: 'text-purple-400',
  };

  return (
    <div className={`bg-gradient-to-br ${colors[color]} border rounded-xl p-4`}>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-gray-400 text-sm">{label}</p>
          <p className="text-2xl font-bold mt-1">{value}</p>
          {subValue && <p className="text-gray-500 text-xs mt-1">{subValue}</p>}
        </div>
        <Icon className={`w-10 h-10 ${iconColors[color]} opacity-80`} />
      </div>
    </div>
  );
};

// Camera Feed Component
const CameraFeed = ({ camera, onEdit, onDelete, t }) => {
  const statusColor = {
    connected: 'border-green-500',
    disconnected: 'border-gray-600',
    error: 'border-red-500',
    connecting: 'border-yellow-500',
  };

  return (
    <div className={`camera-feed ${statusColor[camera?.runtime_status] || 'border-gray-600'} relative`}>
      {/* Header */}
      <div className="flex items-center justify-between p-2 bg-slate-800/80 border-b border-slate-700">
        <div className="flex items-center gap-2">
          <Camera className="w-4 h-4 text-blue-400" />
          <span className="font-medium text-sm">{camera?.name}</span>
          <span className={`px-1.5 py-0.5 rounded text-xs ${
            camera?.camera_type === 'entry' ? 'bg-green-500/20 text-green-400' : 'bg-blue-500/20 text-blue-400'
          }`}>
            {camera?.camera_type === 'entry' ? t('camera.entry', 'ENTRY') : t('camera.exit', 'EXIT')}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <StatusBadge status={camera?.runtime_status || 'disconnected'} />
        </div>
      </div>

      {/* Video Area */}
      <div className="aspect-video bg-slate-900 flex items-center justify-center relative">
        {camera?.runtime_status === 'connected' ? (
          <div className="w-full h-full bg-gradient-to-br from-slate-800 to-slate-900 flex items-center justify-center">
            <div className="text-center">
              <Camera className="w-12 h-12 text-slate-600 mx-auto mb-2" />
              <p className="text-slate-500 text-sm">{t('camera.liveFeed', 'Live Feed Active')}</p>
              <p className="text-slate-600 text-xs mt-1">{t('camera.frame', 'Frame')} #{camera?.frame_count || 0}</p>
            </div>
          </div>
        ) : (
          <div className="text-center">
            <WifiOff className="w-12 h-12 text-slate-600 mx-auto mb-2" />
            <p className="text-slate-500 text-sm">{t('camera.disconnected', 'Camera Disconnected')}</p>
          </div>
        )}

        {/* ROI Overlay */}
        {camera?.roi?.enabled && (
          <div 
            className="roi-overlay"
            style={{
              left: `${(camera.roi.x / 800) * 100}%`,
              top: `${(camera.roi.y / 480) * 100}%`,
              width: `${(camera.roi.width / 800) * 100}%`,
              height: `${(camera.roi.height / 480) * 100}%`,
            }}
          />
        )}
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between p-2 bg-slate-800/80 border-t border-slate-700">
        <span className="text-xs text-slate-500 mono">{camera?.source}</span>
        <div className="flex gap-1">
          <button
            onClick={() => onEdit?.(camera)}
            className="p-1 hover:bg-slate-700 rounded"
            data-testid={`edit-camera-${camera?.id}`}
          >
            <Edit className="w-4 h-4 text-slate-400" />
          </button>
          <button
            onClick={() => onDelete?.(camera?.id)}
            className="p-1 hover:bg-red-500/20 rounded"
            data-testid={`delete-camera-${camera?.id}`}
          >
            <Trash2 className="w-4 h-4 text-red-400" />
          </button>
        </div>
      </div>
    </div>
  );
};

// Log Bar Component
const LogBar = ({ logs, t }) => {
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="log-bar h-32 overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-slate-800">
        <span className="text-xs font-medium text-slate-400">{t('log.systemLogs', 'System Logs')}</span>
        <Activity className="w-3 h-3 text-green-400 animate-pulse" />
      </div>
      <div ref={scrollRef} className="h-[calc(100%-32px)] overflow-y-auto">
        {logs.length === 0 ? (
          <div className="text-center py-4 text-slate-600 text-xs">{t('log.noSystemLogs', 'No logs yet...')}</div>
        ) : (
          logs.map((log, idx) => (
            <div key={idx} className={`log-entry ${log.level}`}>
              <span className="text-slate-500">[{new Date(log.timestamp).toLocaleTimeString()}]</span>
              <span className="ml-2">{log.message}</span>
            </div>
          ))
        )}
      </div>
    </div>
  );
};

// Settings Panel Component
const SettingsPanel = ({ settings, hardware, onUpdateSettings, onClose, t, currentLanguage, availableLanguages, changeLanguage }) => {
  const [localSettings, setLocalSettings] = useState(settings || {});
  const [selectedLang, setSelectedLang] = useState(currentLanguage);

  const performanceModes = [
    { value: 'low_end', label: t('settings.lowEnd', 'Low-End Mode'), desc: t('settings.lowEndDesc', 'Intel i3 / No GPU - Maximum CPU optimization') },
    { value: 'balanced', label: t('settings.balanced', 'Balanced Mode'), desc: t('settings.balancedDesc', 'Moderate performance') },
    { value: 'high', label: t('settings.highPerformance', 'High Performance'), desc: t('settings.highPerformanceDesc', 'GPU Enabled - Maximum speed') },
  ];

  const handleSave = async () => {
    await onUpdateSettings(localSettings);
    if (selectedLang !== currentLanguage) {
      changeLanguage(selectedLang);
    }
    onClose?.();
  };

  return (
    <div className="space-y-6">
      {/* Language Selection */}
      <div className="card">
        <div className="card-header">
          <h3 className="font-semibold flex items-center gap-2">
            <Globe className="w-5 h-5 text-green-400" />
            {t('settings.language', 'Language')}
          </h3>
        </div>
        <div>
          <label className="text-sm text-slate-500">{t('settings.selectLanguage', 'Select Language')}</label>
          <select
            value={selectedLang}
            onChange={(e) => setSelectedLang(e.target.value)}
            className="select w-full mt-1"
            data-testid="language-select"
          >
            {availableLanguages.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.native_name} ({lang.name})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Hardware Info */}
      <div className="card">
        <div className="card-header">
          <h3 className="font-semibold flex items-center gap-2">
            <Cpu className="w-5 h-5 text-blue-400" />
            {t('settings.hardware', 'Hardware Detection')}
          </h3>
        </div>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-slate-500">{t('settings.cpu', 'CPU')}</p>
            <p className="font-medium">{hardware?.cpu?.name || 'Unknown'}</p>
            <p className="text-slate-600 text-xs">{hardware?.cpu?.cores} {t('settings.cores', 'cores')} / {hardware?.cpu?.threads} {t('settings.threads', 'threads')}</p>
          </div>
          <div>
            <p className="text-slate-500">{t('settings.ram', 'RAM')}</p>
            <p className="font-medium">{hardware?.ram_gb || 0} GB</p>
          </div>
          <div>
            <p className="text-slate-500">{t('settings.gpu', 'GPU')}</p>
            <p className="font-medium">{hardware?.gpu?.name || t('settings.notDetected', 'Not detected')}</p>
            {hardware?.gpu?.cuda_available && (
              <p className="text-green-400 text-xs">{t('settings.cudaAvailable', 'CUDA Available')}</p>
            )}
          </div>
          <div>
            <p className="text-slate-500">{t('settings.recommendedMode', 'Recommended Mode')}</p>
            <p className="font-medium capitalize">{hardware?.recommended_mode?.replace('_', ' ')}</p>
          </div>
        </div>
      </div>

      {/* Performance Mode */}
      <div className="card">
        <div className="card-header">
          <h3 className="font-semibold flex items-center gap-2">
            <Gauge className="w-5 h-5 text-yellow-400" />
            {t('settings.performanceMode', 'Performance Mode')}
          </h3>
        </div>
        <div className="space-y-2">
          {performanceModes.map((mode) => (
            <label
              key={mode.value}
              className={`flex items-center p-3 rounded-lg cursor-pointer transition ${
                localSettings.performance_mode === mode.value
                  ? 'bg-blue-500/20 border border-blue-500/50'
                  : 'bg-slate-800 border border-slate-700 hover:border-slate-600'
              } ${mode.value === 'high' && !hardware?.gpu?.cuda_available ? 'opacity-50 cursor-not-allowed' : ''}`}
            >
              <input
                type="radio"
                name="performance_mode"
                value={mode.value}
                checked={localSettings.performance_mode === mode.value}
                onChange={(e) => setLocalSettings({ ...localSettings, performance_mode: e.target.value })}
                disabled={mode.value === 'high' && !hardware?.gpu?.cuda_available}
                className="sr-only"
              />
              <div className="flex-1">
                <p className="font-medium">{mode.label}</p>
                <p className="text-slate-500 text-xs">{mode.desc}</p>
              </div>
              {localSettings.performance_mode === mode.value && (
                <CheckCircle className="w-5 h-5 text-blue-400" />
              )}
            </label>
          ))}
        </div>
      </div>

      {/* Gate Settings */}
      <div className="card">
        <div className="card-header">
          <h3 className="font-semibold flex items-center gap-2">
            <Shield className="w-5 h-5 text-green-400" />
            {t('settings.gateControl', 'Gate Control')}
          </h3>
        </div>
        <div className="space-y-4">
          <label className="flex items-center justify-between">
            <span>{t('settings.autoGateTrigger', 'Auto Gate Trigger')}</span>
            <input
              type="checkbox"
              checked={localSettings.auto_gate_trigger}
              onChange={(e) => setLocalSettings({ ...localSettings, auto_gate_trigger: e.target.checked })}
              className="toggle"
            />
          </label>
          <div>
            <label className="text-sm text-slate-500">{t('settings.gateApiUrl', 'Gate API URL (Optional)')}</label>
            <input
              type="text"
              value={localSettings.gate_api_url || ''}
              onChange={(e) => setLocalSettings({ ...localSettings, gate_api_url: e.target.value })}
              placeholder="http://gate-controller/api/open"
              className="input mt-1"
            />
          </div>
        </div>
      </div>

      {/* Save Button */}
      <div className="flex justify-end gap-3">
        <button onClick={onClose} className="px-4 py-2 bg-slate-700 rounded-lg hover:bg-slate-600">
          {t('button.cancel', 'Cancel')}
        </button>
        <button onClick={handleSave} className="btn-primary" data-testid="save-settings-btn">
          {t('button.save', 'Save')}
        </button>
      </div>
    </div>
  );
};

// Add Camera Modal
const AddCameraModal = ({ onAdd, onClose, t }) => {
  const [form, setForm] = useState({
    name: '',
    source: '',
    camera_type: 'entry',
    priority: 1,
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    onAdd(form);
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Camera className="w-5 h-5 text-blue-400" />
          {t('camera.add', 'Add Camera')}
        </h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-sm text-slate-400">{t('camera.name', 'Camera Name')}</label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder={t('camera.name', 'e.g., Main Entrance')}
              className="input mt-1"
              required
              data-testid="camera-name-input"
            />
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('camera.source', 'Source')}</label>
            <input
              type="text"
              value={form.source}
              onChange={(e) => setForm({ ...form, source: e.target.value })}
              placeholder="0, rtsp://..., or /path/to/video.mp4"
              className="input mt-1"
              required
              data-testid="camera-source-input"
            />
            <p className="text-xs text-slate-600 mt-1">
              {t('camera.sourceHelp', 'Device index (0, 1), RTSP URL, or video file path')}
            </p>
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('camera.type', 'Camera Type')}</label>
            <select
              value={form.camera_type}
              onChange={(e) => setForm({ ...form, camera_type: e.target.value })}
              className="select w-full mt-1"
              data-testid="camera-type-select"
            >
              <option value="entry">{t('camera.entry', 'Entry (Priority)')}</option>
              <option value="exit">{t('camera.exit', 'Exit')}</option>
            </select>
          </div>
          <div className="flex justify-end gap-3 pt-4">
            <button type="button" onClick={onClose} className="px-4 py-2 bg-slate-700 rounded-lg">
              {t('button.cancel', 'Cancel')}
            </button>
            <button type="submit" className="btn-primary" data-testid="add-camera-btn">
              {t('button.add', 'Add')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// Add Apartment Modal
const AddApartmentModal = ({ onAdd, onClose, t }) => {
  const [form, setForm] = useState({
    block: '',
    number: '',
    owner_name: '',
    phone: '',
    vehicle_quota: 2,
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    onAdd(form);
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Building2 className="w-5 h-5 text-purple-400" />
          {t('apartment.add', 'Add Apartment')}
        </h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-sm text-slate-400">{t('apartment.block', 'Block')}</label>
              <input
                type="text"
                value={form.block}
                onChange={(e) => setForm({ ...form, block: e.target.value })}
                placeholder="A"
                className="input mt-1"
                required
                data-testid="apartment-block-input"
              />
            </div>
            <div>
              <label className="text-sm text-slate-400">{t('apartment.number', 'Number')}</label>
              <input
                type="text"
                value={form.number}
                onChange={(e) => setForm({ ...form, number: e.target.value })}
                placeholder="101"
                className="input mt-1"
                required
                data-testid="apartment-number-input"
              />
            </div>
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('apartment.owner', 'Owner Name')}</label>
            <input
              type="text"
              value={form.owner_name}
              onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
              placeholder={t('apartment.owner', 'Full Name')}
              className="input mt-1"
              required
              data-testid="apartment-owner-input"
            />
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('apartment.phone', 'Phone')} ({t('button.cancel', 'Optional')})</label>
            <input
              type="text"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              placeholder="+90 555 123 4567"
              className="input mt-1"
            />
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('apartment.quota', 'Vehicle Quota')}</label>
            <input
              type="number"
              min="1"
              max="10"
              value={form.vehicle_quota}
              onChange={(e) => setForm({ ...form, vehicle_quota: parseInt(e.target.value) })}
              className="input mt-1"
              data-testid="apartment-quota-input"
            />
          </div>
          <div className="flex justify-end gap-3 pt-4">
            <button type="button" onClick={onClose} className="px-4 py-2 bg-slate-700 rounded-lg">
              {t('button.cancel', 'Cancel')}
            </button>
            <button type="submit" className="btn-primary" data-testid="add-apartment-btn">
              {t('button.add', 'Add')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// Add Vehicle Modal
const AddVehicleModal = ({ apartments, onAdd, onClose, t }) => {
  const [form, setForm] = useState({
    plate: '',
    apartment_id: '',
    brand: '',
    model: '',
    color: '',
  });
  const [validationResult, setValidationResult] = useState(null);

  const validatePlate = async (plate) => {
    if (plate.length < 5) {
      setValidationResult(null);
      return;
    }
    try {
      const res = await api.post('/api/vehicles/validate-plate', { plate });
      setValidationResult(res.data);
    } catch (err) {
      setValidationResult({ is_valid: false, error: t('vehicle.invalidFormat', 'Validation failed') });
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (validationResult?.is_valid) {
      onAdd({ ...form, plate: validationResult.normalized });
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Car className="w-5 h-5 text-green-400" />
          {t('vehicle.add', 'Add Vehicle')}
        </h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-sm text-slate-400">{t('vehicle.plate', 'License Plate')}</label>
            <input
              type="text"
              value={form.plate}
              onChange={(e) => {
                setForm({ ...form, plate: e.target.value.toUpperCase() });
                validatePlate(e.target.value);
              }}
              placeholder="34 ABC 1234"
              className="input mt-1 text-center mono text-lg tracking-wider"
              required
              data-testid="vehicle-plate-input"
            />
            {validationResult && (
              <div className={`mt-2 text-sm ${validationResult.is_valid ? 'text-green-400' : 'text-red-400'}`}>
                {validationResult.is_valid ? (
                  <span className="flex items-center gap-1">
                    <CheckCircle className="w-4 h-4" />
                    {t('plate.valid', 'Valid')}: {validationResult.normalized} ({validationResult.city_name})
                  </span>
                ) : (
                  <span className="flex items-center gap-1">
                    <XCircle className="w-4 h-4" />
                    {validationResult.error}
                  </span>
                )}
              </div>
            )}
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('vehicle.apartment', 'Apartment')}</label>
            <select
              value={form.apartment_id}
              onChange={(e) => setForm({ ...form, apartment_id: e.target.value })}
              className="select w-full mt-1"
              required
              data-testid="vehicle-apartment-select"
            >
              <option value="">{t('vehicle.selectApartment', 'Select Apartment')}</option>
              {apartments.map((apt) => (
                <option key={apt.id} value={apt.id}>
                  {apt.block}-{apt.number} ({apt.owner_name})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="text-sm text-slate-400">{t('vehicle.brand', 'Brand')}</label>
              <input
                type="text"
                value={form.brand}
                onChange={(e) => setForm({ ...form, brand: e.target.value })}
                placeholder="Toyota"
                className="input mt-1"
              />
            </div>
            <div>
              <label className="text-sm text-slate-400">{t('vehicle.model', 'Model')}</label>
              <input
                type="text"
                value={form.model}
                onChange={(e) => setForm({ ...form, model: e.target.value })}
                placeholder="Corolla"
                className="input mt-1"
              />
            </div>
            <div>
              <label className="text-sm text-slate-400">{t('vehicle.color', 'Color')}</label>
              <input
                type="text"
                value={form.color}
                onChange={(e) => setForm({ ...form, color: e.target.value })}
                placeholder={t('vehicle.color', 'White')}
                className="input mt-1"
              />
            </div>
          </div>
          <div className="flex justify-end gap-3 pt-4">
            <button type="button" onClick={onClose} className="px-4 py-2 bg-slate-700 rounded-lg">
              {t('button.cancel', 'Cancel')}
            </button>
            <button 
              type="submit" 
              className="btn-primary" 
              disabled={!validationResult?.is_valid}
              data-testid="add-vehicle-btn"
            >
              {t('button.add', 'Add')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// Test Plate Modal
const TestPlateModal = ({ onTest, onClose, t }) => {
  const [plate, setPlate] = useState('');
  const [cameraType, setCameraType] = useState('entry');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleTest = async () => {
    setLoading(true);
    const res = await onTest(plate, cameraType);
    setResult(res);
    setLoading(false);
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Zap className="w-5 h-5 text-yellow-400" />
          {t('test.title', 'Test Plate Recognition')}
        </h2>
        <div className="space-y-4">
          <div>
            <label className="text-sm text-slate-400">{t('test.enterPlate', 'Enter Plate')}</label>
            <input
              type="text"
              value={plate}
              onChange={(e) => setPlate(e.target.value.toUpperCase())}
              placeholder="34 ABC 1234"
              className="input mt-1 text-center mono text-xl tracking-wider"
              data-testid="test-plate-input"
            />
          </div>
          <div>
            <label className="text-sm text-slate-400">{t('test.simulateCamera', 'Simulate Camera Type')}</label>
            <select
              value={cameraType}
              onChange={(e) => setCameraType(e.target.value)}
              className="select w-full mt-1"
            >
              <option value="entry">{t('test.entryCamera', 'Entry Camera')}</option>
              <option value="exit">{t('test.exitCamera', 'Exit Camera')}</option>
            </select>
          </div>
          <button
            onClick={handleTest}
            disabled={loading || !plate}
            className="btn-primary w-full"
            data-testid="simulate-plate-btn"
          >
            {loading ? t('test.testing', 'Testing...') : t('test.simulate', 'Simulate Detection')}
          </button>

          {result && (
            <div className={`p-4 rounded-lg ${result.success ? 'bg-slate-800' : 'bg-red-500/20'}`}>
              {result.success ? (
                <div className="space-y-2">
                  <div className="plate-display mx-auto w-fit">{result.result?.plate}</div>
                  <div className="grid grid-cols-2 gap-2 text-sm mt-4">
                    <div className="flex items-center gap-2">
                      {result.result?.is_authorized ? (
                        <ShieldCheck className="w-5 h-5 text-green-400" />
                      ) : (
                        <ShieldAlert className="w-5 h-5 text-red-400" />
                      )}
                      <span>{result.result?.is_authorized ? t('test.authorized', 'Authorized') : t('test.notAuthorized', 'Not Authorized')}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {result.result?.gate_triggered ? (
                        <CheckCircle className="w-5 h-5 text-green-400" />
                      ) : (
                        <XCircle className="w-5 h-5 text-slate-400" />
                      )}
                      <span>{result.result?.gate_triggered ? t('test.gateOpened', 'Gate Opened') : t('test.gateClosed', 'Gate Closed')}</span>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="text-red-400 flex items-center gap-2">
                  <XCircle className="w-5 h-5" />
                  {result.error || t('vehicle.invalidFormat', 'Invalid plate format')}
                </div>
              )}
            </div>
          )}
        </div>
        <div className="flex justify-end mt-4">
          <button onClick={onClose} className="px-4 py-2 bg-slate-700 rounded-lg">
            {t('test.close', 'Close')}
          </button>
        </div>
      </div>
    </div>
  );
};

// ==================== MAIN APP CONTENT ====================

function AppContent() {
  const { t, currentLanguage, availableLanguages, changeLanguage } = useLanguage();
  
  // State
  const [activeTab, setActiveTab] = useState('dashboard');
  const [dashboard, setDashboard] = useState(null);
  const [cameras, setCameras] = useState([]);
  const [apartments, setApartments] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [settings, setSettings] = useState(null);
  const [hardware, setHardware] = useState(null);
  const [logs, setLogs] = useState([]);
  const [plateLogs, setPlateLogs] = useState([]);
  const [engineRunning, setEngineRunning] = useState(false);
  const [cameraLayout, setCameraLayout] = useState(2);

  // Modals
  const [showSettings, setShowSettings] = useState(false);
  const [showAddCamera, setShowAddCamera] = useState(false);
  const [showAddApartment, setShowAddApartment] = useState(false);
  const [showAddVehicle, setShowAddVehicle] = useState(false);
  const [showTestPlate, setShowTestPlate] = useState(false);

  // WebSocket
  const wsRef = useRef(null);

  // Fetch data
  const fetchDashboard = useCallback(async () => {
    try {
      const res = await api.get('/api/dashboard');
      setDashboard(res.data);
      setEngineRunning(res.data.engine_running);
    } catch (err) {
      console.error('Failed to fetch dashboard', err);
    }
  }, []);

  const fetchCameras = useCallback(async () => {
    try {
      const res = await api.get('/api/cameras');
      setCameras(res.data);
    } catch (err) {
      console.error('Failed to fetch cameras', err);
    }
  }, []);

  const fetchApartments = useCallback(async () => {
    try {
      const res = await api.get('/api/apartments');
      setApartments(res.data);
    } catch (err) {
      console.error('Failed to fetch apartments', err);
    }
  }, []);

  const fetchVehicles = useCallback(async () => {
    try {
      const res = await api.get('/api/vehicles');
      setVehicles(res.data);
    } catch (err) {
      console.error('Failed to fetch vehicles', err);
    }
  }, []);

  const fetchSettings = useCallback(async () => {
    try {
      const [settingsRes, hardwareRes] = await Promise.all([
        api.get('/api/settings'),
        api.get('/api/hardware'),
      ]);
      setSettings(settingsRes.data);
      setHardware(hardwareRes.data);
    } catch (err) {
      console.error('Failed to fetch settings', err);
    }
  }, []);

  const fetchPlateLogs = useCallback(async () => {
    try {
      const res = await api.get('/api/logs/plates?limit=50');
      setPlateLogs(res.data.logs || []);
    } catch (err) {
      console.error('Failed to fetch plate logs', err);
    }
  }, []);

  // Engine control
  const startEngine = async () => {
    try {
      await api.post('/api/engine/start');
      setEngineRunning(true);
      fetchDashboard();
    } catch (err) {
      console.error('Failed to start engine', err);
    }
  };

  const stopEngine = async () => {
    try {
      await api.post('/api/engine/stop');
      setEngineRunning(false);
      fetchDashboard();
    } catch (err) {
      console.error('Failed to stop engine', err);
    }
  };

  // CRUD operations
  const addCamera = async (data) => {
    try {
      await api.post('/api/cameras', data);
      fetchCameras();
      setShowAddCamera(false);
    } catch (err) {
      console.error('Failed to add camera', err);
    }
  };

  const deleteCamera = async (id) => {
    if (!window.confirm(t('msg.confirmDelete', 'Delete this camera?'))) return;
    try {
      await api.delete(`/api/cameras/${id}`);
      fetchCameras();
    } catch (err) {
      console.error('Failed to delete camera', err);
    }
  };

  const addApartment = async (data) => {
    try {
      await api.post('/api/apartments', data);
      fetchApartments();
      setShowAddApartment(false);
    } catch (err) {
      console.error('Failed to add apartment', err);
    }
  };

  const deleteApartment = async (id) => {
    if (!window.confirm(t('apartment.deleteConfirm', 'Delete this apartment and all vehicles?'))) return;
    try {
      await api.delete(`/api/apartments/${id}`);
      fetchApartments();
      fetchVehicles();
    } catch (err) {
      console.error('Failed to delete apartment', err);
    }
  };

  const addVehicle = async (data) => {
    try {
      await api.post('/api/vehicles', data);
      fetchVehicles();
      setShowAddVehicle(false);
    } catch (err) {
      alert(err.response?.data?.detail || t('msg.error', 'Failed to add vehicle'));
    }
  };

  const deleteVehicle = async (id) => {
    if (!window.confirm(t('vehicle.deleteConfirm', 'Delete this vehicle?'))) return;
    try {
      await api.delete(`/api/vehicles/${id}`);
      fetchVehicles();
    } catch (err) {
      console.error('Failed to delete vehicle', err);
    }
  };

  const updateSettings = async (data) => {
    try {
      await api.put('/api/settings', data);
      fetchSettings();
    } catch (err) {
      console.error('Failed to update settings', err);
    }
  };

  const testPlate = async (plate, cameraType) => {
    try {
      const res = await api.post('/api/test/simulate-plate', { plate, camera_type: cameraType });
      fetchPlateLogs();
      return res.data;
    } catch (err) {
      return { success: false, error: err.response?.data?.detail || 'Test failed' };
    }
  };

  // WebSocket connection
  useEffect(() => {
    const wsUrl = API_URL.replace('http', 'ws') + '/api/ws';
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      console.log('WebSocket connected');
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'log') {
        setLogs((prev) => [...prev.slice(-99), data.data]);
      } else if (data.type === 'plate') {
        fetchPlateLogs();
      }
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
    };

    wsRef.current = ws;

    return () => {
      ws.close();
    };
  }, []);

  // Initial data fetch
  useEffect(() => {
    fetchDashboard();
    fetchCameras();
    fetchApartments();
    fetchVehicles();
    fetchSettings();
    fetchPlateLogs();

    const interval = setInterval(() => {
      fetchDashboard();
      fetchCameras();
    }, 5000);

    return () => clearInterval(interval);
  }, [fetchDashboard, fetchCameras, fetchApartments, fetchVehicles, fetchSettings, fetchPlateLogs]);

  // Navigation tabs
  const tabs = [
    { id: 'dashboard', label: t('nav.dashboard', 'Dashboard'), icon: BarChart3 },
    { id: 'cameras', label: t('nav.cameras', 'Cameras'), icon: Camera },
    { id: 'apartments', label: t('nav.apartments', 'Apartments'), icon: Building2 },
    { id: 'vehicles', label: t('nav.vehicles', 'Vehicles'), icon: Car },
    { id: 'logs', label: t('nav.logs', 'Logs'), icon: List },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-lpr-dark">
      {/* Header */}
      <header className="bg-slate-800/80 border-b border-slate-700 px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg flex items-center justify-center">
              <Car className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-lg">{t('app.title', 'Turkish LPR System')}</h1>
              <p className="text-xs text-slate-500">{t('app.subtitle', 'License Plate Recognition')}</p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {/* Engine Control */}
            <div className="flex items-center gap-2">
              <span className={`status-dot ${engineRunning ? 'healthy' : ''}`}></span>
              <span className="text-sm">{engineRunning ? t('status.running', 'Running') : t('status.stopped', 'Stopped')}</span>
              <button
                onClick={engineRunning ? stopEngine : startEngine}
                className={`p-2 rounded-lg ${
                  engineRunning
                    ? 'bg-red-500/20 hover:bg-red-500/30 text-red-400'
                    : 'bg-green-500/20 hover:bg-green-500/30 text-green-400'
                }`}
                data-testid="engine-toggle-btn"
              >
                {engineRunning ? <Square className="w-5 h-5" /> : <Play className="w-5 h-5" />}
              </button>
            </div>

            {/* Test Plate */}
            <button
              onClick={() => setShowTestPlate(true)}
              className="p-2 bg-yellow-500/20 hover:bg-yellow-500/30 text-yellow-400 rounded-lg"
              data-testid="test-plate-btn"
            >
              <Zap className="w-5 h-5" />
            </button>

            {/* Settings */}
            <button
              onClick={() => setShowSettings(true)}
              className="p-2 bg-slate-700 hover:bg-slate-600 rounded-lg"
              data-testid="settings-btn"
            >
              <Settings className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex gap-1 mt-4">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg transition ${
                activeTab === tab.id
                  ? 'bg-blue-500/20 text-blue-400'
                  : 'text-slate-400 hover:bg-slate-700'
              }`}
              data-testid={`tab-${tab.id}`}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-4 overflow-auto">
        {/* Dashboard Tab */}
        {activeTab === 'dashboard' && (
          <div className="space-y-4 animate-slide-up">
            {/* Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <StatCard
                icon={Car}
                label={t('dashboard.platesToday', 'Plates Today')}
                value={dashboard?.total_plates_today || 0}
                color="blue"
              />
              <StatCard
                icon={ShieldCheck}
                label={t('dashboard.authorized', 'Authorized')}
                value={dashboard?.authorized_entries || 0}
                color="green"
              />
              <StatCard
                icon={ShieldAlert}
                label={t('dashboard.unauthorized', 'Unauthorized')}
                value={dashboard?.unauthorized_attempts || 0}
                color="red"
              />
              <StatCard
                icon={Camera}
                label={t('dashboard.activeCameras', 'Active Cameras')}
                value={dashboard?.active_cameras || 0}
                subValue={`${cameras.length} ${t('dashboard.ofConfigured', 'configured')}`}
                color="purple"
              />
            </div>

            {/* Queue Stats */}
            <div className="card">
              <div className="card-header">
                <h3 className="font-semibold flex items-center gap-2">
                  <Server className="w-5 h-5 text-blue-400" />
                  {t('dashboard.queueStatus', 'OCR Queue Status')}
                </h3>
                <StatusBadge status={dashboard?.system_health || 'healthy'} />
              </div>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-center">
                <div>
                  <p className="text-2xl font-bold">{dashboard?.queue_status?.queue_size || 0}</p>
                  <p className="text-xs text-slate-500">{t('dashboard.queueSize', 'Queue Size')}</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">{dashboard?.queue_status?.max_size || 20}</p>
                  <p className="text-xs text-slate-500">{t('dashboard.maxSize', 'Max Size')}</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">{dashboard?.queue_status?.plates_processed || 0}</p>
                  <p className="text-xs text-slate-500">{t('dashboard.processed', 'Processed')}</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">{dashboard?.queue_status?.frames_dropped || 0}</p>
                  <p className="text-xs text-slate-500">{t('dashboard.dropped', 'Dropped')}</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">{dashboard?.queue_status?.avg_processing_time_ms?.toFixed(0) || 0}ms</p>
                  <p className="text-xs text-slate-500">{t('dashboard.avgTime', 'Avg Time')}</p>
                </div>
              </div>
            </div>

            {/* Camera Layout Selector */}
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">{t('dashboard.cameraFeeds', 'Camera Feeds')}</h3>
              <div className="flex gap-1">
                {[1, 2, 4].map((n) => (
                  <button
                    key={n}
                    onClick={() => setCameraLayout(n)}
                    className={`px-3 py-1 rounded ${
                      cameraLayout === n ? 'bg-blue-500 text-white' : 'bg-slate-700 text-slate-300'
                    }`}
                    data-testid={`layout-${n}`}
                  >
                    {n}
                  </button>
                ))}
              </div>
            </div>

            {/* Camera Grid */}
            <div className={`grid gap-4 ${
              cameraLayout === 1 ? 'grid-cols-1' : cameraLayout === 2 ? 'grid-cols-2' : 'grid-cols-2 lg:grid-cols-4'
            }`}>
              {cameras.slice(0, cameraLayout).map((camera) => (
                <CameraFeed
                  key={camera.id}
                  camera={camera}
                  onEdit={() => {}}
                  onDelete={deleteCamera}
                  t={t}
                />
              ))}
              {cameras.length === 0 && (
                <div className="col-span-full text-center py-12 text-slate-500">
                  <Camera className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>{t('dashboard.noCameras', 'No cameras configured')}</p>
                  <button
                    onClick={() => setShowAddCamera(true)}
                    className="btn-primary mt-4"
                  >
                    {t('camera.add', 'Add Camera')}
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Cameras Tab */}
        {activeTab === 'cameras' && (
          <div className="space-y-4 animate-slide-up">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold">{t('camera.title', 'Camera Management')}</h2>
              <button
                onClick={() => setShowAddCamera(true)}
                className="btn-primary flex items-center gap-2"
                data-testid="add-camera-modal-btn"
              >
                <Plus className="w-4 h-4" />
                {t('camera.add', 'Add Camera')}
              </button>
            </div>

            <div className="grid md:grid-cols-2 gap-4">
              {cameras.map((camera) => (
                <CameraFeed
                  key={camera.id}
                  camera={camera}
                  onDelete={deleteCamera}
                  t={t}
                />
              ))}
            </div>
          </div>
        )}

        {/* Apartments Tab */}
        {activeTab === 'apartments' && (
          <div className="space-y-4 animate-slide-up">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold">{t('apartment.title', 'Apartment Management')}</h2>
              <button
                onClick={() => setShowAddApartment(true)}
                className="btn-primary flex items-center gap-2"
                data-testid="add-apartment-modal-btn"
              >
                <Plus className="w-4 h-4" />
                {t('apartment.add', 'Add Apartment')}
              </button>
            </div>

            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {apartments.map((apt) => (
                <div key={apt.id} className="card">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Building2 className="w-5 h-5 text-purple-400" />
                      <span className="font-bold text-lg">{apt.block}-{apt.number}</span>
                    </div>
                    <button
                      onClick={() => deleteApartment(apt.id)}
                      className="p-1 hover:bg-red-500/20 rounded"
                      data-testid={`delete-apartment-${apt.id}`}
                    >
                      <Trash2 className="w-4 h-4 text-red-400" />
                    </button>
                  </div>
                  <div className="text-sm space-y-1">
                    <p><span className="text-slate-500">{t('apartment.owner', 'Owner')}:</span> {apt.owner_name}</p>
                    <p><span className="text-slate-500">{t('apartment.phone', 'Phone')}:</span> {apt.phone || '-'}</p>
                    <p>
                      <span className="text-slate-500">{t('apartment.vehicles', 'Vehicles')}:</span>{' '}
                      <span className={apt.vehicle_count >= apt.vehicle_quota ? 'text-red-400' : 'text-green-400'}>
                        {apt.vehicle_count || 0}/{apt.vehicle_quota}
                      </span>
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Vehicles Tab */}
        {activeTab === 'vehicles' && (
          <div className="space-y-4 animate-slide-up">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold">{t('vehicle.title', 'Vehicle Management')}</h2>
              <button
                onClick={() => setShowAddVehicle(true)}
                className="btn-primary flex items-center gap-2"
                data-testid="add-vehicle-modal-btn"
              >
                <Plus className="w-4 h-4" />
                {t('vehicle.add', 'Add Vehicle')}
              </button>
            </div>

            <div className="card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-800">
                  <tr>
                    <th className="text-left p-3">{t('vehicle.plate', 'Plate')}</th>
                    <th className="text-left p-3">{t('vehicle.apartment', 'Apartment')}</th>
                    <th className="text-left p-3">{t('vehicle.model', 'Vehicle')}</th>
                    <th className="text-left p-3">{t('vehicle.status', 'Status')}</th>
                    <th className="text-right p-3">{t('vehicle.actions', 'Actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {vehicles.map((v) => (
                    <tr key={v.id} className="border-t border-slate-700">
                      <td className="p-3">
                        <span className="plate-display text-sm py-1 px-2">{v.plate}</span>
                      </td>
                      <td className="p-3">{v.apartment_name || '-'}</td>
                      <td className="p-3">{[v.brand, v.model, v.color].filter(Boolean).join(' ') || '-'}</td>
                      <td className="p-3">
                        <StatusBadge status={v.is_active ? 'connected' : 'disconnected'} />
                      </td>
                      <td className="p-3 text-right">
                        <button
                          onClick={() => deleteVehicle(v.id)}
                          className="p-1 hover:bg-red-500/20 rounded"
                          data-testid={`delete-vehicle-${v.id}`}
                        >
                          <Trash2 className="w-4 h-4 text-red-400" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {vehicles.length === 0 && (
                <div className="text-center py-8 text-slate-500">
                  <Car className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>{t('vehicle.noVehicles', 'No vehicles registered')}</p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Logs Tab */}
        {activeTab === 'logs' && (
          <div className="space-y-4 animate-slide-up">
            <h2 className="text-xl font-bold">{t('log.title', 'Plate Detection Logs')}</h2>

            <div className="card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-800">
                  <tr>
                    <th className="text-left p-3">{t('log.time', 'Time')}</th>
                    <th className="text-left p-3">{t('log.plate', 'Plate')}</th>
                    <th className="text-left p-3">{t('log.camera', 'Camera')}</th>
                    <th className="text-left p-3">{t('log.type', 'Type')}</th>
                    <th className="text-left p-3">{t('log.auth', 'Auth')}</th>
                    <th className="text-left p-3">{t('log.gate', 'Gate')}</th>
                  </tr>
                </thead>
                <tbody>
                  {plateLogs.map((log) => (
                    <tr key={log.id} className="border-t border-slate-700">
                      <td className="p-3 mono text-xs">
                        {new Date(log.timestamp).toLocaleString()}
                      </td>
                      <td className="p-3">
                        <span className="plate-display text-xs py-0.5 px-1.5">{log.plate}</span>
                      </td>
                      <td className="p-3">{log.camera_name}</td>
                      <td className="p-3">
                        <span className={`px-2 py-0.5 rounded text-xs ${
                          log.camera_type === 'entry' ? 'bg-green-500/20 text-green-400' : 'bg-blue-500/20 text-blue-400'
                        }`}>
                          {log.camera_type === 'entry' ? t('camera.entry', 'entry') : t('camera.exit', 'exit')}
                        </span>
                      </td>
                      <td className="p-3">
                        {log.is_authorized ? (
                          <ShieldCheck className="w-5 h-5 text-green-400" />
                        ) : (
                          <ShieldAlert className="w-5 h-5 text-red-400" />
                        )}
                      </td>
                      <td className="p-3">
                        {log.gate_triggered ? (
                          <CheckCircle className="w-5 h-5 text-green-400" />
                        ) : (
                          <XCircle className="w-5 h-5 text-slate-600" />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {plateLogs.length === 0 && (
                <div className="text-center py-8 text-slate-500">
                  <List className="w-12 h-12 mx-auto mb-3 opacity-50" />
                  <p>{t('log.noLogs', 'No plate detections yet')}</p>
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Log Bar */}
      <LogBar logs={logs} t={t} />

      {/* Modals */}
      {showSettings && (
        <div className="modal-backdrop" onClick={() => setShowSettings(false)}>
          <div className="modal-content w-full max-w-2xl" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
              <Settings className="w-5 h-5 text-slate-400" />
              {t('settings.title', 'System Settings')}
            </h2>
            <SettingsPanel
              settings={settings}
              hardware={hardware}
              onUpdateSettings={updateSettings}
              onClose={() => setShowSettings(false)}
              t={t}
              currentLanguage={currentLanguage}
              availableLanguages={availableLanguages}
              changeLanguage={changeLanguage}
            />
          </div>
        </div>
      )}

      {showAddCamera && <AddCameraModal onAdd={addCamera} onClose={() => setShowAddCamera(false)} t={t} />}
      {showAddApartment && <AddApartmentModal onAdd={addApartment} onClose={() => setShowAddApartment(false)} t={t} />}
      {showAddVehicle && <AddVehicleModal apartments={apartments} onAdd={addVehicle} onClose={() => setShowAddVehicle(false)} t={t} />}
      {showTestPlate && <TestPlateModal onTest={testPlate} onClose={() => setShowTestPlate(false)} t={t} />}
    </div>
  );
}

// ==================== MAIN APP ====================

function App() {
  return (
    <LanguageProvider>
      <AppContent />
    </LanguageProvider>
  );
}

export default App;
