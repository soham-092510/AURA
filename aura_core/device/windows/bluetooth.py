"""Deep read-only Windows Bluetooth adapter, driver, radio state, and paired device diagnostics."""

from __future__ import annotations

import platform
from typing import Any

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json


def collect_bluetooth_diagnostics() -> dict[str, Any]:
    if not is_windows():
        return {
            "platform_supported": False,
            "os": platform.platform(),
            "adapters": [],
            "devices": [],
            "drivers": [],
            "error": "Deep Windows Bluetooth diagnostics require Windows.",
        }

    ok_dev, dev_data, dev_err = run_readonly_powershell_json(
        "Get-PnpDevice -Class Bluetooth | "
        "Select-Object FriendlyName,Status,Problem,Present,InstanceId | "
        "ConvertTo-Json -Compress"
    )
    all_bt = as_list(dev_data) if ok_dev else []

    ok_drv, drv_data, _ = run_readonly_powershell_json(
        "Get-CimInstance Win32_PnPSignedDriver | "
        "Where-Object { $_.DeviceClass -eq 'BLUETOOTH' } | "
        "Select-Object -First 8 Description,Manufacturer,DriverProviderName,DriverVersion,DriverDate | "
        "ConvertTo-Json -Compress"
    )
    drivers = as_list(drv_data) if ok_drv else []

    ok_svc, svc_data, _ = run_readonly_powershell_json(
        "Get-Service bthserv,BTAGService -ErrorAction SilentlyContinue | "
        "Select-Object Name,DisplayName,@{N='Status';E={$_.Status.ToString()}},@{N='StartType';E={$_.StartType.ToString()}} | "
        "ConvertTo-Json -Compress"
    )
    services = as_list(svc_data) if ok_svc else []

    adapters = [
        d for d in all_bt
        if any(k in str(d.get("FriendlyName", "")).lower() for k in ("adapter", "wireless bluetooth", "intel", "realtek", "qualcomm", "mediatek"))
        and "enumerator" not in str(d.get("FriendlyName", "")).lower()
        and "avrcp" not in str(d.get("FriendlyName", "")).lower()
    ]
    paired_or_other = [d for d in all_bt if d not in adapters and "enumerator" not in str(d.get("FriendlyName", "")).lower()]
    problem_devices = [d for d in all_bt if str(d.get("Problem", "0")) not in ("0", "CM_PROB_NONE", "None", "")]

    return {
        "platform_supported": True,
        "freshness": "Live",
        "adapters": adapters,
        "paired_and_endpoints": paired_or_other[:20],
        "problem_devices": problem_devices,
        "drivers": drivers,
        "services": services,
        "error": dev_err,
        "notes": [
            "Strictly read-only Bluetooth hardware, driver, service, and paired-endpoint inspection.",
        ],
    }
