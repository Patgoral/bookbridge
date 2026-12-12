"""Resolve audiobook durations for mapping writers."""

import logging
import math
from typing import Callable, Optional

logger = logging.getLogger(__name__)


def resolve_bookorbit_audio_duration(
    audio_source_id: str,
    audio_duration: Optional[float],
    get_client: Callable,
) -> Optional[float]:
    """Use a supplied positive duration, or retrieve it from BookOrbit."""
    try:
        supplied = float(audio_duration) if audio_duration is not None else 0.0
    except (TypeError, ValueError):
        supplied = 0.0
    if math.isfinite(supplied) and supplied > 0:
        return supplied

    client = get_client()
    if client is None or not callable(getattr(client, "get_audiobook_info", None)):
        logger.warning("Cannot resolve BookOrbit duration for %s: client unavailable", audio_source_id)
        return None
    try:
        info = client.get_audiobook_info(audio_source_id)
        resolved = float((info or {}).get("duration_seconds") or 0.0)
    except (TypeError, ValueError, AttributeError) as exc:
        logger.warning("Invalid BookOrbit duration for %s: %s", audio_source_id, exc)
        return None
    if not math.isfinite(resolved) or resolved <= 0:
        logger.warning("BookOrbit returned no usable duration for %s", audio_source_id)
        return None
    return resolved
