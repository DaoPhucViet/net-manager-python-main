"""Unit tests for ``server.app.views.configuration_page``.

Two layers of coverage:

1. **Pure helper tests** for :func:`iter_config_rows`, :func:`format_value`
   and :func:`is_secret_field` — these run without Qt so they execute in
   any environment.
2. **Widget smoke tests** for :class:`ConfigurationPage` — guarded by
   ``pytest.importorskip("PyQt5")`` and the offscreen Qt platform plugin
   so they run on headless CI.

The module is loaded by file path to bypass ``server/app/views/__init__.py``
which currently imports the legacy ``main_window`` module that drags in
PyQt6. The same trick is used by ``tests/unit/test_machine_card.py`` and
``tests/unit/test_build_theme.py``.

Validates: Requirements 12.3
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = (
    _PROJECT_ROOT / "server" / "app" / "views" / "configuration_page.py"
)


def _load_configuration_page_module():
    """Load ``configuration_page`` by file path, bypassing the package init."""
    if str(_PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(_PROJECT_ROOT))

    spec = importlib.util.spec_from_file_location(
        "configuration_page", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


configuration_page = _load_configuration_page_module()
iter_config_rows = configuration_page.iter_config_rows
format_value = configuration_page.format_value
is_secret_field = configuration_page.is_secret_field
SECRET_FIELDS = configuration_page.SECRET_FIELDS
SERVER_SOURCE_LABEL = configuration_page.SERVER_SOURCE_LABEL
CLIENT_SOURCE_LABEL = configuration_page.CLIENT_SOURCE_LABEL


# ---------------------------------------------------------------------------
# Reusable factories — build deterministic config instances regardless of
# whatever .env happens to be on disk on the test runner.
# ---------------------------------------------------------------------------

from server.config.settings import ClientConfig, ServerConfig, mask  # noqa: E402


def _make_server_config(
    *,
    db_dsn: str = "DRIVER=ODBC;SERVER=db;PWD=topsecret123",
    rt_host: str = "127.0.0.1",
    rt_port: int = 9999,
    openai_api_key: str = "sk-abcdef0123456789ABCD",
    ai_summary_enabled: bool = False,
) -> ServerConfig:
    return ServerConfig(
        db_dsn=db_dsn,
        rt_host=rt_host,
        rt_port=rt_port,
        openai_api_key=openai_api_key,
        ai_summary_enabled=ai_summary_enabled,
    )


def _make_client_config(
    *,
    rt_host: str = "26.139.136.59",
    rt_port: int = 9999,
    machine_token_path: str = "C:/cafe/machine_token.txt",
) -> ClientConfig:
    return ClientConfig(
        rt_host=rt_host,
        rt_port=rt_port,
        machine_token_path=machine_token_path,
    )


# ===========================================================================
# Pure helper tests — no Qt required.
# ===========================================================================


class TestSecretFields:
    """The set of masked fields matches the design document (Req 12.3)."""

    def test_known_secrets_are_listed(self) -> None:
        assert "db_dsn" in SECRET_FIELDS
        assert "openai_api_key" in SECRET_FIELDS

    def test_non_secret_fields_are_not_listed(self) -> None:
        assert "rt_host" not in SECRET_FIELDS
        assert "rt_port" not in SECRET_FIELDS
        assert "ai_summary_enabled" not in SECRET_FIELDS
        assert "machine_token_path" not in SECRET_FIELDS

    def test_is_secret_field_helper_matches_set(self) -> None:
        for name in SECRET_FIELDS:
            assert is_secret_field(name) is True
        for name in ("rt_host", "rt_port", "ai_summary_enabled", "unknown"):
            assert is_secret_field(name) is False


class TestFormatValue:
    """``format_value`` masks secrets and renders ``None`` as empty."""

    def test_non_secret_value_passes_through(self) -> None:
        assert format_value("rt_host", "127.0.0.1") == "127.0.0.1"
        assert format_value("rt_port", 9999) == "9999"
        assert format_value("ai_summary_enabled", False) == "False"

    def test_secret_value_is_masked_to_last_four(self) -> None:
        secret = "sk-abcdef0123456789ABCD"
        masked = format_value("openai_api_key", secret)

        # The mask helper keeps only the last four characters visible.
        assert masked.endswith(secret[-4:])
        # Every other character must be redacted.
        assert masked == mask(secret)
        # No portion of the original secret leaks into the output.
        assert secret[:-4] not in masked

    def test_secret_db_dsn_is_masked(self) -> None:
        dsn = "DRIVER=ODBC;SERVER=db;PWD=topsecret123"
        masked = format_value("db_dsn", dsn)

        assert masked == mask(dsn)
        assert masked.endswith(dsn[-4:])
        # The plaintext password substring must not appear in the output.
        assert "topsecret" not in masked

    def test_none_value_renders_empty_string(self) -> None:
        assert format_value("rt_host", None) == ""
        # ``None`` for a secret key still goes through ``mask`` which returns
        # an empty string for empty input.
        assert format_value("openai_api_key", None) == ""

    def test_short_secret_is_fully_redacted(self) -> None:
        # ``mask`` redacts every character when the secret is shorter than 4.
        assert format_value("openai_api_key", "abc") == "***"


class TestIterConfigRows:
    """``iter_config_rows`` enumerates every dataclass field in order."""

    def test_yields_every_server_field_then_every_client_field(self) -> None:
        sc = _make_server_config()
        cc = _make_client_config()

        rows = list(iter_config_rows(sc, cc))

        server_field_names = [f.name for f in dataclasses.fields(ServerConfig)]
        client_field_names = [f.name for f in dataclasses.fields(ClientConfig)]

        assert len(rows) == len(server_field_names) + len(client_field_names)

        # Server rows come first and preserve declaration order.
        for index, name in enumerate(server_field_names):
            source, key, _value = rows[index]
            assert source == SERVER_SOURCE_LABEL
            assert key == name

        # Client rows come second and preserve declaration order.
        for offset, name in enumerate(client_field_names):
            source, key, _value = rows[len(server_field_names) + offset]
            assert source == CLIENT_SOURCE_LABEL
            assert key == name

    def test_secret_values_are_masked_in_output(self) -> None:
        sc = _make_server_config(
            db_dsn="DRIVER=ODBC;SERVER=db;PWD=topsecret123",
            openai_api_key="sk-abcdef0123456789ABCD",
        )
        cc = _make_client_config()

        rows = dict(((source, key), value) for source, key, value in iter_config_rows(sc, cc))

        masked_dsn = rows[(SERVER_SOURCE_LABEL, "db_dsn")]
        masked_key = rows[(SERVER_SOURCE_LABEL, "openai_api_key")]

        assert masked_dsn == mask("DRIVER=ODBC;SERVER=db;PWD=topsecret123")
        assert masked_key == mask("sk-abcdef0123456789ABCD")

        # Non-secret fields must NOT be masked.
        assert rows[(SERVER_SOURCE_LABEL, "rt_host")] == "127.0.0.1"
        assert rows[(SERVER_SOURCE_LABEL, "rt_port")] == "9999"
        assert rows[(CLIENT_SOURCE_LABEL, "machine_token_path")] == "C:/cafe/machine_token.txt"

    def test_no_secret_value_leaks_in_clear_text(self) -> None:
        # Any character of the secret prefix appearing in any row would be a
        # leak. The trailing 4 characters are intentionally visible.
        secret_dsn = "DRIVER=ODBC;SERVER=db;PWD=topsecret123"
        secret_key = "sk-abcdef0123456789EFGH"
        sc = _make_server_config(db_dsn=secret_dsn, openai_api_key=secret_key)
        cc = _make_client_config()

        all_values = "\n".join(value for _src, _key, value in iter_config_rows(sc, cc))

        # The first portion of each secret must not appear anywhere.
        assert secret_dsn[:-4] not in all_values
        assert secret_key[:-4] not in all_values
        # The last four characters of each secret are allowed to appear.
        assert secret_dsn[-4:] in all_values
        assert secret_key[-4:] in all_values


# ===========================================================================
# Widget smoke tests — guarded by PyQt5 availability.
# ===========================================================================

# Use the offscreen platform so the widget tests run on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every smoke test in this module."""
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app


