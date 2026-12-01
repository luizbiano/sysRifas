import smtplib
import ssl
from email.message import EmailMessage

from app.core import config


def send_initial_password(to_email: str, temporary_password: str):
    if not config.SMTP_HOST or not config.SMTP_FROM or not config.SMTP_USER or not config.SMTP_PASSWORD:
        raise RuntimeError("SMTP_HOST, SMTP_FROM, SMTP_USER e SMTP_PASSWORD sao obrigatorios para criar o administrador")
    if config.SMTP_SSL and config.SMTP_STARTTLS:
        raise RuntimeError("Defina apenas um modo de seguranca SMTP: SSL ou STARTTLS")
    if not config.SMTP_SSL and not config.SMTP_STARTTLS:
        raise RuntimeError("Envio SMTP sem TLS nao permitido")

    message = EmailMessage()
    message["From"] = config.SMTP_FROM
    message["To"] = to_email
    message["Subject"] = "sysRifas — acesso inicial do administrador"
    message.set_content(
        "Foi criado seu acesso administrativo ao sysRifas.\n\n"
        f"Usuario: {to_email}\n"
        f"Senha temporaria: {temporary_password}\n\n"
        "Esta senha deve ser trocada no primeiro acesso. "
        "Se voce nao solicitou este acesso, contate o responsavel pelo sistema.\n"
    )

    context = ssl.create_default_context()
    if config.SMTP_SSL:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15, context=context) as smtp:
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(message)
