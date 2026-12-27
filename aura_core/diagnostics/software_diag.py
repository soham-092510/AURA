"""Software & Python traceback diagnostic analyzer (static AST only, zero code execution)."""

from __future__ import annotations

import ast
import re
from typing import Any

from aura_core.security.redaction import redact_text

_SECRET_PAT = re.compile(
    r"(?i)(api[_\-]?key|secret|password|token)\s*=\s*['\"][^'\"]{8,}['\"]"
)
_TRACEBACK_ERR_PAT = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception|Exit|Interrupt)):\s*(.*)$", re.M
)
_FILE_LINE_PAT = re.compile(r'File\s+"([^"]+)",\s+line\s+(\d+),\s+in\s+(.+)')


def _explain_exception(exc_type: str, msg: str) -> str:
    hints = {
        "ModuleNotFoundError": "A Python package or local module is missing from the active virtual environment or PYTHONPATH.",
        "ImportError": "A requested symbol could not be imported — often caused by version mismatch or circular imports.",
        "KeyError": "Dictionary lookup accessed a missing key. Use .get() or validate input schema first.",
        "AttributeError": "Object does not have the referenced attribute/method (often NoneType from a failed lookup).",
        "TypeError": "Operation or function call received an unexpected type or argument count.",
        "IndexError": "Sequence index is out of range; check empty list/bounds before indexing.",
        "ZeroDivisionError": "Division or modulo by zero occurred; guard denominator.",
        "SyntaxError": "Python failed to parse the file before running — check missing brackets, colons, or quotes.",
        "PermissionError": "OS or policy denied file/network/device access.",
        "FileNotFoundError": "Referenced path does not exist or working directory differs from expectation.",
        "ConnectionRefusedError": "Target local/remote server is not listening on that host/port.",
        "JSONDecodeError": "Expected valid JSON but received malformed text, HTML error page, or empty response.",
    }
    return hints.get(exc_type, f"Runtime exception ({exc_type}): inspect frame inputs and state right before the failing line.")


def analyze_python_code(code: str) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    syntax_ok = True
    syntax_error: str | None = None

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        syntax_ok = False
        syntax_error = f"SyntaxError at line {exc.lineno}, col {exc.offset}: {exc.msg}"
        findings.append(
            {
                "rule_id": "SW-SYNTAX",
                "severity": "HIGH",
                "line": exc.lineno or 1,
                "message": syntax_error,
                "suggestion": "Fix the syntax issue before executing or importing this module.",
            }
        )
        return {
            "syntax_ok": syntax_ok,
            "syntax_error": syntax_error,
            "findings": findings,
            "stats": {"lines": len(code.splitlines()), "functions": 0, "classes": 0},
            "note": "Static AST inspection only; submitted code was NOT executed.",
        }

    funcs = 0
    classes = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            funcs += 1
            for default in node.args.defaults + node.args.kw_defaults:
                if isinstance(default, ast.List | ast.Dict | ast.Set):
                    findings.append(
                        {
                            "rule_id": "SW-MUTABLE-DEFAULT",
                            "severity": "MODERATE",
                            "line": node.lineno,
                            "message": f"Function '{node.name}' uses a mutable default argument.",
                            "suggestion": "Default to None and initialize inside the function body.",
                        }
                    )
        elif isinstance(node, ast.ClassDef):
            classes += 1
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(
                {
                    "rule_id": "SW-BARE-EXCEPT",
                    "severity": "MODERATE",
                    "line": node.lineno,
                    "message": "Bare 'except:' catches KeyboardInterrupt and hides unexpected bugs.",
                    "suggestion": "Catch specific exception types (or 'Exception' with logging).",
                }
            )
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
            findings.append(
                {
                    "rule_id": "SW-UNSAFE-EXEC",
                    "severity": "HIGH",
                    "line": node.lineno,
                    "message": f"Dynamic code execution via '{node.func.id}()' detected.",
                    "suggestion": "Replace with ast.literal_eval(), safe AST parsing, or explicit dispatch.",
                }
            )

    for idx, line in enumerate(code.splitlines(), start=1):
        if _SECRET_PAT.search(line):
            findings.append(
                {
                    "rule_id": "SW-SECRET",
                    "severity": "HIGH",
                    "line": idx,
                    "message": f"Possible hardcoded secret on line {idx}: {redact_text(line.strip())}",
                    "suggestion": "Move credentials into environment variables / .env (gitignored).",
                }
            )

    return {
        "syntax_ok": syntax_ok,
        "syntax_error": syntax_error,
        "findings": findings,
        "stats": {"lines": len(code.splitlines()), "functions": funcs, "classes": classes},
        "note": "Static AST inspection only; submitted code was NOT executed.",
    }


def analyze_traceback(traceback_text: str) -> dict[str, Any]:
    frames = [
        {"file": m.group(1), "line": int(m.group(2)), "function": m.group(3).strip()}
        for m in _FILE_LINE_PAT.finditer(traceback_text)
    ]
    err_matches = list(_TRACEBACK_ERR_PAT.finditer(traceback_text))
    if err_matches:
        last = err_matches[-1]
        exc_type, exc_msg = last.group(1), last.group(2).strip()
        explanation = _explain_exception(exc_type, exc_msg)
    else:
        exc_type, exc_msg = "UnknownError", ""
        explanation = "No standard Python exception header detected. Check full stderr log."

    return {
        "exception_type": exc_type,
        "message": redact_text(exc_msg),
        "origin_frame": frames[-1] if frames else None,
        "frame_count": len(frames),
        "frames": frames[-8:],
        "likely_cause_hint": explanation,
    }


def run_software_diagnostics(*, code: str | None = None, traceback_text: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if code and code.strip():
        out["code_analysis"] = analyze_python_code(code)
    if traceback_text and traceback_text.strip():
        out["traceback_analysis"] = analyze_traceback(traceback_text)
    if not out:
        out["error"] = "Provide Python code and/or a traceback string to analyze."
    return out
