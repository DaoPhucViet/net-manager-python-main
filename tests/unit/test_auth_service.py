"""Unit tests for ``server.app.services.auth_service``.

These tests use lightweight in-memory fakes for ``KhachhangRepo`` and
``MachineTokenRepo`` so the service can be exercised without spinning up a
real database.

Covers:

* :meth:`AuthService.set_password` writes a bcrypt hash that begins with
  ``$2b$NN$`` (cost ≥ 12) and is verifiable with ``bcrypt.checkpw``.
* :meth:`AuthService.verify_customer` returns ``CustomerAuthResult`` for the
  documented success and failure branches.
* :meth:`AuthService.issue_machine_token` produces 64 hex characters of
  plaintext, persists the SHA-256 hash and revokes any prior active token.
* :meth:`AuthService.verify_machine_token` returns the MAMAY only for active
  rows.
* :meth:`AuthService.revoke_machine_token` flips active rows to ``THU HỒI``
  and stamps ``NGAYTHUHOI``.

Requirements: 4.7, 13.1.
"""
from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional

import bcrypt
import pytest

from server.app.repositories.khachhang_repo import Khachhang
from server.app.repositories.machine_token_repo import MachineToken
from server.app.services.auth_service import (
    AuthService,
    BCRYPT_ROUNDS,
    CustomerAuthResult,
    TOKEN_BYTES,
    TOKEN_STATE_ACTIVE,
    TOKEN_STATE_REVOKED,
    hash_token,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


class FakeKhachhangRepo:
    """In-memory stand-in for :class:`KhachhangRepo`."""

    def __init__(self, customers: Optional[List[Khachhang]] = None) -> None:
        self._by_id: Dict[int, Khachhang] = {}
        self._by_username: Dict[str, Khachhang] = {}
        for c in customers or []:
            self._add(c)

    def _add(self, c: Khachhang) -> None:
        self._by_id[c.makhachhang] = c
        if c.tendangnhap is not None:
            self._by_username[c.tendangnhap] = c

    async def get(self, makhachhang: int) -> Optional[Khachhang]:
        return self._by_id.get(makhachhang)

    async def find_by_username(self, username: str) -> Optional[Khachhang]:
        return self._by_username.get(username)

    async def update_password(self, makhachhang: int, password_hash: str) -> int:
        existing = self._by_id.get(makhachhang)
        if existing is None:
            return 0
        # ``Khachhang`` is frozen — replace the row.
        replacement = Khachhang(
            makhachhang=existing.makhachhang,
            hoten=existing.hoten,
            sodienthoai=existing.sodienthoai,
            tendangnhap=existing.tendangnhap,
            matkhau=password_hash,
            sodu=existing.sodu,
            loaikhach=existing.loaikhach,
            trangthai=existing.trangthai,
            ngaytao=existing.ngaytao,
        )
        self._add(replacement)
        return 1


class FakeMachineTokenRepo:
    """In-memory stand-in for :class:`MachineTokenRepo`."""

    def __init__(self) -> None:
        self._rows: List[MachineToken] = []
        self._next_id: int = 1
        self.insert_calls: List[Dict[str, object]] = []
        self.revoke_calls: List[Dict[str, object]] = []

    async def find_by_hash(self, token_hash: str) -> Optional[MachineToken]:
        for row in self._rows:
            if row.token_hash == token_hash:
                return row
        return None

    async def find_active_by_machine(self, mamay: int) -> Optional[MachineToken]:
        for row in self._rows:
            if row.mamay == mamay and row.trangthai == TOKEN_STATE_ACTIVE:
                return row
        return None

    async def insert(
        self,
        mamay: int,
        token_hash: str,
        ngaytao: datetime,
        trangthai: str = TOKEN_STATE_ACTIVE,
    ) -> int:
        new_id = self._next_id
        self._next_id += 1
        token = MachineToken(
            matoken=new_id,
            mamay=mamay,
            token_hash=token_hash,
            trangthai=trangthai,
            ngaytao=ngaytao,
            ngaythuhoi=None,
        )
        self._rows.append(token)
        self.insert_calls.append(
            {"mamay": mamay, "token_hash": token_hash, "trangthai": trangthai}
        )
        return new_id

    async def revoke(self, mamay: int, ngaythuhoi: datetime) -> int:
        affected = 0
        for idx, row in enumerate(self._rows):
            if row.mamay == mamay and row.trangthai == TOKEN_STATE_ACTIVE:
                self._rows[idx] = MachineToken(
                    matoken=row.matoken,
                    mamay=row.mamay,
                    token_hash=row.token_hash,
                    trangthai=TOKEN_STATE_REVOKED,
                    ngaytao=row.ngaytao,
                    ngaythuhoi=ngaythuhoi,
                )
                affected += 1
        self.revoke_calls.append({"mamay": mamay, "ngaythuhoi": ngaythuhoi})
        return affected

    # Helpers used by tests ------------------------------------------------

    def all_rows(self) -> List[MachineToken]:
        return list(self._rows)


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def _make_customer(
    *,
    makhachhang: int = 1,
    tendangnhap: str = "alice",
    matkhau: Optional[str] = None,
    hoten: str = "Nguyen Van A",
    sodu: Decimal = Decimal("100000.00"),
    trangthai: str = "HOẠT ĐỘNG",
) -> Khachhang:
    return Khachhang(
        makhachhang=makhachhang,
        hoten=hoten,
        sodienthoai="0900000000",
        tendangnhap=tendangnhap,
        matkhau=matkhau,
        sodu=sodu,
        loaikhach="THƯỜNG",
        trangthai=trangthai,
        ngaytao=datetime(2026, 1, 1, 9, 0, 0),
    )


def _bcrypt_of(plain: str, *, rounds: int = BCRYPT_ROUNDS) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=rounds)).decode("ascii")


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# set_password
# ---------------------------------------------------------------------------


