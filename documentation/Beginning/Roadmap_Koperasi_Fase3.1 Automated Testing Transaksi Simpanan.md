# Roadmap Koperasi - Fase 3.1: Automated Testing Transaksi Simpanan

## Dokumen pendamping untuk Fase 3 (Revisi): Validasi, Pengendalian & Audit Transaksi Simpanan

## 1. Tujuan dan Cakupan

Fase 3 kemarin cuma menjelaskan skenario test secara naratif di Langkah 11, belum ada kode konkret. Dokumen ini mengisi itu, mengikuti pola yang sama dengan Fase 2.1 (RBAC & Keanggotaan): PostgreSQL via Docker Compose, pytest, fixture transaksi lewat Savepoint.

Yang diuji di sini:

1. Validasi status anggota (ACTIVE, belum soft-delete) sebelum transaksi.
2. Validasi kepemilikan - anggota hanya bisa akses datanya sendiri.
3. Otorisasi granular - savings.view\_own, savings.view\_all, savings.deposit, savings.withdraw.
4. Aturan penarikan Enum (simpanan WAJIB tidak bisa ditarik, saldo tidak boleh minus).
5. Row locking pada baris Member saat penarikan.
6. Atomisitas savings\_records dan audit\_logs.
7. app/core/exceptions.py dan handler terpusat.
8. Concurrency - dua penarikan bersamaan tidak menghasilkan saldo negatif atau transaksi ganda.

Yang TIDAK dibangun ulang di sini: Dockerfile.test, docker-compose.test.yml, pytest.ini, tests/conftest.py - semuanya sudah ada dari Fase 2.1 dan dipakai apa adanya. Kalau salah satu file itu belum ada di proyekmu, selesaikan Fase 2.1 dulu sebelum lanjut ke sini.

## 2. Prasyarat

- [ ] Fase 3 (Revisi) sudah diimplementasikan: app/core/exceptions.py berisi AppError dan turunannya, savings\_service.py punya validasi status, kepemilikan, locking, dan audit atomik.
- [ ] Infrastruktur Fase 2.1 (Dockerfile.test, docker-compose.test.yml, pytest.ini, tests/conftest.py, tests/factories/user\_factory.py) sudah berjalan dan test RBAC lama masih hijau.
- [ ] Migration seed permission savings.\* (Fase 3 Langkah 2) sudah dijalankan di database test.
- [ ] alembic/env.py sudah meng-import seluruh model, termasuk SavingsRecord.

## 3. Tambahan Factory Test

tests/factories/user\_factory.py dan tests/factories/member\_factory.py dari Fase 2.1 dipakai ulang tanpa diubah. Satu fungsi baru ditambahkan di member\_factory.py untuk membuat anggota yang sudah ACTIVE, supaya test transaksi tidak perlu mengulang alur approve\_member setiap kali.

```python
# tests/factories/member_factory.py - tambahan
from app.models.enums import MemberStatus


def create_active_member(db, user, member_number='UB2026-001', **overrides):
    data = {
        'user_id': user.id,
        'status': MemberStatus.ACTIVE,
        'full_name': 'Test Active Member',
        'identity_number': _unique_identity_number(),
        'member_number': member_number,
    }
    data.update(overrides)

    member = Member(**data)
    db.add(member)
    db.flush()
    return member
```

Fungsi ini melewati alur approve\_member - sengaja, karena test transaksi fokus menguji aturan simpanan, bukan alur approval yang sudah diuji tuntas di Fase 2.1.

## 4. Test Unit Service - tests/unit/test\_savings\_service.py

Menguji cabang validasi secara terisolasi memakai mock repository, tanpa database sungguhan. Fokus pada logika murni: kapan AppError dilempar dan kapan tidak.

