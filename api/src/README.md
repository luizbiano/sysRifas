# sysRifas — backend

API FastAPI + PostgreSQL + SQLAlchemy. Arquitetura Controller → Service → Data.

## Primeiro uso

1. Copie `.env.example` para `.env`. Configure `POSTGRES_PASSWORD`, `DATABASE_URL` (com caracteres especiais da senha codificados para URL), `JWT_SECRET_KEY` e `SYS_USER_ADMIN`.
2. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` (porta 587) ou `SMTP_SSL` (porta 465). O projeto exige transporte SMTP criptografado.
3. Execute `docker compose up --build -d`.
4. Como a primeira inicializacao ocorre antes do esquema existir, execute `docker compose exec api alembic upgrade head` e entao **`docker compose restart api`**.
5. Ao reiniciar, o sistema cria perfil e admin (ID 001), gera senha temporaria via `secrets`, armazena somente hash Argon2 e envia e-mail a `SYS_USER_ADMIN`. O procedimento nao acontece novamente enquanto o admin existir. Se SMTP falhar, a transacao e desfeita e a API nao inicia; confira `docker compose logs api` e corrija o SMTP.

**Nao execute `python -m app.seed.initial_data` manualmente:** o bootstrap agora faz parte da inicializacao da API, depois das migracoes. Nunca compartilhe o `.env` ou senha recebida.

## Primeiro acesso do administrador

1. Consulte o e-mail de `SYS_USER_ADMIN`.
2. Abra `http://localhost:8000/docs` e chame `POST /api/v1/auth/login` com o e-mail e a senha temporaria.
3. A resposta inclui `must_change_password: true`. Clique em **Authorize** e informe o access token.
4. Chame `POST /api/v1/auth/change-password` com `senha_atual` e `nova_senha` (minimo 12 caracteres).
5. Enquanto nao trocar a senha, APIs administrativas retornam HTTP 403. Apos troca, chame `/auth/me` e use as APIs normalmente.

O e-mail de bootstrap so e disparado quando o administrador ainda nao existe. Alterar `SYS_USER_ADMIN` em instalacao ativa nao altera a conta existente.

## Observacoes de seguranca e ambiente
- Mensagens por SMTP incluem senha temporaria. Para producao, preferir convite com link de uso unico; e-mail nao garante confidencialidade.
- A entrega de e-mails e o commit do banco nao formam uma transacao atomica: caso o e-mail seja aceito e o commit falhe, o bootstrap podera ser repetido ao reiniciar. Para ambientes de alta disponibilidade, utilizar outbox + tokens de ativacao.
- Nao aplique `0001_initial` em banco antigo sem validar esquema. Em banco novo, `alembic upgrade head` aplica 0001 e 0002.
- API e banco devem permanecer em rede Docker; nao e necessario expor porta 5432 para o Windows.

## Testes
`docker compose exec api pytest -q`

Sprint 01 ainda nao homologada; validar SMTP, migracoes, criacao automatica e login em ambiente local antes do merge.
