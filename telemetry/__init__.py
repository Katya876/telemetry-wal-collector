"""Сбор телеметрии: 4 источника, 20 трендов, SQLite + самописный WAL, окно 3600 точек."""

from .engine import TelemetryEngine
from .models import Rejected, Sample, TickStats, Trend
from .sources import SourceSet, TelemetrySource
from .storage import TelemetryStore
from .trends import TRENDS
from .validation import encode_value, validate_scalar
from .wal import WalJournal
from .window import WindowManager

__all__ = [
    "TelemetryEngine",
    "Rejected",
    "Sample",
    "TickStats",
    "Trend",
    "TelemetrySource",
    "SourceSet",
    "TelemetryStore",
    "TRENDS",
    "validate_scalar",
    "encode_value",
    "WalJournal",
    "WindowManager",
]