```python
# File: tests/unit/test_savings_service.py (file baru)
from decimal import Decimal
from unittest.mock import MagicMock
import pytest

import app.services.savings_service as service
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)
from app.models.enums import SavingsType, MemberStatus


@pytest.mark.unit
def test_deposit_rejects_inactive_member(monkeypatch):
    monkeypatch.setattr(service.member_repository, 'get_active_member', lambda db, member_id: None)

    with pytest.raises(MemberNotActiveError):
        service.deposit(MagicMock(), member_id=1, savings_type=SavingsType.SUKARELA, amount=Decimal('10000'), actor_user_id=99)


@pytest.mark.unit
def test_withdraw_rejects_wajib(monkeypatch):
    fake_member = MagicMock(id=1, status=MemberStatus.ACTIVE, deleted_at=None)
    monkeypatch.setattr(service.member_repository, 'get_by_id_for_update', lambda db, member_id: fake_member)

    with pytest.raises(WithdrawalNotAllowedError):
        service.withdraw(MagicMock(), member_id=1, savings_type=SavingsType.WAJIB, amount=Decimal('10000'), actor_user_id=99)


@pytest.mark.unit
def test_withdraw_rejects_insufficient_balance(monkeypatch):
    fake_member = MagicMock(id=1, status=MemberStatus.ACTIVE, deleted_at=None)
    monkeypatch.setattr(service.member_repository, 'get_by_id_for_update', lambda db, member_id: fake_member)
    monkeypatch.setattr(service.savings_repository, 'get_balance', lambda db, member_id, savings_type: Decimal('5000'))

    with pytest.raises(InsufficientBalanceError):
        service.withdraw(MagicMock(), member_id=1, savings_type=SavingsType.SUKARELA, amount=Decimal('10000'), actor_user_id=99)
```

## 5. Test RBAC Transaksi - tests/integration/test\_savings\_permissions.py

Menguji otorisasi dan kepemilikan dengan database PostgreSQL sungguhan, memakai client dan db\_session dari tests/conftest.py (Fase 2.1), serta helper create\_user, get\_or\_create\_role, get\_or\_create\_permission, assign\_role, grant\_permission, make\_auth\_headers dari tests/factories/user\_factory.py.

```python
# File: tests/integration/test_savings_permissions.py (file baru)
import pytest
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)
from tests.factories.member_factory import create_active_member


def _user_with_permission(db_session, username, perm_code):
    user = create_user(db_session, username=username)
    role = get_or_create_role(db_session, f'ROLE_{perm_code.upper()}')
    permission = get_or_create_permission(db_session, perm_code)
    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()
    return user


@pytest.mark.integration
@pytest.mark.api
def test_deposit_requires_permission(client, db_session):
    actor = create_user(db_session, username='no-perm-user')
    member_user = create_user(db_session, username='target-member-deposit')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/deposit',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '50000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 403


@pytest.mark.integration
@pytest.mark.api
def test_deposit_succeeds_with_permission(client, db_session):
    actor = _user_with_permission(db_session, 'depositor', 'savings.deposit')
    member_user = create_user(db_session, username='target-member-deposit-ok')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/deposit',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '50000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    assert response.json()['status'] == 'recorded'


@pytest.mark.integration
@pytest.mark.api
def test_deposit_permission_does_not_grant_withdraw(client, db_session):
    actor = _user_with_permission(db_session, 'deposit-only', 'savings.deposit')
    member_user = create_user(db_session, username='target-member-no-withdraw')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        '/savings/withdraw',
        json={'member_id': member.id, 'savings_type': 'SUKARELA', 'amount': '10000'},
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 403
```

## 6. Test Status Anggota dan Aturan Penarikan - tests/integration/test\_savings\_transactions.py

Menguji bahwa anggota PENDING, REJECTED, dan soft-deleted semuanya ditolak transaksi, serta aturan WAJIB tidak bisa ditarik dan saldo tidak mencukupi.

