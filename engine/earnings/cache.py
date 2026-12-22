"""Hold verified earnings facts independently of transient data-source failures."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError

from engine.earnings.infosys import ReleaseSource, VerificationError, build_brief

logger = logging.getLogger(__name__)
_BUNDLE = Path(__file__).resolve().parents[2] / "web/data/infosys-earnings-brief.json"


class EarningsCache:
    def __init__(self, bundled: dict) -> None:
        self._lock = Lock()
        self._state = {"brief": bundled, "refresh_status": "bundled", "last_check_at": None}

    def read(self) -> dict:
        with self._lock:
            return dict(self._state)

    def refresh(self) -> None:
        try:
            brief = build_brief(ReleaseSource())
            with self._lock:
                if brief["current"]["period_end"] < self._state["brief"]["current"]["period_end"]:
                    raise VerificationError("Refusing to replace the brief with an older quarter")
                self._state = {
                    "brief": brief,
                    "refresh_status": "verified",
                    "last_check_at": datetime.now(timezone.utc).isoformat(),
                }
        except Exception as error:
            # Keep serving the last verified figures when a source is unavailable or disagrees.
            with self._lock:
                self._state = {
                    **self._state,
                    "refresh_status": "verification_unavailable",
                    "last_check_at": datetime.now(timezone.utc).isoformat(),
                }
            logger.warning("infosys_refresh_failed type=%s status=%s", type(error).__name__,
                           error.code if isinstance(error, HTTPError) else None)


_cache = EarningsCache(json.loads(_BUNDLE.read_text(encoding="utf-8")))


def get_earnings_brief() -> dict:
    return _cache.read()


def refresh_cached_brief() -> None:
    _cache.refresh()
