"""GPU Detection and Hardware Capability Module

Automatically detects available hardware and recommends optimal settings.
"""
import os
import platform
import subprocess
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

class GPUType(str, Enum):
    NONE = "none"
    NVIDIA = "nvidia"
    AMD = "amd"
    INTEL = "intel"

@dataclass
class HardwareInfo:
    cpu_name: str
    cpu_cores: int
    cpu_threads: int
    ram_gb: float
    gpu_type: GPUType
    gpu_name: Optional[str]
    gpu_memory_gb: Optional[float]
    cuda_available: bool
    recommended_mode: str

class HardwareDetector:
    """Detects system hardware capabilities"""
    
    @staticmethod
    def get_cpu_info() -> Dict[str, Any]:
        """Get CPU information"""
        info = {
            "name": "Unknown CPU",
            "cores": os.cpu_count() or 1,
            "threads": os.cpu_count() or 1
        }
        
        try:
            if platform.system() == "Linux":
                with open("/proc/cpuinfo", "r") as f:
                    for line in f:
                        if "model name" in line:
                            info["name"] = line.split(":")[1].strip()
                            break
            elif platform.system() == "Windows":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, 
                                     r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                info["name"] = winreg.QueryValueEx(key, "ProcessorNameString")[0]
                winreg.CloseKey(key)
        except:
            pass
        
        return info
    
    @staticmethod
    def get_ram_gb() -> float:
        """Get total RAM in GB"""
        try:
            if platform.system() == "Linux":
                with open("/proc/meminfo", "r") as f:
                    for line in f:
                        if "MemTotal" in line:
                            kb = int(line.split()[1])
                            return round(kb / 1024 / 1024, 2)
            elif platform.system() == "Windows":
                import ctypes
                kernel32 = ctypes.windll.kernel32
                c_ulong = ctypes.c_ulong
                class MEMORYSTATUS(ctypes.Structure):
                    _fields_ = [
                        ('dwLength', c_ulong),
                        ('dwMemoryLoad', c_ulong),
                        ('dwTotalPhys', c_ulong),
                        ('dwAvailPhys', c_ulong),
                        ('dwTotalPageFile', c_ulong),
                        ('dwAvailPageFile', c_ulong),
                        ('dwTotalVirtual', c_ulong),
                        ('dwAvailVirtual', c_ulong)
                    ]
                memoryStatus = MEMORYSTATUS()
                memoryStatus.dwLength = ctypes.sizeof(MEMORYSTATUS)
                kernel32.GlobalMemoryStatus(ctypes.byref(memoryStatus))
                return round(memoryStatus.dwTotalPhys / 1024 / 1024 / 1024, 2)
        except:
            pass
        return 8.0  # Default assumption
    
    @staticmethod
    def detect_nvidia_gpu() -> Dict[str, Any]:
        """Detect NVIDIA GPU using nvidia-smi"""
        result = {"available": False, "name": None, "memory_gb": None}
        
        try:
            output = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL
            ).decode("utf-8").strip()
            
            if output:
                parts = output.split(",")
                result["available"] = True
                result["name"] = parts[0].strip()
                result["memory_gb"] = round(float(parts[1].strip()) / 1024, 2)
        except:
            pass
        
        return result
    
    @staticmethod
    def check_cuda_available() -> bool:
        """Check if CUDA is available via PyTorch"""
        try:
            import torch
            return torch.cuda.is_available()
        except:
            return False
    
    @staticmethod
    def check_paddle_gpu() -> bool:
        """Check if PaddlePaddle GPU is available"""
        try:
            import paddle
            return paddle.device.is_compiled_with_cuda()
        except:
            return False
    
    @classmethod
    def detect_all(cls) -> HardwareInfo:
        """Detect all hardware capabilities"""
        cpu_info = cls.get_cpu_info()
        ram_gb = cls.get_ram_gb()
        nvidia_gpu = cls.detect_nvidia_gpu()
        cuda_available = cls.check_cuda_available()
        
        # Determine GPU type
        gpu_type = GPUType.NONE
        gpu_name = None
        gpu_memory = None
        
        if nvidia_gpu["available"]:
            gpu_type = GPUType.NVIDIA
            gpu_name = nvidia_gpu["name"]
            gpu_memory = nvidia_gpu["memory_gb"]
        
        # Determine recommended mode
        recommended_mode = cls._determine_recommended_mode(
            cpu_info, ram_gb, gpu_type, cuda_available
        )
        
        return HardwareInfo(
            cpu_name=cpu_info["name"],
            cpu_cores=cpu_info["cores"],
            cpu_threads=cpu_info["threads"],
            ram_gb=ram_gb,
            gpu_type=gpu_type,
            gpu_name=gpu_name,
            gpu_memory_gb=gpu_memory,
            cuda_available=cuda_available,
            recommended_mode=recommended_mode
        )
    
    @staticmethod
    def _determine_recommended_mode(
        cpu_info: Dict[str, Any],
        ram_gb: float,
        gpu_type: GPUType,
        cuda_available: bool
    ) -> str:
        """Determine recommended performance mode based on hardware"""
        
        # If GPU with CUDA is available, recommend HIGH mode
        if gpu_type == GPUType.NVIDIA and cuda_available:
            return "high"
        
        # Check CPU tier
        cpu_name = cpu_info["name"].lower()
        cores = cpu_info["cores"]
        
        # Low-end CPUs (i3, Celeron, Pentium, etc.)
        low_end_indicators = ["i3", "celeron", "pentium", "atom", "n4", "n5", "j4", "j5"]
        is_low_end = any(ind in cpu_name for ind in low_end_indicators) or cores <= 4
        
        # High-end CPUs
        high_end_indicators = ["i7", "i9", "ryzen 7", "ryzen 9", "xeon", "threadripper"]
        is_high_end = any(ind in cpu_name for ind in high_end_indicators) and cores >= 8
        
        # RAM consideration
        low_ram = ram_gb < 8
        
        if is_low_end or low_ram:
            return "low_end"
        elif is_high_end:
            return "balanced"  # Balanced without GPU
        else:
            return "balanced"
    
    @classmethod
    def get_hardware_summary(cls) -> Dict[str, Any]:
        """Get a summary of hardware capabilities for API response"""
        info = cls.detect_all()
        
        return {
            "cpu": {
                "name": info.cpu_name,
                "cores": info.cpu_cores,
                "threads": info.cpu_threads
            },
            "ram_gb": info.ram_gb,
            "gpu": {
                "type": info.gpu_type.value,
                "name": info.gpu_name,
                "memory_gb": info.gpu_memory_gb,
                "cuda_available": info.cuda_available
            },
            "recommended_mode": info.recommended_mode,
            "capabilities": {
                "can_use_gpu_detection": info.cuda_available,
                "can_use_gpu_ocr": info.cuda_available,
                "max_recommended_cameras": cls._get_max_cameras(info)
            }
        }
    
    @staticmethod
    def _get_max_cameras(info: HardwareInfo) -> int:
        """Determine maximum recommended cameras based on hardware"""
        if info.cuda_available:
            return 4
        elif info.cpu_cores >= 8:
            return 4
        elif info.cpu_cores >= 4:
            return 2
        else:
            return 1


if __name__ == "__main__":
    print("Hardware Detection Results:")
    print("=" * 50)
    summary = HardwareDetector.get_hardware_summary()
    import json
    print(json.dumps(summary, indent=2))
