"""Bridge to the machine-learning package in <project>/ml (bhoomi_ml).

The engine is loaded once, on first use. If the ML dependencies are missing or no model has been
trained yet, callers get a clear reason instead of an error, and the rule-based analysis keeps working.
"""

import sys

from ..config import ML_DIR

_engine = None
_error: str | None = None


def get_engine():
    """Return (engine, None) or (None, reason)."""
    global _engine, _error
    if _engine is None and _error is None:
        try:
            if str(ML_DIR) not in sys.path:
                sys.path.insert(0, str(ML_DIR))
            from bhoomi_ml.engine import Engine

            _engine = Engine()
        except Exception as exc:  # missing scikit-learn/pandas, or ml folder not found
            _error = f"ML package could not be loaded ({type(exc).__name__}: {exc}). Expected it in {ML_DIR}."
    return _engine, _error


def reload_models() -> None:
    engine, _ = get_engine()
    if engine is not None:
        engine.reload()
