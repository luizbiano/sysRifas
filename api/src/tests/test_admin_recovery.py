from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.core.security import verify_password
from app.seed import rotate_admin_password as recovery


def fake_admin(email="admin@example.org", profile="001", deleted="F"):
    return SimpleNamespace(
        id="001", id_perfil=profile, email=email, fl_delete=deleted,
        senha="old-hash", alterar_senha="F", dt_modificacao=None,
        usr_modificacao=None,
    )


def test_rotate_admin_password_updates_hash_and_requires_change():
    admin = fake_admin()
    db = Mock()
    db.get.return_value = admin
    recovery.rotate_admin_password(db, "ADMIN@example.org", "UmaSenhaProvisoria#2026")
    assert verify_password("UmaSenhaProvisoria#2026", admin.senha)
    assert admin.alterar_senha == "T"
    assert admin.usr_modificacao == "System"
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


@pytest.mark.parametrize("admin", [
    None,
    fake_admin(email="outro@example.org"),
    fake_admin(profile="003"),
    fake_admin(deleted="T"),
])
def test_rotate_admin_password_rejects_non_admin_or_mismatch(admin):
    db = Mock()
    db.get.return_value = admin
    with pytest.raises(RuntimeError):
        recovery.rotate_admin_password(db, "admin@example.org", "UmaSenhaProvisoria#2026")
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


def test_rotate_admin_password_rejects_short_password():
    db = Mock()
    with pytest.raises(ValueError):
        recovery.rotate_admin_password(db, "admin@example.org", "curta")
    db.commit.assert_not_called()


def test_rotate_admin_password_rolls_back_failed_commit():
    db = Mock()
    db.get.return_value = fake_admin()
    db.commit.side_effect = RuntimeError("db offline")
    with pytest.raises(RuntimeError):
        recovery.rotate_admin_password(db, "admin@example.org", "UmaSenhaProvisoria#2026")
    db.rollback.assert_called_once()


def test_main_does_not_allow_non_interactive_execution(monkeypatch):
    monkeypatch.setattr(recovery.sys.stdin, "isatty", lambda: False)
    assert recovery.main() == 2


def test_main_rejects_wrong_email_without_password_input(monkeypatch):
    monkeypatch.setattr(recovery.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(recovery, "SYS_USER_ADMIN", "admin@example.org")
    monkeypatch.setattr("builtins.input", lambda _: "outro@example.org")
    monkeypatch.setattr(recovery.getpass, "getpass", lambda _: pytest.fail("Nao deve pedir senha"))
    assert recovery.main() == 2



def test_main_error_output_does_not_leak_exception_or_password(monkeypatch, capsys):
    monkeypatch.setattr(recovery.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(recovery, "SYS_USER_ADMIN", "admin@example.org")
    monkeypatch.setattr("builtins.input", lambda _: "admin@example.org")
    monkeypatch.setattr(recovery.getpass, "getpass", lambda _: "UmaSenhaProvisoria#2026")
    fake_db = Mock()
    monkeypatch.setattr(recovery, "SessionLocal", lambda: fake_db)

    def fail(*args):
        raise RuntimeError("segredo-que-nao-pode-aparecer")

    monkeypatch.setattr(recovery, "rotate_admin_password", fail)
    assert recovery.main() == 1
    output = capsys.readouterr()
    assert "RuntimeError" in output.err
    assert "segredo-que-nao-pode-aparecer" not in output.err
    assert "UmaSenhaProvisoria#2026" not in output.err
    fake_db.close.assert_called_once()


def test_admin_recovery_resolves_profile_foreign_key():
    """Regressao: a rotina isolada precisa registrar perfil antes do flush."""
    from app.core.database import Base
    from app.model.usuario_model import UsuarioModel

    assert "perfil" in Base.metadata.tables
    fk = next(iter(UsuarioModel.__table__.c.id_perfil.foreign_keys))
    assert fk.column is Base.metadata.tables["perfil"].c.id