class TestSetPassword:
    def test_stores_bcrypt_hash_with_required_cost(self) -> None:
        customer = _make_customer(matkhau=None)
        khachhang = FakeKhachhangRepo([customer])
        service = AuthService(khachhang, FakeMachineTokenRepo())

        _run(service.set_password(customer.makhachhang, "s3cret!"))

        stored = _run(khachhang.get(customer.makhachhang)).matkhau
        assert stored is not None
        assert re.match(r"^\$2b\$(\d{2})\$", stored), stored
        cost = int(re.match(r"^\$2b\$(\d{2})\$", stored).group(1))
        assert cost >= 12
        # The password must be verifiable but never equal to the plaintext.
        assert stored != "s3cret!"
        assert bcrypt.checkpw(b"s3cret!", stored.encode("ascii"))

    def test_rejects_empty_password(self) -> None:
        customer = _make_customer()
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        with pytest.raises(ValueError):
            _run(service.set_password(customer.makhachhang, ""))

    def test_rejects_non_string_password(self) -> None:
        customer = _make_customer()
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        with pytest.raises((TypeError, ValueError)):
            _run(service.set_password(customer.makhachhang, 1234))  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# verify_customer
# ---------------------------------------------------------------------------


class TestVerifyCustomer:
    def test_success_returns_customer_fields(self) -> None:
        plain = "correct horse"
        customer = _make_customer(
            makhachhang=42,
            tendangnhap="alice",
            matkhau=_bcrypt_of(plain),
            hoten="Alice",
            sodu=Decimal("12345.50"),
        )
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        result = _run(service.verify_customer("alice", plain))

        assert isinstance(result, CustomerAuthResult)
        assert result.ok is True
        assert result.makhachhang == 42
        assert result.hoten == "Alice"
        assert result.sodu == Decimal("12345.50")
        assert result.reason is None

    def test_unknown_username_returns_user_not_found(self) -> None:
        service = AuthService(FakeKhachhangRepo([]), FakeMachineTokenRepo())

        result = _run(service.verify_customer("ghost", "whatever"))

        assert result.ok is False
        assert result.makhachhang is None
        assert result.hoten is None
        assert result.sodu is None
        assert result.reason == "USER_NOT_FOUND"

    def test_wrong_password_returns_invalid_password(self) -> None:
        customer = _make_customer(matkhau=_bcrypt_of("right"))
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        result = _run(service.verify_customer("alice", "wrong"))

        assert result.ok is False
        assert result.reason == "INVALID_PASSWORD"

    def test_locked_account_returns_account_locked(self) -> None:
        customer = _make_customer(matkhau=_bcrypt_of("ok"), trangthai="KHÓA")
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        result = _run(service.verify_customer("alice", "ok"))

        assert result.ok is False
        assert result.reason == "ACCOUNT_LOCKED"

    def test_legacy_plaintext_password_is_rejected(self) -> None:
        # MATKHAU not formatted as a bcrypt hash must never authenticate.
        customer = _make_customer(matkhau="plaintext")
        service = AuthService(FakeKhachhangRepo([customer]), FakeMachineTokenRepo())

        result = _run(service.verify_customer("alice", "plaintext"))

        assert result.ok is False
        assert result.reason == "INVALID_PASSWORD"

    def test_empty_username_or_password_returns_validation_reason(self) -> None:
        service = AuthService(FakeKhachhangRepo([]), FakeMachineTokenRepo())

        empty_username = _run(service.verify_customer("", "x"))
        empty_password = _run(service.verify_customer("alice", ""))

        assert empty_username.ok is False
        assert empty_username.reason == "MISSING_USERNAME"
        assert empty_password.ok is False
        assert empty_password.reason == "MISSING_PASSWORD"


