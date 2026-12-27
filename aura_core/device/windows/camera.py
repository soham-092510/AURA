"""Read-only Windows Kernel-to-Application Camera Diagnostic Collector.

Covers Benchmark 001 (HP Victus camera issue) without modifying drivers, registry, or services:
1. System / BIOS / Model identification (checks HP Victus / laptop model)
2. PnP Camera & Image device enumeration and ProblemCode
3. Signed camera driver metadata (provider, version, date, INF)
4. Windows camera services (FrameServer, camsvc)
5. Camera privacy consent store (HKLM + HKCU read-only)
6. Recent Event Log errors (SystemSettings / WindowsCamera / FrameServer / USB video)
"""

from __future__ import annotations

from typing import Any

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json


def collect_camera_diagnostics() -> dict[str, Any]:
    if not is_windows():
        return {
            "platform_supported": False,
            "error": "Windows camera diagnostics require a Windows host.",
            "layers": {},
        }

    # Layer 1 & 2: System/BIOS model + Camera PnP devices
    ok_sys, sys_data, sys_err = run_readonly_powershell_json(
        "Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model,SystemType | ConvertTo-Json -Compress"
    )
    ok_pnp, pnp_data, pnp_err = run_readonly_powershell_json(
        "Get-PnpDevice -Class Camera,Image | Select-Object FriendlyName,InstanceId,Status,Problem,Present,Class | ConvertTo-Json -Compress"
    )
    # Layer 3: Signed driver details
    ok_drv, drv_data, drv_err = run_readonly_powershell_json(
        "Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceClass -in @('CAMERA','IMAGE') } | "
        "Select-Object DeviceName,DriverProviderName,DriverVersion,DriverDate,InfName,Signer,IsSigned,Status | ConvertTo-Json -Compress"
    )
    # Layer 4: Windows camera services (cast enum to string so JSON is readable)
    ok_svc, svc_data, svc_err = run_readonly_powershell_json(
        "Get-Service FrameServer,camsvc,FrameServerMonitor | Select-Object Name,DisplayName,@{N='Status';E={$_.Status.ToString()}},@{N='StartType';E={$_.StartType.ToString()}} | ConvertTo-Json -Compress"
    )
    # Layer 5: Camera privacy consent (read-only registry)
    ok_priv, priv_data, priv_err = run_readonly_powershell_json(
        "$hklm = (Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam').Value; "
        "$hkcu = (Get-ItemProperty 'HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam').Value; "
        "$desk = (Get-ItemProperty 'HKCU:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam\\NonPackaged').Value; "
        "@{hklm_consent=$hklm; hkcu_consent=$hkcu; desktop_apps_consent=$desk} | ConvertTo-Json -Compress"
    )
    # Layer 6: Recent Application & System event logs mentioning camera/settings/frameserver
    ok_evt, evt_data, evt_err = run_readonly_powershell_json(
        "$app = Get-WinEvent -FilterHashtable @{LogName='Application'; Level=1,2,3; StartTime=(Get-Date).AddDays(-14)} -MaxEvents 120 | "
        "Where-Object { $_.Message -match 'SystemSettings|WindowsCamera|FrameServer|camera|usbvideo|mfplat' -or $_.ProviderName -match 'Application Error|Windows Error Reporting' -and $_.Message -match 'SystemSettings|Camera|FrameServer' } | "
        "Select-Object -First 15 TimeCreated,Id,ProviderName,LevelDisplayName,@{N='Message';E={($_.Message -replace '\\s+',' ').Substring(0,[Math]::Min(280,($_.Message -replace '\\s+',' ').Length))}}; "
        "$sys = Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3; StartTime=(Get-Date).AddDays(-14)} -MaxEvents 120 | "
        "Where-Object { $_.Message -match 'camera|usbvideo|FrameServer|Kernel-PnP|webcam' } | "
        "Select-Object -First 10 TimeCreated,Id,ProviderName,LevelDisplayName,@{N='Message';E={($_.Message -replace '\\s+',' ').Substring(0,[Math]::Min(280,($_.Message -replace '\\s+',' ').Length))}}; "
        "@{application_events=@($app); system_events=@($sys)} | ConvertTo-Json -Depth 4 -Compress",
        timeout=18.0,
    )

    events_obj = evt_data if isinstance(evt_data, dict) else {}
    return {
        "platform_supported": True,
        "layers": {
            "hardware_system": {
                "ok": ok_sys,
                "data": sys_data if isinstance(sys_data, dict) else {},
                "error": sys_err,
            },
            "pnp_enumeration": {
                "ok": ok_pnp,
                "devices": as_list(pnp_data),
                "error": pnp_err,
            },
            "drivers": {
                "ok": ok_drv,
                "drivers": as_list(drv_data),
                "error": drv_err,
            },
            "services": {
                "ok": ok_svc,
                "services": as_list(svc_data),
                "error": svc_err,
            },
            "privacy_permissions": {
                "ok": ok_priv,
                "data": priv_data if isinstance(priv_data, dict) else {},
                "error": priv_err,
            },
            "event_logs": {
                "ok": ok_evt,
                "application_events": as_list(events_obj.get("application_events")),
                "system_events": as_list(events_obj.get("system_events")),
                "error": evt_err,
            },
        },
        "notes": [
            "All checks were strictly read-only (P2). No drivers, services, or registry values were modified.",
            "Physical camera shutter/Fn hotkey switch state cannot always be detected via software alone.",
            "Settings app crashes and camera video-stream failures are analyzed independently.",
        ],
    }
