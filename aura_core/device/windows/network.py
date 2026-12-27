"""Read-only Windows network adapter, DNS resolution, and TCP latency diagnostics."""

from __future__ import annotations

import socket
import time
from typing import Any

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json


def _dns_probe(hostname: str) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
        ips = sorted({str(info[4][0]) for info in infos})
        return {
            "hostname": hostname,
            "resolved": True,
            "addresses": ips[:6],
            "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
        }
    except OSError as exc:
        return {
            "hostname": hostname,
            "resolved": False,
            "addresses": [],
            "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
            "error": str(exc),
        }


def _tcp_probe(host: str, port: int, timeout: float = 2.5) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return {
                "target": f"{host}:{port}",
                "reachable": True,
                "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
            }
    except OSError as exc:
        return {
            "target": f"{host}:{port}",
            "reachable": False,
            "latency_ms": round((time.perf_counter() - start) * 1000.0, 2),
            "error": str(exc),
        }


def collect_network_diagnostics(*, dns_target: str = "example.com") -> dict[str, Any]:
    adapters: list[dict[str, Any]] = []
    dns_servers: list[dict[str, Any]] = []
    adapter_error: str | None = None

    if is_windows():
        ok_a, a_data, adapter_error = run_readonly_powershell_json(
            "Get-NetAdapter | Select-Object Name,InterfaceDescription,Status,LinkSpeed,MacAddress | ConvertTo-Json -Compress"
        )
        if ok_a:
            adapters = as_list(a_data)
        ok_d, d_data, _ = run_readonly_powershell_json(
            "Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object { $_.ServerAddresses.Count -gt 0 } | "
            "Select-Object InterfaceAlias,ServerAddresses | ConvertTo-Json -Compress"
        )
        if ok_d:
            dns_servers = as_list(d_data)

    return {
        "platform_supported": is_windows(),
        "adapters": adapters,
        "adapter_error": adapter_error,
        "dns_servers": dns_servers,
        "dns_probe": _dns_probe(dns_target),
        "loopback_ollama_probe": _tcp_probe("127.0.0.1", 11434, timeout=1.5),
        "notes": [
            "Only non-invasive read-only adapter queries, one DNS lookup, and local loopback check were performed.",
        ],
    }
