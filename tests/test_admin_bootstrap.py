"""How the first admin password gets set, and what ADMIN_PASSWORD will and will
not do.

There is no default password. ADMIN_USERNAME/ADMIN_PASSWORD seed a database that
has no local password yet; ADMIN_PASSWORD alone never changes an existing
account, which is why ADMIN_PASSWORD_RESET=1 exists for local dev boxes.
"""
import pytest

from server import auth
from server import db as dbm


@pytest.fixture
def isolated_db(db_engine, monkeypatch):
    """Point the db helpers at this test's database without building the app."""
    monkeypatch.setattr(dbm, "_engine", db_engine)
    return dbm


def test_admin_password_never_overwrites_an_existing_account(isolated_db, monkeypatch):
    admin = dbm.create_user(username="admin", password="original-secret-123", role="admin")
    monkeypatch.delenv("ADMIN_PASSWORD_RESET", raising=False)
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "someone-elses-123")

    out = auth.bootstrap_admin_password()

    assert out["status"] == "skipped", out
    fresh = dbm.get_user_by_id(admin.id)
    assert dbm.verify_password("original-secret-123", fresh.password_hash)
    assert not dbm.verify_password("someone-elses-123", fresh.password_hash)


def test_reset_flag_applies_the_environment_password(isolated_db, monkeypatch):
    """ADMIN_PASSWORD_RESET=1 is the documented dev/break-glass override."""
    admin = dbm.create_user(username="admin", password="original-secret-123", role="admin")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "dev-only-password-123")
    monkeypatch.setenv("ADMIN_PASSWORD_RESET", "1")

    out = auth.bootstrap_admin_password()

    assert out["status"] == "reset", out
    fresh = dbm.get_user_by_id(admin.id)
    assert dbm.verify_password("dev-only-password-123", fresh.password_hash)
    assert not dbm.verify_password("original-secret-123", fresh.password_hash)


def test_reset_flag_without_a_password_changes_nothing(isolated_db, monkeypatch):
    admin = dbm.create_user(username="admin", password="original-secret-123", role="admin")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.setenv("ADMIN_PASSWORD_RESET", "true")

    out = auth.bootstrap_admin_password()

    assert out["status"] == "skipped", out
    assert dbm.verify_password("original-secret-123", dbm.get_user_by_id(admin.id).password_hash)


def test_fresh_database_seeds_the_named_admin(isolated_db, monkeypatch, tmp_path):
    monkeypatch.setenv("ADMIN_USERNAME", "netadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "first-boot-12345")
    monkeypatch.delenv("ADMIN_PASSWORD_RESET", raising=False)
    monkeypatch.chdir(tmp_path)   # keeps the initial-password file out of the repo

    out = auth.bootstrap_admin_password()

    assert out["status"] == "bootstrapped", out
    user = dbm.get_user_by_username("netadmin")
    assert user is not None and user.role == "admin"
    assert dbm.verify_password("first-boot-12345", user.password_hash)
    written = tmp_path / "data" / "admin-initial-password.txt"
    assert written.exists() and oct(written.stat().st_mode & 0o777) == "0o600"


def test_reset_does_not_write_a_password_file(isolated_db, monkeypatch, tmp_path):
    admin = dbm.create_user(username="admin", password="original-secret-123", role="admin")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "dev-only-password-123")
    monkeypatch.setenv("ADMIN_PASSWORD_RESET", "1")
    monkeypatch.chdir(tmp_path)

    auth.bootstrap_admin_password()

    assert not (tmp_path / "data" / "admin-initial-password.txt").exists()
