"""Safe deterministic verification tools (AST math evaluator & Python syntax checker).

Never executes arbitrary code (no eval, no exec).
"""

from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass

from aura_core.schemas.claims import VerificationStatus
from aura_core.schemas.evidence import EvidenceItem, SourceType

_MAX_EXPONENT = 100
_MAX_EXPRESSION_LEN = 120

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "pow": pow,
}


@dataclass(slots=True)
class DeterministicResult:
    status: VerificationStatus
    confidence: float
    method: str
    rationale: str
    evidence: EvidenceItem
    suggested_correction: str | None = None


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError("Exponent exceeds safe limit.")
        if isinstance(node.op, ast.Div | ast.FloorDiv | ast.Mod) and right == 0:
            raise ValueError("Division by zero.")
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        if node.keywords:
            raise ValueError("Keyword arguments are not permitted.")
        args = [_eval_node(a) for a in node.args]
        if node.func.id == "pow" and len(args) == 2 and abs(args[1]) > _MAX_EXPONENT:
            raise ValueError("Exponent exceeds safe limit.")
        if node.func.id == "sqrt" and len(args) == 1 and args[0] < 0:
            raise ValueError("Square root of negative number is not real.")
        return float(_SAFE_FUNCS[node.func.id](*args))
    raise ValueError("Unsupported or unsafe expression element.")


def safe_eval_arithmetic(expr: str) -> float:
    """Safely evaluate a bounded arithmetic expression using Python AST."""
    normalized = (
        expr.strip()
        .replace("^", "**")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace(",", "")
    )
    if not normalized or len(normalized) > _MAX_EXPRESSION_LEN:
        raise ValueError("Expression length out of bounds.")
    # Reject anything outside strict arithmetic characters
    if not re.fullmatch(r"[0-9a-zA-Z\s\+\-\*/\(\)\.%]+", normalized):
        raise ValueError("Disallowed characters in expression.")
    tree = ast.parse(normalized, mode="eval")
    result = _eval_node(tree)
    if not math.isfinite(result):
        raise ValueError("Result is not finite.")
    return result


