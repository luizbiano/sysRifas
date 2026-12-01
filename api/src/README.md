# sysRifas — backend

API FastAPI + PostgreSQL + SQLAlchemy. Arquitetura Controller → Service → Data.

## Configuracao local

1. Copie `.env.example` para `.env`, ajuste POSTGRES_PASSWORD, DATABASE_URL, JWT_SECRET_KEY e credenciais do admin.
2. Execute `docker compose up --build -d` na pasta `api/src`.
3. Para **banco novo**, crie o esquema: `docker compose exec api alembic upgrade head`.
4. Para **banco novo**, inicialize o admin: `docker compose exec api python -m app.seed.initial_data`.
5. Consulte `http://localhost:8000/docs` e `http://localhost:8000/health`.

**Banco existente:** backup obrigatório. O `init.sql` legado possui diferenças em nomes/colunas em relação aos models. **Não aplique** o baseline `0001_initial` diretamente em banco com tabelas existentes: compare o esquema e estabeleça plano de migração/estampagem (`alembic stamp`) conforme o estado real. Não apague volumes.

### Credenciais administrativas legadas
O login novo rejeita senhas em texto puro. Para recuperar acesso ao admin `001` **somente após validar seu banco**, configure uma senha forte no `.env` e execute manualmente:

`docker compose exec api python -m app.seed.rotate_admin_password`

O script substitui a senha do usuário `001` por hash Argon2. Remova BOOTSTRAP_ADMIN_PASSWORD do ambiente após utilizá-la se não precisar mais dela. Outros usuários com senhas legadas precisarão de redefinição controlada; não existe fallback inseguro.

## Endpoints
- `POST /api/v1/auth/login` — JSON `{"email":"...","senha":"..."}`
- `GET /api/v1/auth/me` — header `Authorization: Bearer <access_token>`
- CRUD administrativo: `/api/v1/usuario/` e `/api/v1/perfil/`.

As rotas protegidas não recebem mais `email` como prova de identidade. Respostas de usuário excluem senha.

## Testes
`docker compose exec api pytest -q`

## Sprint 01 (parcial)
Já incluídos: autenticação JWT, senhas Argon2, RBAC inicial, auditoria, acesso administrativo aos CRUDs, baseline de banco novo e testes unitários iniciais.

**Ainda pendentes:** executar testes/integração Docker em ambiente real; validação do esquema e migração de banco legado; transações compostas; autorização Vendedor/Comprador; regras finais de cadastro público e recuperação de senha.
