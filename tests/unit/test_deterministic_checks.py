"""Unit tests for safe deterministic math and Python syntax checkers."""

from __future__ import annotations

import pytest

from aura_core.reliability.deterministic_checks import (
    check_math_claim,
    check_python_syntax_claim,
    safe_eval_arithmetic,
)
from aura_core.schemas.claims import VerificationStatus


def test_math_equality_supported() -> None:
    res = check_math_claim("2 + 2 = 4.")
    assert res is not None
    assert res.status == VerificationStatus.SUPPORTED
    assert res.confidence == 1.0


def test_math_equality_contradicted() -> None:
    res = check_math_claim("15 * 4 equals 75.")
    assert res is not None
    assert res.status == VerificationStatus.CONTRADICTED
    assert res.suggested_correction == "15 * 4 = 60."


def test_math_percentage_contradicted_and_supported() -> None:
    bad = check_math_claim("15% of 200 is 35.")
    assert bad is not None
    assert bad.status == VerificationStatus.CONTRADICTED
    assert "30" in (bad.suggested_correction or "")

    good = check_math_claim("20 percent of 150 equals 30.")
    assert good is not None
    assert good.status == VerificationStatus.SUPPORTED


def test_math_inequality() -> None:
    bad = check_math_claim("5 is greater than 10.")
    assert bad is not None
    assert bad.status == VerificationStatus.CONTRADICTED

    good = check_math_claim("3 < 7")
    assert good is not None
    assert good.status == VerificationStatus.SUPPORTED


def test_math_sqrt_and_power() -> None:
    res = check_math_claim("sqrt(144) = 12")
    assert res is not None
    assert res.status == VerificationStatus.SUPPORTED

    res2 = check_math_claim("2^10 = 1024")
    assert res2 is not None
    assert res2.status == VerificationStatus.SUPPORTED


def test_math_skips_non_math_sentence() -> None:
    assert check_math_claim("Python is a popular programming language.") is None


def test_math_division_by_zero_rejected() -> None:
    with pytest.raises(ValueError):
        safe_eval_arithmetic("10 / 0")


def test_python_syntax_valid_and_invalid() -> None:
    valid = check_python_syntax_claim("```python\ndef add(a, b):\n    return a + b\n```")
    assert valid is not None
    assert valid.status == VerificationStatus.SUPPORTED

    invalid = check_python_syntax_claim("```python\ndef broken(a, b\n    return a\n```")
    assert invalid is not None
    assert invalid.status == VerificationStatus.CONTRADICTED
    assert "SyntaxError" in invalid.rationale
