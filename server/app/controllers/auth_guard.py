"""Dashboard navigation guard.

Pure function module consumed by every management page controller before
rendering. The guard answers a single question: *should the requested page be
rendered for the supplied auth_state?* It does not perform any I/O, it does not
log, it does not redirect — those concerns belong to the caller.

Usage:

    from server.app.controllers.auth_guard import guard

    if guard(page="machines", auth_state=session.auth) == "authenticated":
        render_machines_page()
    else:
        redirect_to_login(next_page="machines")

Authentication policy (Requirement 13.5):

* ``auth_state`` is considered to represent a valid operator session iff it is
  truthy AND exposes a non-empty operator identifier under one of the
  conventional attribute / key names (``operator_id``, ``id``, ``MANV``,
  ``ma_nhan_vien``).
* Any other shape — ``None``, an empty dict / dataclass, a session whose
  operator identifier is ``None``, an empty string, or zero — is rejected as
  ``"unauthenticated"``.

The ``page`` argument is currently informational. It exists so that future
revisions of this guard can route to a page-specific login redirect (e.g.
``/login?next=customers``) or apply per-page role checks without changing the
call sites that already pass the page identifier today.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Literal

GuardResult = Literal["authenticated", "unauthenticated"]

# Attribute / key names that may carry the operator identifier in an auth_state
# value. Ordered from most specific to most generic so that domain-specific
# fields win over an ambiguous ``id`` collision.
_OPERATOR_ID_FIELDS: tuple[str, ...] = (
    "operator_id",
    "MANV",
    "ma_nhan_vien",
    "id",
)


def _extract_operator_id(auth_state: Any) -> Any:
    """Return the operator identifier carried by *auth_state*, or ``None``.

    Supports three shapes:

    * mapping-like (``dict`` and any object exposing ``__getitem__`` plus
      ``__contains__``)
    * dataclass instances
    * arbitrary objects exposing the identifier as a regular attribute
    """

    # Mapping-like access (dict, MappingProxyType, ...).
    # Try every recognised id field and return the first non-empty value
    # so that secondary fields (e.g. MANV) still authenticate when the
    # primary field (operator_id) happens to be present but None / empty.
    if isinstance(auth_state, dict):
        for field in _OPERATOR_ID_FIELDS:
            if field in auth_state:
                value = auth_state[field]
                if _is_non_empty_operator_id(value):
                    return value
        return None

    # Dataclass instance — read declared fields only to avoid picking up
    # unrelated attributes that might happen to share a name.
    if dataclasses.is_dataclass(auth_state) and not isinstance(auth_state, type):
        declared = {f.name for f in dataclasses.fields(auth_state)}
        for field in _OPERATOR_ID_FIELDS:
            if field in declared:
                value = getattr(auth_state, field)
                if _is_non_empty_operator_id(value):
                    return value
        return None

    # Generic object — fall back to attribute access.
    for field in _OPERATOR_ID_FIELDS:
        value = getattr(auth_state, field, None)
        if _is_non_empty_operator_id(value):
            return value
    return None


def _is_non_empty_operator_id(value: Any) -> bool:
    """A non-empty operator id is any value that is truthy after normalisation.

    * ``None`` → empty
    * ``""`` / whitespace-only string → empty
    * ``0`` (int) → empty (operator ids are 1-based in QLQG)
    * any other truthy value → non-empty
    """

    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, bool):
        # ``bool`` is a subclass of ``int`` — reject it explicitly so a stray
        # ``True`` cannot masquerade as an operator id.
        return False
    if isinstance(value, int):
        return value != 0
    return bool(value)


def guard(page: str, auth_state: Any) -> GuardResult:
    """Return ``"authenticated"`` iff *auth_state* carries a valid operator session.

    Parameters
    ----------
    page:
        Identifier of the management page being requested. Currently
        informational — see module docstring for the planned use.
    auth_state:
        The current auth context. May be ``None``, a ``dict``, a dataclass
        instance, or any object exposing one of the recognised operator id
        fields as an attribute.

    Returns
    -------
    ``"authenticated"`` when *auth_state* is truthy and exposes a non-empty
    operator id; ``"unauthenticated"`` otherwise.
    """

    # ``page`` is intentionally not validated here — every management page
    # controller is expected to call this guard, and rejecting unknown page
    # identifiers would couple the guard to the dashboard's page registry.
    del page

    if not auth_state:
        return "unauthenticated"

    operator_id = _extract_operator_id(auth_state)
    if _is_non_empty_operator_id(operator_id):
        return "authenticated"
    return "unauthenticated"


__all__ = ["guard", "GuardResult"]