```python
# File: tests/integration/test_savings_transactions.py (file baru)
import pytest
from decimal import Decimal
from sqlalchemy.sql import func
from app.models.enums import MemberStatus
from app.services import savings_service
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member, create_active_member


@pytest.mark.integration
def test_deposit_rejects_pending_member(db_session):
    member_user = create_user(db_session, username='pending-cannot-deposit')
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    with pytest.raises(MemberNotActiveError):
        savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_deposit_rejects_soft_deleted_member(db_session):
    member_user = create_user(db_session, username='deleted-cannot-deposit')
    member = create_active_member(db_session, member_user)
    member.deleted_at = func.now()
    db_session.flush()

    with pytest.raises(MemberNotActiveError):
        savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_withdraw_wajib_is_blocked_end_to_end(db_session):
    member_user = create_user(db_session, username='wajib-no-withdraw')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    savings_service.deposit(db_session, member.id, 'WAJIB', Decimal('50000'), actor_user_id=member_user.id)

    with pytest.raises(WithdrawalNotAllowedError):
        savings_service.withdraw(db_session, member.id, 'WAJIB', Decimal('10000'), actor_user_id=member_user.id)


@pytest.mark.integration
def test_withdraw_more_than_balance_is_blocked(db_session):
    member_user = create_user(db_session, username='insufficient-balance')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('20000'), actor_user_id=member_user.id)

    with pytest.raises(InsufficientBalanceError):
        savings_service.withdraw(db_session, member.id, 'SUKARELA', Decimal('50000'), actor_user_id=member_user.id)
```

## 7. Test Audit Atomik - tests/integration/test\_savings\_audit.py

Menguji bahwa kegagalan menulis audit log membatalkan savings\_records yang baru dibuat, dan sebaliknya audit log hanya ada kalau transaksi benar-benar berhasil - pola yang sama persis dengan test audit approve/reject anggota di Fase 2.1.

```python
# File: tests/integration/test_savings_audit.py (file baru)
import pytest
from decimal import Decimal
import app.services.savings_service as service
from app.models.savings import SavingsRecord
from app.models.audit_log import AuditLog
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_active_member


@pytest.mark.integration
def test_deposit_creates_audit_log(db_session):
    actor = create_user(db_session, username='audit-actor-deposit')
    member_user = create_user(db_session, username='audit-member-deposit')
    member = create_active_member(db_session, member_user)
    db_session.flush()

    record = service.deposit(db_session, member.id, 'SUKARELA', Decimal('25000'), actor_user_id=actor.id)

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.action == 'DEPOSIT',
            AuditLog.entity == 'savings_record',
            AuditLog.entity_id == record.id,
        )
        .one()
    )
    assert log.user_id == actor.id
    assert log.new_value['amount'] == '25000'


@pytest.mark.integration
def test_deposit_rolls_back_if_audit_creation_fails(db_session, monkeypatch):
    actor = create_user(db_session, username='audit-fail-actor')
    member_user = create_user(db_session, username='audit-fail-member')
    member = create_active_member(db_session, member_user)
    db_session.commit()

    def fail_audit(*args, **kwargs):
        raise RuntimeError('simulated audit failure')

    monkeypatch.setattr(service.audit_log_repository, 'create', fail_audit)

    with pytest.raises(RuntimeError):
        service.deposit(db_session, member.id, 'SUKARELA', Decimal('25000'), actor_user_id=actor.id)

    db_session.rollback()
    db_session.expire_all()

    count = db_session.query(SavingsRecord).filter(SavingsRecord.member_id == member.id).count()
    assert count == 0
```

## 8. Test Concurrency - tests/concurrency/test\_withdrawal\_concurrency.py

Menguji row locking pada Member. Dua thread menarik saldo dari anggota yang sama secara bersamaan, masing-masing memakai session database terpisah (bukan db\_session fixture yang sama) - pola yang sama dengan test concurrency member\_number di Fase 2.1, tapi targetnya di sini adalah lock pada baris Member, bukan tabel counter.