# ---------------------------------------------------------------------------
# issue_machine_token
# ---------------------------------------------------------------------------


class TestIssueMachineToken:
    def test_returns_64_hex_chars_and_persists_sha256(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)

        plaintext = _run(service.issue_machine_token(7))

        assert isinstance(plaintext, str)
        assert len(plaintext) == TOKEN_BYTES * 2
        assert re.fullmatch(r"[0-9a-f]+", plaintext)

        rows = [r for r in repo.all_rows() if r.trangthai == TOKEN_STATE_ACTIVE]
        assert len(rows) == 1
        active = rows[0]
        assert active.mamay == 7
        # Persisted hash equals SHA-256 of the plaintext.
        assert active.token_hash == hashlib.sha256(plaintext.encode("utf-8")).hexdigest()
        # Plaintext must NOT be persisted.
        assert active.token_hash != plaintext

    def test_subsequent_issue_revokes_previous_token(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)

        first = _run(service.issue_machine_token(7))
        second = _run(service.issue_machine_token(7))

        assert first != second
        active = [r for r in repo.all_rows() if r.trangthai == TOKEN_STATE_ACTIVE]
        revoked = [r for r in repo.all_rows() if r.trangthai == TOKEN_STATE_REVOKED]
        assert len(active) == 1
        assert len(revoked) == 1
        assert active[0].token_hash == hash_token(second)
        assert revoked[0].token_hash == hash_token(first)
        assert revoked[0].ngaythuhoi is not None

    def test_distinct_calls_produce_distinct_tokens(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)

        tokens = {_run(service.issue_machine_token(i)) for i in range(1, 6)}

        assert len(tokens) == 5


# ---------------------------------------------------------------------------
# verify_machine_token
# ---------------------------------------------------------------------------


class TestVerifyMachineToken:
    def test_active_token_returns_mamay(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)
        plaintext = _run(service.issue_machine_token(11))

        result = _run(service.verify_machine_token(plaintext))

        assert result == 11

    def test_revoked_token_returns_none(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)
        plaintext = _run(service.issue_machine_token(11))
        _run(service.revoke_machine_token(11))

        assert _run(service.verify_machine_token(plaintext)) is None

    def test_unknown_token_returns_none(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)

        assert _run(service.verify_machine_token("a" * 64)) is None

    def test_empty_or_none_token_returns_none(self) -> None:
        service = AuthService(FakeKhachhangRepo(), FakeMachineTokenRepo())

        assert _run(service.verify_machine_token(None)) is None
        assert _run(service.verify_machine_token("")) is None


# ---------------------------------------------------------------------------
# revoke_machine_token
# ---------------------------------------------------------------------------


class TestRevokeMachineToken:
    def test_flips_active_rows_to_revoked_and_stamps_ngaythuhoi(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)
        _run(service.issue_machine_token(3))

        _run(service.revoke_machine_token(3))

        rows = repo.all_rows()
        assert all(r.trangthai == TOKEN_STATE_REVOKED for r in rows)
        # Every revoked row carries a NGAYTHUHOI timestamp.
        assert all(r.ngaythuhoi is not None for r in rows)

    def test_revoking_unknown_machine_is_a_no_op(self) -> None:
        repo = FakeMachineTokenRepo()
        service = AuthService(FakeKhachhangRepo(), repo)

        # Should not raise even when no rows match.
        _run(service.revoke_machine_token(999))
        assert repo.all_rows() == []
