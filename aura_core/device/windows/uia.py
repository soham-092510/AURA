"""Read-only Windows UI Automation (UIA) accessibility-tree inspector.

Inspired by Microsoft Hybrid Computer Use (HCU) and openSkydive semantic desktop
perception — implemented cleanly in original AURA code with zero external deps.

Security & privacy rules:
- Strictly read-only (never clicks, types, or alters focus).
- Password / IsPassword elements are masked and never returned in plaintext.
- Capped at 35 concise interactive elements to stay fast and token-lean.
"""

from __future__ import annotations

import platform
from typing import Any

from aura_core.device.windows.runner import as_list, is_windows, run_readonly_powershell_json


def inspect_active_window_controls(*, max_elements: int = 35) -> dict[str, Any]:
    """Return semantic controls with BoundingRectangle coordinates of the foreground window."""
    if not is_windows():
        return {
            "platform_supported": False,
            "ok": False,
            "os": platform.platform(),
            "controls": [],
            "error": "Windows UI Automation inspection requires Windows.",
        }

    cap = max(5, min(int(max_elements), 60))
    script = (
        "Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes; "
        "Add-Type -TypeDefinition '"
        "using System; using System.Runtime.InteropServices; "
        "public class WinFG { [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); }'; "
        "$hwnd = [WinFG]::GetForegroundWindow(); "
        "if ($hwnd -eq [IntPtr]::Zero) { @{ok=$false; error='No active foreground window'} | ConvertTo-Json -Compress; exit }; "
        "$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd); "
        "$winName = $root.Current.Name; "
        "$procName = try { (Get-Process -Id $root.Current.ProcessId).ProcessName } catch { 'unknown' }; "
        "$cond = New-Object System.Windows.Automation.OrCondition("
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)),"
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Edit)),"
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::TabItem)),"
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::MenuItem)),"
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Hyperlink)),"
        "  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::ComboBox))"
        "); "
        "$elems = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond); "
        "$out = @(); "
        "$idx = 0; "
        "foreach ($e in $elems) { "
        "  if ($out.Count -ge " + str(cap) + ") { break }; "
        "  $cur = $e.Current; "
        "  if ($cur.IsOffscreen) { continue }; "
        "  $label = if ($cur.IsPassword) { '[PASSWORD FIELD REDACTED]' } else { ($cur.Name -replace '\\s+',' ').Trim() }; "
        "  if (-not $label) { continue }; "
        "  if ($label.Length -gt 80) { $label = $label.Substring(0, 80) }; "
        "  $r = $cur.BoundingRectangle; "
        "  $bx = if ([double]::IsInfinity($r.X) -or [double]::IsNaN($r.X)) { 0 } else { [int][math]::Round($r.X) }; "
        "  $by = if ([double]::IsInfinity($r.Y) -or [double]::IsNaN($r.Y)) { 0 } else { [int][math]::Round($r.Y) }; "
        "  $bw = if ([double]::IsInfinity($r.Width) -or [double]::IsNaN($r.Width)) { 0 } else { [int][math]::Round($r.Width) }; "
        "  $bh = if ([double]::IsInfinity($r.Height) -or [double]::IsNaN($r.Height)) { 0 } else { [int][math]::Round($r.Height) }; "
        "  $idx += 1; "
        "  $out += @{id=$idx; type=$cur.ControlType.ProgrammaticName -replace '^ControlType\\.',''; "
        "    name=$label; enabled=[bool]$cur.IsEnabled; automation_id=$cur.AutomationId; "
        "    x=$bx; y=$by; width=$bw; height=$bh; center_x=[int]($bx+$bw/2); center_y=[int]($by+$bh/2)}; "
        "} "
        "@{ok=$true; window_title=$winName; process=$procName; control_count=$out.Count; controls=$out} | ConvertTo-Json -Depth 3 -Compress"
    )
    ok, data, err = run_readonly_powershell_json(script, timeout=8.0)
    if not ok or not isinstance(data, dict):
        return {
            "platform_supported": True,
            "ok": False,
            "controls": [],
            "error": err or "Could not inspect foreground window controls.",
        }
    data["platform_supported"] = True
    data["controls"] = as_list(data.get("controls"))
    return data


def find_ui_control_by_name(query: str, *, max_elements: int = 55) -> dict[str, Any]:
    """Ground a spoken/typed element name to exact Windows UIA bounding-box coordinates."""
    needle = query.strip().lower()
    if not needle:
        return {"ok": False, "found": False, "error": "Empty element query."}
    snap = inspect_active_window_controls(max_elements=max_elements)
    if not snap.get("ok"):
        return {**snap, "found": False}
    controls = snap.get("controls") or []
    exact = [c for c in controls if str(c.get("name") or "").lower() == needle]
    partial = [c for c in controls if needle in str(c.get("name") or "").lower() and c not in exact]
    matches = exact or partial
    if not matches:
        return {
            "ok": True,
            "found": False,
            "window_title": snap.get("window_title"),
            "process": snap.get("process"),
            "matches": [],
        }
    best = matches[0]
    return {
        "ok": True,
        "found": True,
        "window_title": snap.get("window_title"),
        "process": snap.get("process"),
        "best": best,
        "matches": matches[:5],
    }
