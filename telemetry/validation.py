"""Валидация значений по типу: скаляр = bool или число.

Правила:
* ``bool`` принимается только как ``True``/``False``;
* ``int`` — только целое, при этом ``bool`` НЕ считается целым;
* ``float`` — число (int или float), кроме ``NaN`` и ``±Inf``;
* строки, списки, словари, ``None`` и прочие типы отклоняются.
"""

from __future__ import annotations

import math
from typing import Any

from .models import SUPPORTED_TYPES


def validate_scalar(value: Any, declared_type: str) -> tuple[bool, str]:
    """Возвращает ``(is_valid, reason)`` для одного значения."""
    if declared_type not in SUPPORTED_TYPES:
        return False, f"unsupported declared type: {declared_type!r}"

    if declared_type == "bool":
        if type(value) is bool:
            return True, ""
        return False, f"expected bool, got {type(value).__name__}"

    if declared_type == "int":
        if type(value) is bool:
            return False, "bool is not a numeric int"
        if type(value) is int:
            return True, ""
        return False, f"expected int, got {type(value).__name__}"

    # float: int допустим как числовой скаляр, bool — нет
    if type(value) is bool:
        return False, "bool is not a numeric float"
    if not isinstance(value, (int, float)):
        return False, f"expected float, got {type(value).__name__}"
    if not math.isfinite(float(value)):
        return False, "NaN/Inf is not a valid scalar"
    return True, ""


def encode_value(value: Any, declared_type: str) -> tuple[float | None, int | None, str]:
    """Готовит валидное значение к записи в SQLite.

    Возвращает ``(value_num, value_bool, value_type)``.
    """
    if declared_type == "bool":
        return None, int(value), "bool"
    if declared_type == "int":
        return float(value), None, "int"
    return float(value), None, "float"