class TestConfigurationPageWidget:
    """Smoke tests for :class:`configuration_page.ConfigurationPage`."""

    def test_page_renders_one_row_per_dataclass_field(self, qapp) -> None:
        sc = _make_server_config()
        cc = _make_client_config()

        page = configuration_page.ConfigurationPage(sc, cc)

        expected_count = len(dataclasses.fields(ServerConfig)) + len(
            dataclasses.fields(ClientConfig)
        )
        assert page.row_count() == expected_count

    def test_secrets_are_masked_in_rendered_table(self, qapp) -> None:
        secret_dsn = "DRIVER=ODBC;SERVER=db;PWD=topsecret123"
        secret_key = "sk-0123456789abcdefABCD"
        sc = _make_server_config(db_dsn=secret_dsn, openai_api_key=secret_key)
        cc = _make_client_config()

        page = configuration_page.ConfigurationPage(sc, cc)

        rendered = list(page.displayed_rows())
        # Build a lookup keyed on (source, key) for direct assertions.
        by_key = {(source, key): value for source, key, value in rendered}

        assert by_key[(SERVER_SOURCE_LABEL, "db_dsn")] == mask(secret_dsn)
        assert by_key[(SERVER_SOURCE_LABEL, "openai_api_key")] == mask(secret_key)
        # The trailing four characters remain visible in the rendered cell.
        assert by_key[(SERVER_SOURCE_LABEL, "db_dsn")].endswith(secret_dsn[-4:])
        assert by_key[(SERVER_SOURCE_LABEL, "openai_api_key")].endswith(secret_key[-4:])

        # Non-secret fields are visible verbatim.
        assert by_key[(SERVER_SOURCE_LABEL, "rt_host")] == "127.0.0.1"
        assert by_key[(SERVER_SOURCE_LABEL, "rt_port")] == "9999"
        assert by_key[(CLIENT_SOURCE_LABEL, "machine_token_path")] == "C:/cafe/machine_token.txt"

    def test_table_is_read_only(self, qapp) -> None:
        QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
        page = configuration_page.ConfigurationPage(
            _make_server_config(), _make_client_config()
        )

        table = page._table
        assert table.editTriggers() == QtWidgets.QAbstractItemView.NoEditTriggers
        # Defence in depth — the per-cell flag must also clear ItemIsEditable.
        Qt = pytest.importorskip("PyQt5.QtCore").Qt
        for row in range(table.rowCount()):
            for col in range(table.columnCount()):
                item = table.item(row, col)
                assert item is not None
                assert not (item.flags() & Qt.ItemIsEditable)

    def test_object_name_matches_qss_selector(self, qapp) -> None:
        page = configuration_page.ConfigurationPage(
            _make_server_config(), _make_client_config()
        )
        assert page.objectName() == configuration_page.ConfigurationPage.OBJECT_NAME
        assert page._table.objectName() == configuration_page.ConfigurationPage.TABLE_OBJECT_NAME

    def test_refresh_swaps_in_new_configs(self, qapp) -> None:
        page = configuration_page.ConfigurationPage(
            _make_server_config(rt_host="10.0.0.1"),
            _make_client_config(rt_host="10.0.0.1"),
        )
        rows_before = dict(
            ((source, key), value) for source, key, value in page.displayed_rows()
        )
        assert rows_before[(SERVER_SOURCE_LABEL, "rt_host")] == "10.0.0.1"

        page.refresh(
            server_config=_make_server_config(rt_host="192.168.1.10"),
            client_config=_make_client_config(rt_host="192.168.1.10"),
        )

        rows_after = dict(
            ((source, key), value) for source, key, value in page.displayed_rows()
        )
        assert rows_after[(SERVER_SOURCE_LABEL, "rt_host")] == "192.168.1.10"
        assert rows_after[(CLIENT_SOURCE_LABEL, "rt_host")] == "192.168.1.10"

    def test_column_headers_match_specification(self, qapp) -> None:
        page = configuration_page.ConfigurationPage(
            _make_server_config(), _make_client_config()
        )
        headers = [
            page._table.horizontalHeaderItem(col).text()
            for col in range(page._table.columnCount())
        ]
        assert headers == list(
            configuration_page.ConfigurationPage.COLUMN_HEADERS
        )