def _fmt_num(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def check_math_claim(claim_text: str) -> DeterministicResult | None:
    """Verify deterministic arithmetic/percentage/comparison claims."""
    text = claim_text.strip().rstrip(".!?")

    # 1. Percentage pattern: "15% of 200 is 35" / "20 percent of 150 equals 30"
    pct_match = re.search(
        r"(-?\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(-?\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:=|==|is|equals|is equal to)\s*(-?\d+(?:,\d{3})*(?:\.\d+)?)",
        text,
        re.I,
    )
    if pct_match:
        pct = float(pct_match.group(1).replace(",", ""))
        base = float(pct_match.group(2).replace(",", ""))
        claimed = float(pct_match.group(3).replace(",", ""))
        actual = (pct / 100.0) * base
        ok = math.isclose(actual, claimed, rel_tol=1e-6, abs_tol=1e-6)
        ev = EvidenceItem(
            evidence_id="ev_math_pct",
            source_id="aura_ast_math",
            source_type=SourceType.DETERMINISTIC_MATH,
            source_name="AURA Safe Math Evaluator (AST)",
            passage=f"({_fmt_num(pct)} / 100) * {_fmt_num(base)} = {_fmt_num(actual)} (claimed: {_fmt_num(claimed)})",
            location="deterministic_calc",
            relevance_score=1.0,
            reliability_note="Computed deterministically without LLM involvement.",
        )
        if ok:
            return DeterministicResult(
                status=VerificationStatus.SUPPORTED,
                confidence=1.0,
                method="deterministic_math",
                rationale=f"Verified deterministically: {_fmt_num(pct)}% of {_fmt_num(base)} equals {_fmt_num(actual)}.",
                evidence=ev,
            )
        return DeterministicResult(
            status=VerificationStatus.CONTRADICTED,
            confidence=1.0,
            method="deterministic_math",
            rationale=f"Calculation mismatch: {_fmt_num(pct)}% of {_fmt_num(base)} equals {_fmt_num(actual)}, not {_fmt_num(claimed)}.",
            evidence=ev,
            suggested_correction=f"{_fmt_num(pct)}% of {_fmt_num(base)} is {_fmt_num(actual)}.",
        )

    # 2. Inequality pattern: "10 > 20", "5 is greater than 10", "3 is less than 7"
    ineq_match = re.search(
        r"(-?\d+(?:\.\d+)?)\s*(>|>=|<|<=|is greater than|is less than)\s*(-?\d+(?:\.\d+)?)",
        text,
        re.I,
    )
    if ineq_match:
        lhs = float(ineq_match.group(1))
        op_raw = ineq_match.group(2).lower()
        rhs = float(ineq_match.group(3))
        if op_raw in (">", "is greater than"):
            ok, sym = lhs > rhs, ">"
        elif op_raw == ">=":
            ok, sym = lhs >= rhs, ">="
        elif op_raw in ("<", "is less than"):
            ok, sym = lhs < rhs, "<"
        else:
            ok, sym = lhs <= rhs, "<="
        ev = EvidenceItem(
            evidence_id="ev_math_cmp",
            source_id="aura_ast_math",
            source_type=SourceType.DETERMINISTIC_MATH,
            source_name="AURA Safe Math Evaluator (AST)",
            passage=f"Evaluated comparison: {_fmt_num(lhs)} {sym} {_fmt_num(rhs)} -> {ok}",
            location="deterministic_calc",
            relevance_score=1.0,
            reliability_note="Computed deterministically without LLM involvement.",
        )
        return DeterministicResult(
            status=VerificationStatus.SUPPORTED if ok else VerificationStatus.CONTRADICTED,
            confidence=1.0,
            method="deterministic_math",
            rationale=f"Comparison {_fmt_num(lhs)} {sym} {_fmt_num(rhs)} evaluates to {ok}.",
            evidence=ev,
            suggested_correction=None if ok else f"{_fmt_num(lhs)} is not {sym} {_fmt_num(rhs)}.",
        )

    # 3. Equality pattern: "2 + 2 = 5", "15 * 4 equals 60", "sqrt(144) is 12"
    func_eq_match = re.search(
        r"((?:sqrt|abs|round|pow)\s*\([^\)]+\))\s*(?:=|==|equals|is equal to|\bis\b)\s*(-?\d+(?:,\d{3})*(?:\.\d+)?)\b",
        text,
        re.I,
    )
    eq_match = func_eq_match or re.search(
        r"(?:^|[:\s])([-\d\(\)\.\s\+\-\*\/\^×÷]*\d[\d\(\)\.\s\+\-\*\/\^×÷]*?)\s*(?:=|==|equals|is equal to|\bis\b)\s*(-?\d+(?:,\d{3})*(?:\.\d+)?)\b",
        text,
        re.I,
    )
    if eq_match:
        lhs_raw = eq_match.group(1).strip()
        rhs_raw = eq_match.group(2).strip()
        # Require at least one operator or function call so plain facts ("Python is 3") are skipped
        if not re.search(r"[\+\-\*/\^×÷]|sqrt|abs|round|pow", lhs_raw, re.I):
            return None
        try:
            actual = safe_eval_arithmetic(lhs_raw)
            claimed = float(rhs_raw.replace(",", ""))
        except ValueError:
            return None
        ok = math.isclose(actual, claimed, rel_tol=1e-6, abs_tol=1e-6)
        ev = EvidenceItem(
            evidence_id="ev_math_eq",
            source_id="aura_ast_math",
            source_type=SourceType.DETERMINISTIC_MATH,
            source_name="AURA Safe Math Evaluator (AST)",
            passage=f"{lhs_raw} = {_fmt_num(actual)} (claimed: {_fmt_num(claimed)})",
            location="deterministic_calc",
            relevance_score=1.0,
            reliability_note="Computed deterministically without LLM involvement.",
        )
        if ok:
            return DeterministicResult(
                status=VerificationStatus.SUPPORTED,
                confidence=1.0,
                method="deterministic_math",
                rationale=f"Verified deterministically: {lhs_raw} = {_fmt_num(actual)}.",
                evidence=ev,
            )
        return DeterministicResult(
            status=VerificationStatus.CONTRADICTED,
            confidence=1.0,
            method="deterministic_math",
            rationale=f"Arithmetic error: {lhs_raw} evaluates to {_fmt_num(actual)}, not {_fmt_num(claimed)}.",
            evidence=ev,
            suggested_correction=f"{lhs_raw} = {_fmt_num(actual)}.",
        )

    return None


def check_python_syntax_claim(claim_text: str) -> DeterministicResult | None:
    """Check Python code block syntax safely with ast.parse (never executes code)."""
    match = re.search(r"```(?:python|py)?\s*\n([\s\S]*?)```", claim_text, re.I)
    if not match:
        return None
    code = match.group(1)
    try:
        ast.parse(code)
        ev = EvidenceItem(
            evidence_id="ev_code_ast",
            source_id="aura_python_ast",
            source_type=SourceType.DETERMINISTIC_CODE,
            source_name="Python AST Syntax Checker",
            passage="ast.parse() succeeded with no syntax errors (code was NOT executed).",
            location="static_syntax_check",
            relevance_score=1.0,
            reliability_note="Static syntax check only; runtime correctness and logic were not tested.",
        )
        return DeterministicResult(
            status=VerificationStatus.SUPPORTED,
            confidence=0.85,
            method="deterministic_python_syntax",
            rationale="Python code parses cleanly with no syntax errors. Runtime behavior and logic were not executed or verified.",
            evidence=ev,
        )
    except SyntaxError as exc:
        err_msg = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        ev = EvidenceItem(
            evidence_id="ev_code_ast",
            source_id="aura_python_ast",
            source_type=SourceType.DETERMINISTIC_CODE,
            source_name="Python AST Syntax Checker",
            passage=err_msg,
            location=f"line {exc.lineno or '?'}",
            relevance_score=1.0,
            reliability_note="Static syntax check only (code was NOT executed).",
        )
        return DeterministicResult(
            status=VerificationStatus.CONTRADICTED,
            confidence=0.98,
            method="deterministic_python_syntax",
            rationale=f"The Python snippet fails static syntax parsing: {err_msg}.",
            evidence=ev,
            suggested_correction=f"Fix Python syntax error ({err_msg}).",
        )
