"""Envio transacional via SDK oficial MailerSend; sem dependencia de SMTP."""

import logging

from mailersend import EmailBuilder, MailerSendClient

from app.core import config

logger = logging.getLogger(__name__)


def send_email(to_email: str, subject: str, message: str) -> str | None:
    """Enfileira o e-mail no MailerSend; resposta de sucesso nao garante entrega.

    Erros sao propagados como RuntimeError para impedir bootstrap incompleto.
    Nunca registramos token, senha temporaria ou corpo da mensagem nos logs.
    """
    if not config.MAILERSEND_API_KEY or not config.MAILERSEND_FROM_EMAIL:
        raise RuntimeError(
            "MAILERSEND_API_KEY e MAILERSEND_FROM_EMAIL sao obrigatorios para envio de e-mail"
        )
    if not to_email or not subject or not message:
        raise ValueError("Destinatario, assunto e mensagem sao obrigatorios")

    email = (
        EmailBuilder()
        .from_email(config.MAILERSEND_FROM_EMAIL, config.MAILERSEND_FROM_NAME)
        .to_many([{"email": to_email}])
        .subject(subject)
        .text(message)
        .build()
    )

    try:
        client = MailerSendClient(
            api_key=config.MAILERSEND_API_KEY,
            api_version=config.MAILERSEND_API_VERSION,
        )
        response = client.emails.send(email)
    except Exception as exc:
        # Evita incluir dados de requisicao no erro de inicializacao.
        logger.error("Falha de comunicacao com o servico de e-mail (%s)", type(exc).__name__)
        raise RuntimeError("Nao foi possivel solicitar o envio do e-mail") from None

    if not response.success:
        logger.error("MailerSend rejeitou solicitacao de e-mail (HTTP %s)", response.status_code)
        raise RuntimeError("Servico de e-mail rejeitou a solicitacao")

    return response.id


def send_initial_password(to_email: str, temporary_password: str) -> str | None:
    """Compatibilidade com o bootstrap existente. Evoluir para link de ativacao."""
    message = (
        "Foi criado seu acesso administrativo ao sysRifas.\n\n"
        f"Usuario: {to_email}\n"
        f"Senha temporaria: {temporary_password}\n\n"
        "Esta senha deve ser trocada no primeiro acesso. "
        "Se voce nao solicitou este acesso, contate o responsavel pelo sistema.\n"
    )
    return send_email(
        to_email=to_email,
        subject="sysRifas - acesso inicial do administrador",
        message=message,
    )
