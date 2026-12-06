"""``ConfigurationPage`` widget for the Server_Dashboard.

This module implements task 13.13 of the Game Cafe System Revamp spec.

The Configuration page lets operators audit every value the running server
and the connected clients are reading from their environment. Each row
shows three cells:

* **Source**       — ``ServerConfig`` or ``ClientConfig``.
* **Key**          — the dataclass field name (e.g. ``db_dsn``, ``rt_host``).
* **Value**        — the resolved value, **masked** when the key is a secret.

Secret keys are masked through :func:`server.config.settings.mask`, which
keeps only the trailing four characters visible (Requirement 12.3). The
list of masked keys is centralised in :data:`SECRET_FIELDS` so it can be
exercised by the unit tests without booting Qt.

The widget itself is a thin :class:`QWidget` wrapping a non-editable
:class:`QTableWidget`. The pure helpers :func:`iter_config_rows` and
:func:`format_value` are exposed at module scope so tests can validate
the masking and ordering behaviour without instantiating Qt at all.

Requirements: 12.3
"""
from __future__ import annotations

import dataclasses
from typing import Any, Iterable, Iterator, Optional, Tuple

# ``mask`` is the single source of truth for secret redaction. We import it
# from ``server.config.settings`` so any future change to the masking rule
# is applied uniformly across the dashboard and the audit logging.
from server.config.settings import ClientConfig, ServerConfig, mask

# ---------------------------------------------------------------------------
# Pure helpers — no Qt dependency.
# ---------------------------------------------------------------------------

#: Field names whose value MUST be masked before being displayed.
#:
#: ``db_dsn`` lives on :class:`ServerConfig` and may contain a SQL Server
#: password embedded in the connection string. ``openai_api_key`` also lives
#: on :class:`ServerConfig`. ``ClientConfig`` does not currently expose any
#: secret field — but adding any future field name to this set is enough to
#: redact it on the page.
SECRET_FIELDS: frozenset = frozenset({"db_dsn", "openai_api_key"})

#: Display label used in the first column of the table for each source.
SERVER_SOURCE_LABEL = "ServerConfig"
CLIENT_SOURCE_LABEL = "ClientConfig"


def is_secret_field(field_name: str) -> bool:
    """Return ``True`` when ``field_name`` is a secret to be masked."""
    return field_name in SECRET_FIELDS


def format_value(field_name: str, value: Any) -> str:
    """Render a config value as a string, masking it when secret.

    ``None`` values are rendered as an empty string so the table never
    displays the literal text ``"None"``. Non-string values are converted
    via :func:`str` before any masking is applied.
    """
    if value is None:
        text = ""
    else:
        text = str(value)

    if is_secret_field(field_name):
        return mask(text)
    return text


def iter_config_rows(
    server_config: ServerConfig,
    client_config: ClientConfig,
) -> Iterator[Tuple[str, str, str]]:
    """Yield ``(source, key, displayed_value)`` rows for every dataclass field.

    Iteration order is:

    1. Every field declared on :class:`ServerConfig`, in declaration order.
    2. Every field declared on :class:`ClientConfig`, in declaration order.

    The function uses :func:`dataclasses.fields` so any field added to either
    dataclass is automatically rendered without changing this code.
    """
    for source_label, instance in (
        (SERVER_SOURCE_LABEL, server_config),
        (CLIENT_SOURCE_LABEL, client_config),
    ):
        for field in dataclasses.fields(instance):
            value = getattr(instance, field.name)
            yield source_label, field.name, format_value(field.name, value)


# ---------------------------------------------------------------------------
# Qt widget — imported lazily so the pure helpers can be unit-tested without
# PyQt5 being installed.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QHeaderView,
        QLabel,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - environments without PyQt5.
    _QT_AVAILABLE = False


