# sysRifas — backend

API FastAPI + PostgreSQL + SQLAlchemy. Arquitetura Controller → Service → Data.

## Configuracao local

1. Copie `.env.example` para `.env` e ajuste as credenciais e uma chave JWT aleatoria.
2. Execute `docker compose up --build -d` na pasta `api/src`.
3. Consulte `http://localhost:8000/docs` e `/health`.

**Importante:** esta branch nao cria tabelas automaticamente. Para banco novo, aplique as migracoes Alembic quando disponibilizadas antes de executar o seed. Para banco existente, preserve o volume e faca backup antes de qualquer alteracao de esquema.

## Bootstrap administrativo

Execute uma unica vez apos criar as tabelas:
`docker compose exec api python -m app.seed.initial_data`

Se o usuario `001` ja existe com senha em texto puro, o seed nao altera a senha. Nesse caso, realize uma migracao administrativa controlada para hash Argon2. O login novo **nao aceita** senhas legadas em texto puro; nenhum usuario deve permanecer com uma senha assim.

## Autenticacao

- `POST /api/v1/auth/login` — JSON `{"email":"...","senha":"..."}`
- `GET /api/v1/auth/me` — `Authorization: Bearer <access_token>`
- CRUD administrativo: `/api/v1/usuario/` e `/api/v1/perfil/`.

Endpoints protegidos nao recebem mais `email` como identidade. A resposta de usuario nao inclui senha.

## Sprint 01

Entrega parcial de seguranca e core. Pendencias: baseline/migracoes Alembic, testes de integracao em PostgreSQL, fluxo de redefinicao de senha legada, perfis Comprador/Vendedor, e transacoes compostas para futuros processos de compra.
