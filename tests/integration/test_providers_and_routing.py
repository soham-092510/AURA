"""Tests for DPAPI credential vault, provider plugin API, Wi-Fi parser, and follow-up routing."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from aura_core.config import Settings
from aura_core.device.windows.wifi import parse_netsh_wlan_interfaces
from aura_core.security.credentials import CredentialStore, mask_key
from services.api.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "local",
        upload_dir=tmp_path / "uploads",
        ollama_base_url="http://127.0.0.1:1",  # fast offline fail
    )
    app = create_app(cfg)
    return TestClient(app, headers=app.state.container.auth.auth_headers())


def test_mask_key_never_exposes_raw_secret() -> None:
    secret = "sk-proj-1234567890abcdefWXYZ"
    masked = mask_key(secret)
    assert secret not in masked
    assert "••••" in masked
    assert masked.endswith("WXYZ")


def test_credential_store_roundtrip_and_delete(tmp_path: Path) -> None:
    cs = CredentialStore(tmp_path / "credentials.dpapi.json")
    cs.set_key("openai", "sk-test-super-secret-9988")
    key, source = cs.get_key("openai")
    assert key == "sk-test-super-secret-9988"
    assert source in ("windows_dpapi", "memory_only")

    st = cs.status("openai")
    assert st["has_key"] is True
    assert "super-secret" not in str(st["key_mask"])

    if cs.backend_name == "windows_dpapi":
        raw_disk = (tmp_path / "credentials.dpapi.json").read_text(encoding="utf-8")
        assert "sk-test-super-secret-9988" not in raw_disk

    assert cs.delete_key("openai") is True
    key2, src2 = cs.get_key("openai")
    assert key2 == ""
    assert src2 == "none"


def test_provider_plugin_api_lifecycle(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    r = client.get("/api/v1/providers")
    assert r.status_code == 200
    body = r.json()
    providers = {p["provider_id"]: p for p in body["providers"]}
    assert "openai" in providers and "anthropic" in providers and "gemini" in providers and "openrouter" in providers
    assert providers["openai"]["key_page_url"] == "https://platform.openai.com/api-keys"
    assert providers["anthropic"]["key_page_url"] == "https://console.anthropic.com/settings/keys"
    assert providers["gemini"]["key_page_url"] == "https://aistudio.google.com/app/apikey"
    assert providers["openrouter"]["key_page_url"] == "https://openrouter.ai/keys"
    assert providers["ollama"]["enabled"] is True
    assert providers["openai"]["enabled"] is False

    # Cannot enable cloud provider without API key
    bad = client.patch("/api/v1/providers/openai", json={"enabled": True})
    assert bad.status_code == 400

    # Connect key + auto-enable (must NOT echo raw key!)
    secret = "sk-ant-api03-TESTSECRET123456"
    conn = client.post(
        "/api/v1/providers/anthropic/connect",
        json={"api_key": secret, "enable": True},
    )
    assert conn.status_code == 200
    assert secret not in conn.text
    p = conn.json()["provider"]
    assert p["has_key"] is True
    assert p["enabled"] is True
    assert "1234" in p["key_mask"] or "3456" in p["key_mask"]

    # Update role to primary and verify it persists without exposing key
    upd = client.patch("/api/v1/providers/anthropic", json={"role": "primary", "selected_model": "claude-3-5-haiku-latest"})
    assert upd.status_code == 200
    assert upd.json()["provider"]["role"] == "primary"
    assert secret not in upd.text

    # Remove key -> automatically disables cloud plugin
    rm = client.delete("/api/v1/providers/anthropic/key")
    assert rm.status_code == 200
    assert rm.json()["provider"]["has_key"] is False
    assert rm.json()["provider"]["enabled"] is False


def test_parse_netsh_wlan_interfaces() -> None:
    sample = """
    There is 1 interface on the system:

        Name                   : Wi-Fi
        Description            : Intel(R) Wi-Fi 6E AX211 160MHz
        State                  : connected
        SSID                   : HomeNet
        AP BSSID               : aa:bb:cc:dd:ee:ff
        Band                   : 5 GHz
        Channel                : 36
        Radio type             : 802.11ax
        Receive rate (Mbps)    : 1201
        Transmit rate (Mbps)   : 864
        Signal                 : 88%
    """
    parsed = parse_netsh_wlan_interfaces(sample)
    assert parsed["adapter_description"] == "Intel(R) Wi-Fi 6E AX211 160MHz"
    assert parsed["band"] == "5 GHz"
    assert parsed["signal_pct"] == "88%"
    assert parsed["rx_rate_mbps"] == "1201"


def test_camera_followup_does_not_dump_laptop_specs(tmp_path: Path, monkeypatch) -> None:
    from aura_core.agent import head_agent as ha_mod

    fake_cam = {
        "platform_supported": True,
        "layers": {
            "pnp_enumeration": {
                "ok": True,
                "devices": [
                    {
                        "FriendlyName": "HP Wide Vision HD Camera",
                        "Status": "Unknown",
                        "Problem": 45,
                        "Present": False,
                    }
                ],
            },
            "services": {"ok": True, "services": []},
            "privacy_permissions": {"ok": True, "data": {"hkcu_consent": "Allow"}},
        },
    }
    monkeypatch.setattr(ha_mod, "collect_camera_diagnostics", lambda: fake_cam)

    client = _make_client(tmp_path)
    first = client.post("/api/v1/agent/message", json={"message": "My camera isn't working. Diagnose it."})
    assert first.status_code == 200
    cid = first.json()["conversation_id"]
    assert "Error 45" in first.json()["assistant_message"]

    # Exact user follow-up that previously misrouted to laptop specs!
    followup = client.post(
        "/api/v1/agent/message",
        json={
            "conversation_id": cid,
            "message": "please do something which will fix this problem with any consiquences or without creating any problem to my laptop",
        },
    )
    assert followup.status_code == 200
    body = followup.json()
    assert "Here's what I see on your laptop:" not in body["assistant_message"]
    assert body["status"] == "WAITING_APPROVAL"
    assert body["approval"] is not None
    assert "Device Manager" in body["approval"]["title"]


def test_isp_lookup_separates_hardware_from_isp(tmp_path: Path, monkeypatch) -> None:
    from aura_core.agent import head_agent as ha_mod

    monkeypatch.setattr(
        ha_mod,
        "collect_wifi_diagnostics",
        lambda: {
            "platform_supported": True,
            "wifi_interface": {
                "adapter_description": "Intel(R) Wi-Fi 6E AX211 160MHz",
                "ssid": "TestNet",
            },
            "active_ip_config": [
                {
                    "InterfaceDescription": "Intel(R) Wi-Fi 6E AX211 160MHz",
                    "Gateway": "192.168.1.1",
                    "DNSServers": ["192.168.1.1", "8.8.8.8"],
                }
            ],
        },
    )

    async def _fake_isp() -> dict:
        return {
            "ok": True,
            "source": "https://ipinfo.io/json",
            "public_ip": "203.0.113.10",
            "org_asn": "AS55836 Reliance Jio Infocomm Limited",
            "city": "Pune",
            "country": "IN",
        }

    monkeypatch.setattr(ha_mod, "lookup_public_isp_info", _fake_isp)

    client = _make_client(tmp_path)
    res = client.post("/api/v1/agent/message", json={"message": "Who is supplying my internet?"})
    assert res.status_code == 200
    msg = res.json()["assistant_message"]
    assert "Reliance Jio" in msg
    assert "NOT your ISP" in msg
    assert "192.168.1.1" in msg
    assert res.json()["verified"] is True