if _QT_AVAILABLE:

    class ConfigurationPage(QWidget):
        """Dashboard page that lists every key from ServerConfig + ClientConfig.

        Parameters
        ----------
        server_config:
            The current :class:`ServerConfig` instance the dashboard is
            running against.
        client_config:
            The current :class:`ClientConfig` mirror used to inform clients.
        parent:
            Optional Qt parent widget.

        Notes
        -----
        The widget is read-only. Operators are expected to edit the
        underlying ``.env`` file and restart the dashboard; the page simply
        reflects what the running process has loaded.
        """

        OBJECT_NAME = "ConfigurationPage"
        TABLE_OBJECT_NAME = "ConfigurationTable"

        # Column indices used by the table. Centralised so the unit tests
        # and any future logic stay in sync with the QSS / accessibility
        # tooling.
        COL_SOURCE = 0
        COL_KEY = 1
        COL_VALUE = 2
        COLUMN_HEADERS = ("Source", "Key", "Value")

        def __init__(
            self,
            server_config: ServerConfig,
            client_config: ClientConfig,
            parent: Optional["QWidget"] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)

            self._server_config = server_config
            self._client_config = client_config

            layout = QVBoxLayout(self)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(12)

            # Heading keeps operators oriented; the dashboard sidebar already
            # links here, so a short title is enough.
            self._title_label = QLabel("Configuration", self)
            self._title_label.setObjectName("ConfigurationPageTitle")
            title_font = self._title_label.font()
            title_font.setBold(True)
            title_font.setPointSize(title_font.pointSize() + 4)
            self._title_label.setFont(title_font)
            layout.addWidget(self._title_label)

            # Hint reminds operators that secrets are masked on purpose.
            self._hint_label = QLabel(
                "Secret values are masked except for the last 4 characters.",
                self,
            )
            self._hint_label.setObjectName("ConfigurationPageHint")
            self._hint_label.setWordWrap(True)
            layout.addWidget(self._hint_label)

            # The table is the heart of the page.
            self._table = QTableWidget(self)
            self._table.setObjectName(self.TABLE_OBJECT_NAME)
            self._table.setColumnCount(len(self.COLUMN_HEADERS))
            self._table.setHorizontalHeaderLabels(self.COLUMN_HEADERS)
            self._table.verticalHeader().setVisible(False)
            self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self._table.setSelectionMode(QAbstractItemView.SingleSelection)
            self._table.setAlternatingRowColors(True)

            header = self._table.horizontalHeader()
            header.setSectionResizeMode(self.COL_SOURCE, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(self.COL_KEY, QHeaderView.ResizeToContents)
            header.setSectionResizeMode(self.COL_VALUE, QHeaderView.Stretch)

            layout.addWidget(self._table)

            self._populate()

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        def refresh(
            self,
            server_config: Optional[ServerConfig] = None,
            client_config: Optional[ClientConfig] = None,
        ) -> None:
            """Re-render the table from the current (or replacement) configs.

            Either argument may be omitted to keep the existing reference.
            """
            if server_config is not None:
                self._server_config = server_config
            if client_config is not None:
                self._client_config = client_config
            self._populate()

        @property
        def server_config(self) -> ServerConfig:
            return self._server_config

        @property
        def client_config(self) -> ClientConfig:
            return self._client_config

        def row_count(self) -> int:
            """Number of rows currently rendered in the table."""
            return self._table.rowCount()

        def displayed_rows(self) -> Iterable[Tuple[str, str, str]]:
            """Yield the ``(source, key, value)`` text of each rendered row.

            Used by the unit tests to assert the masking and the source-key
            ordering without poking at private Qt state.
            """
            for row in range(self._table.rowCount()):
                yield (
                    self._cell_text(row, self.COL_SOURCE),
                    self._cell_text(row, self.COL_KEY),
                    self._cell_text(row, self.COL_VALUE),
                )

        # ------------------------------------------------------------------
        # Internal helpers
        # ------------------------------------------------------------------

        def _populate(self) -> None:
            """Materialise the table from :func:`iter_config_rows`."""
            rows = list(iter_config_rows(self._server_config, self._client_config))

            # Re-create the body rather than mutating in-place — this keeps
            # any selection state from leaking across refreshes.
            self._table.clearContents()
            self._table.setRowCount(len(rows))

            for index, (source, key, value) in enumerate(rows):
                self._set_cell(index, self.COL_SOURCE, source)
                self._set_cell(index, self.COL_KEY, key)
                # The value cell is the only place a secret could leak;
                # ``format_value`` (called inside ``iter_config_rows``)
                # already returns the masked text. Mark it as monospace via
                # the object name so the QSS theme can style it distinctly.
                self._set_cell(index, self.COL_VALUE, value, monospace=True)

        def _set_cell(
            self,
            row: int,
            col: int,
            text: str,
            *,
            monospace: bool = False,
        ) -> None:
            item = QTableWidgetItem(text)
            # Read-only — defence in depth even though edit triggers are off.
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            if monospace:
                item.setData(Qt.UserRole, "monospace")
            self._table.setItem(row, col, item)

        def _cell_text(self, row: int, col: int) -> str:
            item = self._table.item(row, col)
            return "" if item is None else item.text()

else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class ConfigurationPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure helpers :func:`iter_config_rows`, :func:`format_value` and
        :func:`is_secret_field` remain importable so unit tests that do not
        need a Qt event loop continue to work.
        """

        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(
                "ConfigurationPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = [
    "CLIENT_SOURCE_LABEL",
    "ConfigurationPage",
    "SECRET_FIELDS",
    "SERVER_SOURCE_LABEL",
    "format_value",
    "is_secret_field",
    "iter_config_rows",
]
