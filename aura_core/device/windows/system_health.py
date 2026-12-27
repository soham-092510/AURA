"""Read-only Windows system, performance, GPU thermal, energy/carbon, battery, and storage collector."""

from __future__ import annotations

import platform
import shutil
import subprocess
from typing import Any

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json


def _collect_nvidia_smi() -> dict[str, Any] | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [
                exe,
                "--query-gpu=name,temperature.gpu,utilization.gpu,memory.total,memory.used,memory.free,power.draw,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    parts = [p.strip() for p in proc.stdout.strip().splitlines()[0].split(",")]
    if len(parts) < 8:
        return None

    def _f(v: str) -> float | None:
        try:
            return float(v)
        except ValueError:
            return None

    return {
        "name": parts[0],
        "temperature_c": _f(parts[1]),
        "utilization_pct": _f(parts[2]),
        "vram_total_mib": _f(parts[3]),
        "vram_used_mib": _f(parts[4]),
        "vram_free_mib": _f(parts[5]),
        "power_draw_w": _f(parts[6]),
        "driver_version": parts[7],
    }


def collect_system_health(*, grid_carbon_intensity_kg_per_kwh: float = 0.475) -> dict[str, Any]:
    if not is_windows():
        return {
            "platform_supported": False,
            "os": platform.platform(),
            "gpu_nvidia": _collect_nvidia_smi(),
            "error": "Full Windows WMI/CIM collection requires Windows.",
        }

    ok_os, os_data, os_err = run_readonly_powershell_json(
        "$os = Get-CimInstance Win32_OperatingSystem; "
        "$cs = Get-CimInstance Win32_ComputerSystem; "
        "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1; "
        "$bios = Get-CimInstance Win32_BIOS; "
        "@{caption=$os.Caption; version=$os.Version; build=$os.BuildNumber; "
        "uptime_hours=[math]::Round(((Get-Date)-$os.LastBootUpTime).TotalHours,2); "
        "ram_total_gb=[math]::Round($os.TotalVisibleMemorySize/1MB,2); "
        "ram_free_gb=[math]::Round($os.FreePhysicalMemory/1MB,2); "
        "ram_used_pct=[math]::Round((($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)/$os.TotalVisibleMemorySize)*100,1); "
        "manufacturer=$cs.Manufacturer; model=$cs.Model; "
        "cpu_name=$cpu.Name; cpu_cores=$cpu.NumberOfCores; cpu_threads=$cpu.NumberOfLogicalProcessors; "
        "cpu_load_pct=$cpu.LoadPercentage; cpu_clock_mhz=$cpu.CurrentClockSpeed; "
        "bios_version=$bios.SMBIOSBIOSVersion} | ConvertTo-Json -Compress"
    )
    ok_proc, proc_data, _ = run_readonly_powershell_json(
        "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 10 "
        "Name,Id,@{N='MemoryMB';E={[math]::Round($_.WorkingSet64/1MB,1)}},@{N='CPUSec';E={[math]::Round($_.CPU,1)}} | "
        "ConvertTo-Json -Compress"
    )
    ok_disk, disk_data, _ = run_readonly_powershell_json(
        "Get-PSDrive -PSProvider FileSystem | Select-Object Name,"
        "@{N='UsedGB';E={[math]::Round($_.Used/1GB,2)}},"
        "@{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}} | ConvertTo-Json -Compress"
    )
    ok_phys, phys_data, _ = run_readonly_powershell_json(
        "Get-PhysicalDisk | Select-Object FriendlyName,MediaType,HealthStatus,OperationalStatus,"
        "@{N='SizeGB';E={[math]::Round($_.Size/1GB,1)}} | ConvertTo-Json -Compress"
    )
    ok_smart, smart_data, _ = run_readonly_powershell_json(
        "Get-PhysicalDisk | ForEach-Object { "
        "$r = $_ | Get-StorageReliabilityCounter; "
        "@{FriendlyName=$_.FriendlyName; Temperature=$r.Temperature; Wear=$r.Wear; "
        "ReadErrorsTotal=$r.ReadErrorsTotal; WriteErrorsTotal=$r.WriteErrorsTotal; PowerOnHours=$r.PowerOnHours} "
        "} | ConvertTo-Json -Compress"
    )
    ok_bat, bat_data, _ = run_readonly_powershell_json(
        "Get-CimInstance Win32_Battery | Select-Object Name,EstimatedChargeRemaining,BatteryStatus,DesignCapacity,FullChargeCapacity | ConvertTo-Json -Compress"
    )
    ok_bat_cap, bat_cap_data, _ = run_readonly_powershell_json(
        "$s = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData | Select-Object -First 1; "
        "$f = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity | Select-Object -First 1; "
        "if ($s -or $f) { @{designed_mwh=$s.DesignedCapacity; full_charge_mwh=$f.FullChargedCapacity; "
        "health_pct=$(if ($s.DesignedCapacity -gt 0 -and $f.FullChargedCapacity -gt 0) { [math]::Round(($f.FullChargedCapacity/$s.DesignedCapacity)*100,1) } else { $null })} | ConvertTo-Json -Compress }"
    )

    gpu = _collect_nvidia_smi()
    # Energy & Carbon calculation (strictly disclosed as ESTIMATE when using GPU power draw)
    energy_estimate: dict[str, Any] = {
        "measurement_type": "ESTIMATE",
        "grid_carbon_intensity_kg_per_kwh": grid_carbon_intensity_kg_per_kwh,
        "formula_energy": "Energy (kWh) = Power (kW) * Time (h)",
        "formula_carbon": "Estimated CO2 (kg) = Energy (kWh) * Grid Carbon Intensity (kg CO2/kWh)",
        "note": (
            "Measured GPU power draw only (does not include CPU/display/motherboard total wall power). "
            "Carbon intensity uses configurable global-average factor unless customized for your grid."
        ),
    }
    if gpu and gpu.get("power_draw_w") is not None:
        p_kw = float(gpu["power_draw_w"]) / 1000.0
        kwh_per_hour = round(p_kw * 1.0, 5)
        co2_g_per_hour = round(kwh_per_hour * grid_carbon_intensity_kg_per_kwh * 1000.0, 2)
        energy_estimate.update(
            {
                "gpu_power_w_measured": gpu["power_draw_w"],
                "gpu_estimated_kwh_per_hour": kwh_per_hour,
                "gpu_estimated_co2_grams_per_hour": co2_g_per_hour,
            }
        )

    return {
        "platform_supported": True,
        "system": os_data if (ok_os and isinstance(os_data, dict)) else {},
        "system_error": os_err,
        "gpu_nvidia": gpu,
        "top_processes_by_ram": as_list(proc_data) if ok_proc else [],
        "logical_disks": as_list(disk_data) if ok_disk else [],
        "physical_disks": as_list(phys_data) if ok_phys else [],
        "disk_smart_counters": as_list(smart_data) if ok_smart else [],
        "battery": as_list(bat_data) if ok_bat else [],
        "battery_health": bat_cap_data if (ok_bat_cap and isinstance(bat_cap_data, dict)) else None,
        "energy_and_carbon_estimate": energy_estimate,
    }
