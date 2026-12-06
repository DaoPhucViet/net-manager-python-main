"""Activity log service.

Single shared helper that every other service uses to append a row to
``NHATKYHETHONG``.  Centralising this avoids log schema drift: the JSON
payload written into ``NHATKYHETHONG.NOIDUNG`` always has the same
``{"actor": {...}, "details": {...}}`` shape regardless of the caller.

Requirements
------------
* 10.1 - log key events (auth, remote command, session lifecycle, deposit,
  order) with action, target type, target identifier, timestamp and content.
* 10.2 - the ``NOIDUNG`` field contains the actor identifier as a structured
  JSON value.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from ..repositories.nhatkyhethong_repo import NhatkyHethongRepo


# Allowed values for ``actor.type`` per the design's NHATKYHETHONG payload
# schema.  Any other value is rejected with ``ValueError``.
_ALLOWED_ACTOR_TYPES = frozenset({"OPERATOR", "CUSTOMER", "SYSTEM"})

# Required actor fields - mirror the schema documented in design.md
# ("Domain dataclasses (server-side) - NHATKYHETHONG payload schema").
_REQUIRED_ACTOR_FIELDS = ("type", "id", "name")


class LogService:
    """Async wrapper around :class:`NhatkyHethongRepo` that enforces the
    activity-log payload contract.
    """

    def __init__(self, repo: NhatkyHethongRepo) -> None:
        self._repo = repo

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Mapping[str, Any],
        details: Optional[Mapping[str, Any]] = None,
    ) -> Optional[int]:
        """Append a row to ``NHATKYHETHONG``.

        Args:
            action: Value written into ``HANHDONG`` (e.g. ``SESSION_START``).
            target_type: Value written into ``DOITUONG`` (e.g. ``PHIENCHOI``)
                or ``None`` when the action is not tied to a single record.
            target_id: Value written into ``MADOITUONG`` or ``None``.
            actor: Mapping with ``type``, ``id`` and ``name`` keys describing
                who triggered the event.  ``type`` must be one of
                ``OPERATOR``, ``CUSTOMER`` or ``SYSTEM``; ``id`` may be
                ``None`` for system-triggered events; ``name`` must be a
                non-empty string.
            details: Optional structured payload merged into ``NOIDUNG``.

        Returns:
            The newly inserted ``MANHATKY`` value, or ``None`` if the driver
            did not return one.

        Raises:
            ValueError: when ``action`` is empty or ``actor`` does not satisfy
                the schema described above.
        """
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action must be a non-empty string")

        validated_actor = self._validate_actor(actor)

        payload: dict[str, Any] = {"actor": validated_actor}
        if details is not None:
            if not isinstance(details, Mapping):
                raise ValueError("details must be a mapping when provided")
            # Convert to a plain dict so json.dumps doesn't choke on
            # mapping subclasses with non-serialisable internals.
            payload["details"] = dict(details)
        else:
            payload["details"] = {}

        try:
            noidung = json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                default=_json_default,
            )
        except TypeError as exc:
            raise ValueError(f"payload is not JSON serialisable: {exc}") from exc

        thoigian = datetime.now(timezone.utc)

        return await self._repo.insert(
            hanhdong=action,
            doituong=target_type,
            madoituong=target_id,
            thoigian=thoigian,
            noidung=noidung,
        )

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def _validate_actor(actor: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(actor, Mapping):
            raise ValueError("actor must be a mapping with type/id/name fields")

        missing = [f for f in _REQUIRED_ACTOR_FIELDS if f not in actor]
        if missing:
            raise ValueError(
                f"actor is missing required field(s): {', '.join(missing)}"
            )

        actor_type = actor["type"]
        if not isinstance(actor_type, str) or actor_type not in _ALLOWED_ACTOR_TYPES:
            raise ValueError(
                "actor.type must be one of "
                f"{sorted(_ALLOWED_ACTOR_TYPES)}, got {actor_type!r}"
            )

        actor_id = actor["id"]
        if actor_id is not None and not isinstance(actor_id, int):
            raise ValueError("actor.id must be int or None")
        # SYSTEM actors may have a ``None`` id; OPERATOR/CUSTOMER must have an int.
        if actor_type in ("OPERATOR", "CUSTOMER") and actor_id is None:
            raise ValueError(f"actor.id is required for actor.type={actor_type!r}")

        actor_name = actor["name"]
        if not isinstance(actor_name, str) or not actor_name.strip():
            raise ValueError("actor.name must be a non-empty string")

        return {"type": actor_type, "id": actor_id, "name": actor_name}


def _json_default(value: Any) -> Any:
    """Best-effort JSON encoder for values that ``json.dumps`` cannot handle."""
    if isinstance(value, datetime):
        return value.isoformat()
    # Decimal, UUID, etc. - fall back to str so log writes never fail.
    return str(value)


__all__ = ["LogService"]