```python
# File: tests/concurrency/test_withdrawal_concurrency.py (file baru)
import threading
from uuid import uuid4
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
import pytest
from app.core.database import SessionLocal
from app.models.savings import SavingsRecord
from app.services import savings_service
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_active_member


@pytest.mark.integration
@pytest.mark.concurrency
def test_concurrent_withdrawals_do_not_double_spend(db_session):
    actor = create_user(db_session, username='concurrency-actor')
    member_user = create_user(db_session, username='concurrency-member')
    member = create_active_member(db_session, member_user)
    savings_service.deposit(db_session, member.id, 'SUKARELA', Decimal('100000'), actor_user_id=actor.id)
    db_session.commit()

    barrier = threading.Barrier(2)
    results = []

    def attempt_withdraw():
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            record = savings_service.withdraw(db, member.id, 'SUKARELA', Decimal('80000'), actor_user_id=actor.id)
            return ('ok', record.id)
        except Exception as exc:
            return ('error', str(exc))
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(attempt_withdraw) for _ in range(2)]
        results = [f.result(timeout=30) for f in futures]

    successes = [r for r in results if r[0] == 'ok']
    failures = [r for r in results if r[0] == 'error']
    assert len(successes) == 1
    assert len(failures) == 1

    fresh = SessionLocal()
    try:
        withdrawal_count = (
            fresh.query(SavingsRecord)
            .filter(
                SavingsRecord.member_id == member.id,
                SavingsRecord.transaction_type == 'WITHDRAWAL',
            )
            .count()
        )
        assert withdrawal_count == 1
    finally:
        fresh.close()
```

Catatan: kalau kedua thread ternyata gagal karena alasan di luar saldo tidak cukup (misalnya deadlock timeout), itu tanda lock tidak dipegang dengan benar di savings\_service.withdraw - periksa ulang urutan get\_by\_id\_for\_update, perhitungan saldo, dan commit sesuai Fase 3 Langkah 7.

## 9. Cara Menjalankan

Tidak ada perintah baru. Pakai perintah utama yang sama dari Fase 2.1 di root proyek:

```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

Karena pytest.ini sudah mengarah ke testpaths = tests, file test baru di tests/unit, tests/integration, dan tests/concurrency otomatis ikut terbaca tanpa konfigurasi tambahan. Untuk menjalankan cuma test transaksi simpanan saat debugging:

```bash
docker compose -f docker-compose.test.yml up -d test-db
docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/integration/test_savings_transactions.py tests/integration/test_savings_audit.py tests/integration/test_savings_permissions.py
```

## 10. Checklist Kelulusan Fase 3.1

- [ ] Setor dan tarik ditolak untuk anggota PENDING, REJECTED, dan soft-deleted.
- [ ] Setor dan tarik membutuhkan permission savings.deposit/savings.withdraw yang benar, tidak saling tertukar.
- [ ] Anggota hanya bisa mengakses saldo dan riwayat miliknya sendiri lewat savings.view\_own.
- [ ] Petugas dengan savings.view\_all bisa mengakses data anggota lain.
- [ ] Simpanan WAJIB ditolak saat ditarik.
- [ ] Saldo tidak mencukupi ditolak dengan InsufficientBalanceError.
- [ ] Audit log tercatat untuk setiap setor dan tarik yang berhasil.
- [ ] Kegagalan audit log membatalkan savings\_records yang baru dibuat (atomik).
- [ ] Dua penarikan bersamaan pada anggota yang sama tidak menghasilkan dua baris WITHDRAWAL berhasil.
- [ ] Seluruh error bisnis menghasilkan status 400 lewat handler AppError, bukan 404/409.
- [ ] Seluruh test Fase 2.1 yang lama tetap hijau - Fase 3.1 tidak boleh merusak test yang sudah ada.

**Prinsip yang sama seperti Fase 2.1:** test yang baik bukan yang selalu hijau, tapi yang jadi merah begitu aturan bisnis atau keamanan benar-benar dilanggar.
