from types import SimpleNamespace

import pytest

from app.core import email_sender


class FakeEmailBuilder:
    def __init__(self):
        self.payload = {}

    def from_email(self, address, name):
        self.payload["from"] = {"email": address, "name": name}
        return self

    def to_many(self, recipients):
        self.payload["to"] = recipients
        return self

    def subject(self, value):
        self.payload["subject"] = value
        return self

    def text(self, value):
        self.payload["text"] = value
        return self

    def build(self):
        return self.payload


class FakeClient:
    response = SimpleNamespace(success=True, id="queued-123", status_code=202)
    error = None
    last_payload = None
    last_config = None

    def __init__(self, **kwargs):
        FakeClient.last_config = kwargs
        self.emails = self

    def send(self, payload):
        FakeClient.last_payload = payload
        if FakeClient.error:
            raise FakeClient.error
        return FakeClient.response


@pytest.fixture(autouse=True)
def fake_mailersend(monkeypatch):
    monkeypatch.setattr(email_sender.config, "MAILERSEND_API_KEY", "fake-token")
    monkeypatch.setattr(email_sender.config, "MAILERSEND_FROM_EMAIL", "noreply@example.org")
    monkeypatch.setattr(email_sender.config, "MAILERSEND_FROM_NAME", "sysRifas")
    monkeypatch.setattr(email_sender.config, "MAILERSEND_API_VERSION", "v1")
    monkeypatch.setattr(email_sender, "EmailBuilder", FakeEmailBuilder)
    monkeypatch.setattr(email_sender, "MailerSendClient", FakeClient)
    FakeClient.error = None
    FakeClient.response = SimpleNamespace(success=True, id="queued-123", status_code=202)


def test_send_email_success():
    message_id = email_sender.send_email("admin@example.org", "Assunto", "Mensagem")
    assert message_id == "queued-123"
    assert FakeClient.last_config["api_key"] == "fake-token"
    assert FakeClient.last_config["api_version"] == "v1"
    assert FakeClient.last_payload == {
        "from": {"email": "noreply@example.org", "name": "sysRifas"},
        "to": [{"email": "admin@example.org"}],
        "subject": "Assunto",
        "text": "Mensagem",
    }


def test_send_email_without_token(monkeypatch):
    monkeypatch.setattr(email_sender.config, "MAILERSEND_API_KEY", "")
    with pytest.raises(RuntimeError, match="MAILERSEND_API_KEY"):
        email_sender.send_email("admin@example.org", "Assunto", "Mensagem")


def test_send_email_without_sender(monkeypatch):
    monkeypatch.setattr(email_sender.config, "MAILERSEND_FROM_EMAIL", "")
    with pytest.raises(RuntimeError, match="MAILERSEND_FROM_EMAIL"):
        email_sender.send_email("admin@example.org", "Assunto", "Mensagem")


def test_send_email_rejected():
    FakeClient.response = SimpleNamespace(success=False, id=None, status_code=422)
    with pytest.raises(RuntimeError, match="rejeitou"):
        email_sender.send_email("admin@example.org", "Assunto", "Mensagem")


def test_send_email_exception_does_not_expose_secret():
    FakeClient.error = Exception("sensitive-value")
    with pytest.raises(RuntimeError) as error:
        email_sender.send_email("admin@example.org", "Assunto", "Mensagem")
    assert "sensitive-value" not in str(error.value)


def test_bootstrap_email_uses_common_sender():
    email_sender.send_initial_password("admin@example.org", "senha-temporaria")
    assert "senha-temporaria" in FakeClient.last_payload["text"]
    assert FakeClient.last_payload["subject"].startswith("sysRifas")
