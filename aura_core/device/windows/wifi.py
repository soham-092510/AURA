"""Deep read-only Windows Wi-Fi, adapter chipset, IP/DHCP/DNS, and optional ISP/ASN lookup.

Privacy & honesty rules:
- Strictly read-only local checks by default (no credentials, no saved Wi-Fi passwords).
- Distinguishes clearly between:
  1. Wi-Fi adapter / chipset manufacturer (local hardware)
  2. Default gateway / router IP (local LAN)
  3. DNS server provider (local config)
  4. Public IP / ISP / ASN owner (ONLY via explicit external P3 lookup when requested)
"""

from __future__ import annotations

import logging
import platform
import re
import shutil
import subprocess
from typing import Any

import httpx

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json

logger = logging.getLogger(__name__)


def parse_netsh_wlan_interfaces(raw_output: str) -> dict[str, Any]:
    """Parse `netsh wlan show interfaces` output into clean key-value fields."""
    fields: dict[str, str] = {}
    key_map = {
        "name": "interface_name",
        "description": "adapter_description",
        "state": "state",
        "ssid": "ssid",
        "bssid": "bssid",
        "ap bssid": "bssid",
        "network type": "network_type",
        "radio type": "radio_type",
        "band": "band",
        "channel": "channel",
        "authentication": "authentication",
        "cipher": "cipher",
        "signal": "signal_pct",
        "receive rate (mbps)": "rx_rate_mbps",
        "transmit rate (mbps)": "tx_rate_mbps",
    }
    for line in raw_output.splitlines():
        m = re.match(r"^\s*([^:]+?)\s*:\s*(.+?)\s*$", line)
        if not m:
            continue
        k = m.group(1).strip().lower()
        v = m.group(2).strip()
        if k in key_map and key_map[k] not in fields:
            fields[key_map[k]] = v
    return fields


def collect_wifi_diagnostics() -> dict[str, Any]:
    if not is_windows():
        return {
            "platform_supported": False,
            "os": platform.platform(),
            "wifi_interface": {},
            "adapter_driver": {},
            "ip_config": {},
            "error": "Deep Windows Wi-Fi diagnostics require Windows.",
        }

    # 1. netsh wlan show interfaces (never reads saved keys/passwords!)
    wlan_info: dict[str, Any] = {}
    netsh = shutil.which("netsh")
    if netsh:
        try:
            proc = subprocess.run(
                [netsh, "wlan", "show", "interfaces"],
                capture_output=True,
                text=True,
                timeout=6.0,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                wlan_info = parse_netsh_wlan_interfaces(proc.stdout)
        except Exception as exc:
            logger.debug("WLAN interface inspection failed (%s)", type(exc).__name__)

    # 2. Driver metadata for Wi-Fi adapter
    ok_drv, drv_data, _ = run_readonly_powershell_json(
        "Get-CimInstance Win32_PnPSignedDriver | "
        "Where-Object { $_.DeviceClass -eq 'NET' -and ($_.Description -match 'Wi-Fi|Wireless|802\\.11|AX\\d+|WLAN') } | "
        "Select-Object -First 3 Description,Manufacturer,DriverProviderName,DriverVersion,DriverDate | "
        "ConvertTo-Json -Compress"
    )
    wifi_drivers = as_list(drv_data) if ok_drv else []

    # 3. IP / Gateway / DHCP / DNS for active interfaces
    ok_ip, ip_data, _ = run_readonly_powershell_json(
        "Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null } | "
        "Select-Object InterfaceAlias,InterfaceDescription,"
        "@{N='IPv4Address';E={($_.IPv4Address | Select-Object -First 1).IPAddress}},"
        "@{N='Gateway';E={($_.IPv4DefaultGateway | Select-Object -First 1).NextHop}},"
        "@{N='DNSServers';E={@($_.DNSServer | ForEach-Object { $_.ServerAddresses } | Where-Object { $_ } | Select-Object -First 4)}} | "
        "ConvertTo-Json -Depth 3 -Compress"
    )
    ip_configs = as_list(ip_data) if ok_ip else []
    for cfg_item in ip_configs:
        dns_raw = cfg_item.get("DNSServers")
        if isinstance(dns_raw, dict) and "value" in dns_raw:
            val = dns_raw["value"]
            cfg_item["DNSServers"] = val if isinstance(val, list) else [val]
        elif isinstance(dns_raw, str):
            cfg_item["DNSServers"] = [dns_raw]
        elif not isinstance(dns_raw, list):
            cfg_item["DNSServers"] = []

    ok_dhcp, dhcp_data, _ = run_readonly_powershell_json(
        "Get-CimInstance Win32_NetworkAdapterConfiguration | Where-Object { $_.IPEnabled -eq $true } | "
        "Select-Object -First 3 Description,DHCPEnabled,DHCPServer,MACAddress | ConvertTo-Json -Compress"
    )
    dhcp_configs = as_list(dhcp_data) if ok_dhcp else []

    return {
        "platform_supported": True,
        "freshness": "Live",
        "wifi_interface": wlan_info,
        "wifi_drivers": wifi_drivers,
        "active_ip_config": ip_configs,
        "dhcp_config": dhcp_configs,
        "notes": [
            "Read-only check; saved Wi-Fi passwords were NOT read.",
            "Adapter vendor (e.g., Intel/Realtek) is your laptop hardware — NOT your internet service provider (ISP).",
        ],
    }


async def lookup_public_isp_info(*, timeout: float = 6.0) -> dict[str, Any]:
    """External P3 read-only lookup to identify public IP owner / ISP / ASN.

    Strictly called only when the user asks who supplies their internet.
    """
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get("https://ipinfo.io/json", headers={"User-Agent": "AURA-Diagnostics/0.1"})
            resp.raise_for_status()
            data = resp.json()
            return {
                "ok": True,
                "source": "https://ipinfo.io/json",
                "permission_level": "P3_EXTERNAL_READONLY",
                "public_ip": data.get("ip"),
                "org_asn": data.get("org"),
                "city": data.get("city"),
                "region": data.get("region"),
                "country": data.get("country"),
                "note": "External lookup identifies the public IP/ASN holder (often your ISP or carrier NAT). It does not disclose private LAN credentials.",
            }
    except Exception as exc:
        return {
            "ok": False,
            "source": "https://ipinfo.io/json",
            "permission_level": "P3_EXTERNAL_READONLY",
            "error": type(exc).__name__,
            "note": "Could not reach external ISP/ASN lookup service (offline, blocked, or TLS restricted).",
        }
