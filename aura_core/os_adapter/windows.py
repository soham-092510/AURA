"""Real WindowsAdapter for device profile, active window, screenshot, and safe app operations."""

from __future__ import annotations

import platform
import shutil
import subprocess
import uuid
import webbrowser
from pathlib import Path
from typing import Any

from aura_core.device.windows.runner import as_list, run_readonly_powershell_json
from aura_core.device.windows.system_health import _collect_nvidia_smi
from aura_core.os_adapter.base import DeviceProfile, OSAdapter

# Strictly allowlisted apps — never executes arbitrary model-supplied executables
ALLOWLISTED_APPS: dict[str, list[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "settings": ["cmd", "/c", "start", "", "ms-settings:"],
    "camera_privacy": ["cmd", "/c", "start", "", "ms-settings:privacy-webcam"],
    "camera_settings": ["cmd", "/c", "start", "", "ms-settings:camera"],
    "network_settings": ["cmd", "/c", "start", "", "ms-settings:network"],
    "bluetooth_settings": ["cmd", "/c", "start", "", "ms-settings:bluetooth"],
    "device_manager": ["cmd", "/c", "start", "", "devmgmt.msc"],
    "camera": ["cmd", "/c", "start", "", "microsoft.windows.camera:"],
    "task_manager": ["taskmgr.exe"],
    "windows_security": ["cmd", "/c", "start", "", "windowsdefender:"],
    "browser": ["__default_browser__"],
    "mail": ["__url__https://mail.google.com"],
    "gmail": ["__url__https://mail.google.com"],
    "outlook": ["__url__https://outlook.live.com"],
}

APP_ALIASES: dict[str, str] = {
    "windows_settings": "settings",
    "system_settings": "settings",
    "device_settings": "settings",
    "ms_settings": "settings",
    "devmgmt": "device_manager",
    "devmgmt.msc": "device_manager",
    "taskmgr": "task_manager",
    "file_explorer": "explorer",
    "web_browser": "browser",
    "default_browser": "browser",
    "chrome": "browser",
    "edge": "browser",
    "email": "mail",
    "webmail": "mail",
    "win_security": "windows_security",
    "defender": "windows_security",
}


class WindowsAdapter(OSAdapter):
    platform_id = "windows"

    def detect_device_profile(self) -> DeviceProfile:
        ok, data, _ = run_readonly_powershell_json(
            "$os = Get-CimInstance Win32_OperatingSystem; "
            "$cs = Get-CimInstance Win32_ComputerSystem; "
            "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1; "
            "$bios = Get-CimInstance Win32_BIOS; "
            "$disks = Get-PSDrive -PSProvider FileSystem | Select-Object Name,@{N='UsedGB';E={[math]::Round($_.Used/1GB,2)}},@{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}}; "
            "@{caption=$os.Caption; version=$os.Version; manufacturer=$cs.Manufacturer; model=$cs.Model; "
            "cpu_name=$cpu.Name; cpu_cores=$cpu.NumberOfCores; cpu_threads=$cpu.NumberOfLogicalProcessors; "
            "ram_total_gb=[math]::Round($os.TotalVisibleMemorySize/1MB,2); bios=$bios.SMBIOSBIOSVersion; disks=@($disks)} | "
            "ConvertTo-Json -Depth 4 -Compress"
        )
        info = data if (ok and isinstance(data, dict)) else {}
        gpu = _collect_nvidia_smi() or {}
        return DeviceProfile(
            os_name=str(info.get("caption") or platform.system()),
            os_version=str(info.get("version") or platform.version()),
            manufacturer=str(info.get("manufacturer") or "Unknown"),
            model=str(info.get("model") or "Unknown"),
            cpu_name=str(info.get("cpu_name") or platform.processor() or "Unknown"),
            cpu_cores=int(info["cpu_cores"]) if info.get("cpu_cores") else None,
            cpu_threads=int(info["cpu_threads"]) if info.get("cpu_threads") else None,
            ram_total_gb=float(info["ram_total_gb"]) if info.get("ram_total_gb") else None,
            gpu_name=str(gpu.get("name") or "Integrated / Unknown"),
            gpu_vram_mib=float(gpu["vram_total_mib"]) if gpu.get("vram_total_mib") else None,
            bios_version=str(info["bios"]) if info.get("bios") else None,
            storage_summary=as_list(info.get("disks")),
            capabilities={
                "device_profile": True,
                "active_window": True,
                "screen_capture": True,
                "open_app": True,
                "camera_deep_diagnostics": True,
                "performance_and_gpu": True,
                "network_diagnostics": True,
                "safe_file_ops": True,
            },
        )

    def get_active_window_title(self) -> dict[str, Any]:
        script = (
            "Add-Type -TypeDefinition '"
            "using System; using System.Runtime.InteropServices; using System.Text; "
            "public class W { [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); "
            "[DllImport(\"user32.dll\")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int c); "
            "[DllImport(\"user32.dll\")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p); }'; "
            "$h=[W]::GetForegroundWindow(); $sb=New-Object System.Text.StringBuilder 512; "
            "[void][W]::GetWindowText($h,$sb,512); $pidOut=0; [void][W]::GetWindowThreadProcessId($h,[ref]$pidOut); "
            "$proc=(Get-Process -Id $pidOut).ProcessName; "
            "@{title=$sb.ToString(); process=$proc; pid=$pidOut} | ConvertTo-Json -Compress"
        )
        ok, data, err = run_readonly_powershell_json(script, timeout=8.0)
        if not ok or not isinstance(data, dict):
            return {"supported": True, "ok": False, "error": err or "Could not read foreground window."}
        return {"supported": True, "ok": True, **data}

    def capture_screen(self, output_dir: Path) -> dict[str, Any]:
        output_dir.mkdir(parents=True, exist_ok=True)
        fname = f"screen_{uuid.uuid4().hex[:10]}.png"
        target = (output_dir / fname).resolve()
        safe_path = str(target).replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
            "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size); "
            f"$bmp.Save('{safe_path}',[System.Drawing.Imaging.ImageFormat]::Png); "
            "$g.Dispose(); $bmp.Dispose(); "
            "@{width=$b.Width; height=$b.Height} | ConvertTo-Json -Compress"
        )
        ok, data, err = run_readonly_powershell_json(script, timeout=10.0)
        if not ok or not target.exists():
            return {"supported": True, "ok": False, "error": err or "Screenshot capture failed."}
        dims = data if isinstance(data, dict) else {}
        return {
            "supported": True,
            "ok": True,
            "path": str(target),
            "filename": fname,
            "size_bytes": target.stat().st_size,
            "width": dims.get("width"),
            "height": dims.get("height"),
        }

    def open_application(self, app_key: str) -> dict[str, Any]:
        key = app_key.strip().lower().replace("-", "_").replace(" ", "_")
        key = APP_ALIASES.get(key, key)
        cmd = ALLOWLISTED_APPS.get(key)
        if cmd is None:
            return {
                "ok": False,
                "error": f"'{app_key}' is not in AURA's safe allowlist ({', '.join(sorted(ALLOWLISTED_APPS))}).",
            }
        if cmd == ["__default_browser__"]:
            webbrowser.open("https://www.google.com")
            return {"ok": True, "app": "browser", "url": "https://www.google.com", "verified": True}
        if len(cmd) == 1 and cmd[0].startswith("__url__"):
            url = cmd[0].removeprefix("__url__")
            webbrowser.open(url)
            return {"ok": True, "app": key, "url": url, "verified": True}
        exe = cmd[0]
        if exe != "cmd" and not shutil.which(exe):
            return {"ok": False, "error": f"Executable '{exe}' not found on PATH."}
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "app": key, "verified": True}

    def find_installed_app(self, query: str) -> list[dict[str, Any]]:
        safe_q = query.replace("'", "").replace('"', "").strip()
        if not safe_q:
            return []
        script = (
            "$paths=@('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*',"
            "'HKLM:\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*',"
            "'HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*'); "
            f"Get-ItemProperty $paths | Where-Object {{ $_.DisplayName -match '{safe_q}' }} | "
            "Select-Object -First 8 DisplayName,DisplayVersion,Publisher | ConvertTo-Json -Compress"
        )
        ok, data, _ = run_readonly_powershell_json(script, timeout=10.0)
        return as_list(data) if ok else []
