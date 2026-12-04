import os

# Lista de origens HTTPS autorizadas para o frontend público.
# Exemplo: https://sysrifas-web.onrender.com (sem barra final)
CORS_ORIGINS = [origin.strip().rstrip('/') for origin in os.getenv('CORS_ORIGINS', '').split(',') if origin.strip()]

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/sysrifas")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# Bootstrap do primeiro administrador. Nenhuma senha administrativa fixa.
SYS_USER_ADMIN = os.getenv("SYS_USER_ADMIN", "").strip().lower()

# E-mail transacional via MailerSend (SDK oficial). Nao armazenar tokens no Git.
MAILERSEND_API_KEY = os.getenv("MAILERSEND_API_KEY", "").strip()
MAILERSEND_FROM_EMAIL = os.getenv("MAILERSEND_FROM_EMAIL", "").strip()
MAILERSEND_FROM_NAME = os.getenv("MAILERSEND_FROM_NAME", "sysRifas").strip() or "sysRifas"
MAILERSEND_API_VERSION = os.getenv("MAILERSEND_API_VERSION", "v1").strip() or "v1"
