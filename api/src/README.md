# sysRifas — backend

API FastAPI + PostgreSQL + SQLAlchemy. Arquitetura Controller → Service → Data.

## Primeiro uso

1. Copie `.env.example` para `.env`. Configure `POSTGRES_PASSWORD`, `DATABASE_URL` (senha com caracteres especiais codificados para URL), `JWT_SECRET_KEY` e `SYS_USER_ADMIN`.
2. Configure uma conta de envio: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`; habilite apenas `SMTP_STARTTLS=true` (porta 587) **ou** `SMTP_SSL=true` (porta 465).
3. Na pasta `api/src`, execute `docker compose up --build -d`.
4. Atualize o banco: **`docker compose run --rm api alembic upgrade head`** (funciona mesmo que o container API nao tenha iniciado).
5. Execute `docker compose up -d --force-recreate api`. Na primeira inicializacao depois das migracoes, o FastAPI verifica o administrador, gera senha aleatoria, salva apenas hash Argon2 e envia e-mail a `SYS_USER_ADMIN`.
6. Consulte `docker compose logs --tail=50 api` e `http://localhost:8000/docs`.

**Para quem ja aplicou `0001_initial`:** basta executar `docker compose run --rm api alembic upgrade head` para aplicar `0002_admin_bootstrap`; **nao** execute `docker compose down -v`.

Nao execute `python -m app.seed.initial_data` manualmente: o bootstrap agora e automatico. Se SMTP falhar, a transacao e desfeita e a API nao inicia; ajuste a configuracao e reinicie. Nunca compartilhe `.env`, tokens ou senha recebida.

## Primeiro acesso do administrador

1. Consulte o e-mail indicado em `SYS_USER_ADMIN`.
2. Em `http://localhost:8000/docs`, chame `POST /api/v1/auth/login` com o e-mail e senha temporaria.
3. A resposta inclui `must_change_password: true`. Clique em **Authorize** e informe o access token.
4. Chame `POST /api/v1/auth/change-password` com `senha_atual` e `nova_senha` (minimo 12 caracteres).
5. Enquanto nao trocar a senha, APIs administrativas retornam HTTP 403.

O bootstrap e idempotente. Se o administrador ja existe com mesmo e-mail, nenhuma senha e alterada nem e-mail e reenviado.

## Notas de seguranca
- SMTP envia senha temporaria por e-mail. Para producao, preferir link de ativacao unico com expiracao.
- SMTP e commit do banco nao sao transacao atomica; se e-mail for entregue e commit falhar, podera ser necessario reiniciar.
- Nunca rode baseline inicial em banco legado sem validar esquema.
- A porta PostgreSQL nao e exposta no Windows; comunicacao interna da API: `db:5432`.
- Pendente: testes completos de integracao, recuperacao de conta, autorizacao dos demais perfis.

## Testes
`docker compose exec api pytest -q`
