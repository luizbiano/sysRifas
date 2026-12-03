# sysRifas — backend

API FastAPI + PostgreSQL + SQLAlchemy. Arquitetura Controller → Service → Data.

## Primeiro uso

1. Copie `.env.example` para `.env`. Configure `POSTGRES_PASSWORD`, `DATABASE_URL` (senha com caracteres especiais codificados para URL), `JWT_SECRET_KEY` e `SYS_USER_ADMIN`.
2. Crie uma conta MailerSend, valide o dominio remetente e configure `MAILERSEND_API_KEY`, `MAILERSEND_FROM_EMAIL` e opcionalmente `MAILERSEND_FROM_NAME`. Use API Key com permissoes minimas. **Nao use SMTP, Gmail ou webhook para enviar.**
3. Na pasta `api/src`, execute `docker compose up --build -d`.
4. Atualize o banco: **`docker compose run --rm api alembic upgrade head`**. Funciona mesmo quando o container API nao inicia.
5. Execute `docker compose up -d --force-recreate api`. No primeiro startup apos as migracoes, o FastAPI cria o administrador se nao existir, gera senha temporaria aleatoria, salva somente hash Argon2 e solicita envio pelo MailerSend.
6. Consulte `docker compose logs --tail=50 api` e `http://localhost:8000/docs`.

**Para quem ja aplicou `0001_initial`:** execute `docker compose run --rm api alembic upgrade head` para aplicar `0002_admin_bootstrap`; **nao** execute `docker compose down -v`.

Nao execute `python -m app.seed.initial_data` manualmente: o bootstrap agora e automatico. Se a API MailerSend rejeitar o envio, a transacao e revertida e a API nao inicia. Corrija a configuracao e recrie o container. Nunca compartilhe `.env`, tokens ou senhas recebidas.

## Primeiro acesso do administrador

1. Consulte o e-mail indicado em `SYS_USER_ADMIN`, inclusive caixa de spam.
2. No Swagger (`http://localhost:8000/docs`), chame `POST /api/v1/auth/login` com e-mail e senha temporaria.
3. A resposta inclui `must_change_password: true`. Clique em **Authorize** e informe o access token.
4. Chame `POST /api/v1/auth/change-password` com `senha_atual` e `nova_senha` (minimo 12 caracteres).
5. Enquanto nao trocar a senha, APIs administrativas retornam HTTP 403.

O bootstrap e idempotente. Se o administrador ja existe com mesmo e-mail, nenhuma senha e alterada nem e-mail e reenviado.

## Recuperacao LOCAL do administrador (desenvolvimento)

Se o MailerSend indicar `Delivered` mas a senha temporaria nao chegar a caixa de entrada, **nao apague o usuario 001 e nao remova o volume do banco**. Com acesso local ao Docker, execute:

```powershell
docker compose exec -it api python -m app.seed.rotate_admin_password
```

O comando requer terminal interativo e `SYS_USER_ADMIN` configurado no `.env`.
Confirme digitando o e-mail administrativo cadastrado e escolha uma senha provisoria
de 12 a 128 caracteres duas vezes, sem eco no terminal. A rotina nao aceita
senhas na linha de comando, nao as imprime e nao dispara e-mail. Apenas o
usuario 001, ativo e com perfil Admin, pode ser alterado.

A senha fica armazenada em hash Argon2 e `alterar_senha=T`.
Depois, no Swagger: `POST /api/v1/auth/login` -> **Authorize** com o access token
-> `POST /api/v1/auth/change-password` com uma nova senha definitiva. Verifique
o novo login com `must_change_password=false`.

Esta operacao e exclusiva do operador com acesso ao container, e nao faz
parte da API publica. Em producao, a recuperacao deve usar token de ativacao
com expiracao e verificacao de posse da conta.

## Usuarios: Admin, Vendedor e Comprador

A migracao `0003_default_user_roles` cadastra perfis reservados:
`001=Admin` (ja criado pelo bootstrap), `002=Vendedor` e `003=Comprador`.
A migracao nao altera senhas nem recria usuarios. Antes de executa-la em
bancos com perfis customizados, confira se IDs 002/003 estao livres.

### Endpoints

| Metodo | Rota | Autorizacao |
|---|---|---|
| POST | `/api/v1/usuario/register` | Publico; perfil Comprador fixo |
| GET | `/api/v1/usuario/me` | Autenticado, senha inicial ja alterada |
| PUT | `/api/v1/usuario/me` | Autenticado; apenas nome, nascimento, telefone |
| GET | `/api/v1/usuario/` | Admin |
| POST | `/api/v1/usuario/` | Admin, incluindo cadastro de Vendedor com `id_perfil=002` |
| GET/PUT/DELETE | `/api/v1/usuario/{id}` | Admin |

O autocadastro rejeita campos administrativos, `id_perfil`, `alterar_senha`
e metadados de auditoria. Senha de cadastro exige minimo 12 caracteres.
A alteracao de senha deve ocorrer no endpoint de autenticacao; o CRUD
administrativo nao permite sobrescrever `senha` ou `alterar_senha`.
Usuários excluidos logicamente nao autenticam.

### Aplicar e testar

```powershell
git pull origin feature/backend-core
docker compose up --build -d
docker compose run --rm api alembic upgrade head
docker compose up -d --force-recreate api
docker compose exec api python -m pytest -q
```

Para registrar comprador no Swagger use `POST /api/v1/usuario/register`;
a resposta deve ter `id_perfil=003`. Login de comprador funciona no
`POST /api/v1/auth/login`, e suas informacoes ficam disponiveis no
`GET /api/v1/usuario/me`. A tentativa de acessar `GET /api/v1/usuario/`
com token de comprador deve retornar HTTP 403.

**Limitacoes conhecidas:** os IDs VARCHAR(3) permitem ate 999 usuarios,
ainda nao ha verificacao de e-mail no autocadastro nem testes completos
contra PostgreSQL para todos os fluxos. Nao disponibilizar a API
publicamente antes de implementar rate limiting, protecao contra
automacao de cadastros e verificacao de e-mail.

## Bloco 02 - Produtos e Premios (catalogo com saldo)

- Produto e um cadastro do vendedor com `estoque_total` e `estoque_disponivel` (inteiros, nao negativos).
- Cada Premio aponta diretamente para um Produto (`id_produto`) e consome **quantidade** unidades (padrao 1) do saldo disponivel no cadastro, em uma unica transacao.
- O mesmo Produto pode originar varios Premios, mas cada Premio e individual e so podera integrar **uma unica rifa** (restricao de unicidade sera aplicada ao modelo Rifa, no proximo bloco).
- Criar Premio sem saldo suficiente para `quantidade` devolve HTTP 409; saldo nunca fica negativo.
- Excluir logicamente um Premio ainda `DISPONIVEL` devolve exatamente `quantidade` unidades ao Produto na mesma transacao. Premiacao vinculada ou utilizada nao permite devolucao pelo CRUD.
- Premio `VINCULADO` ou `UTILIZADO` nao pode ser editado nem excluido; nunca libera saldo automaticamente.
- Criacao de Premio e entrada em estoque fazem lock transacional da linha do Produto (`SELECT FOR UPDATE`) para impedir consumo concorrente do ultimo item.
- Auditoria e exclusao logica seguem o `AuditModel`. Somente Admin e Vendedor autenticados podem acessar esses CRUDs; Vendedor so gerencia seus proprios registros.

### Endpoints

| Metodo | Rota | Objetivo |
|---|---|---|
| GET | `/api/v1/produto/` | Lista produtos do vendedor ou todos para Admin |
| GET | `/api/v1/produto/{id}` | Busca produto por ID |
| POST | `/api/v1/produto/` | Cria produto com `estoque_inicial` (default 0) |
| PUT | `/api/v1/produto/{id}` | Atualiza atributos, nao altera estoque |
| POST | `/api/v1/produto/{id}/estoque/entrada` | Adiciona unidades (`{"quantidade": 2}`) |
| DELETE | `/api/v1/produto/{id}` | Exclui logicamente se nao houver premios ativos |
| GET | `/api/v1/premio/` | Lista premios do vendedor ou todos para Admin |
| GET | `/api/v1/premio/{id}` | Busca premio |
| POST | `/api/v1/premio/` | Cria premio associado a produto e consome `quantidade` unidades (padrao 1) |
| PUT | `/api/v1/premio/{id}` | Edita premio ainda disponivel |
| DELETE | `/api/v1/premio/{id}` | Exclui premio disponivel e devolve `quantidade` unidades |

Admin informa `id_vendedor` no cadastro. Vendedor nao pode cadastrar para outro vendedor.
Comprador nao possui acesso ao catalogo interno nesta etapa.

### Migracao e testes

Execute na pasta `api/src`:

```powershell
git pull origin feature/produtos-premios
docker compose up --build -d
docker compose run --rm api alembic upgrade head
docker compose up -d --force-recreate api
docker compose exec api python -m pytest -q
```

A migracao `0004_produtos_premios` cria as tabelas e as constraints de saldo.
Nao execute `docker compose down -v`.

**Pendencias futuras:** movimento contabilizado em ledger, estorno por regras especificas
de cancelamento da rifa, controle de exclusividade de Premio pela FK unica da Rifa,
cadastro de imagens em storage externo e consulta publica de produtos/premios publicados.

## Integracao com sysRifas_Front (Bloco 03)

Repositorio independente: https://github.com/luizbiano/sysRifas_Front

O frontend usa as APIs JSON existentes e, para listagens administrativas,
os endpoints paginados abaixo (sem alterar o contrato anterior `GET /`):

| Metodo | Endpoint paginado | Acesso |
|---|---|---|
| GET | `/api/v1/perfil/page?offset=0&limit=50` | Admin |
| GET | `/api/v1/usuario/page?offset=0&limit=50` | Admin |
| GET | `/api/v1/produto/page?offset=0&limit=50` | Admin ou Vendedor (dados proprios) |
| GET | `/api/v1/premio/page?offset=0&limit=50` | Admin ou Vendedor (dados proprios) |

Formato: `{"data": [...], "total": 125, "offset": 0, "limit": 50}`.
`offset` inicia em 0 e `limit` inicia em 50 (maximo 100).
A filtragem por proprietario e feita pelo backend antes do count e da pagina.

O frontend usa proxy Vite `/api` -> `localhost:8000`, evitando CORS
no desenvolvimento. O JWT nao e persistido no localStorage; o login
deve ser repetido ao atualizar a pagina.

**Pendencia de homologacao do Bloco 02:** teste manual de isolamento entre
dois vendedores distintos. Os testes automatizados cobrem o isolamento,
mas a validacao funcional pelo frontend foi deixada para depois.

## Integracao de e-mail

- SDK oficial: `mailersend==2.4.0`; API version fixada em `v1` para previsibilidade.
- `app.core.email_sender.send_email` centraliza envios; `send_initial_password` preserva a interface do bootstrap atual.
- A API confirma **aceite** para envio, nao entrega final. Webhooks para eventos de entrega ficam para etapa posterior.
- A API MailerSend e o commit do PostgreSQL **nao** sao uma transacao atomica. Se e-mail for aceito e commit falhar, pode haver uma mensagem com credencial nao persistida; substituir por convite/link de ativacao em producao.
- Em producao, preferir link de ativacao de uso unico com expiracao, em vez de envio de senha temporaria.
- Nao publique o token, nem armazene tokens ou conteudo sensivel nos logs.

## Notas de seguranca

- Nunca rode baseline inicial em banco legado sem validar esquema.
- A porta PostgreSQL nao e exposta no Windows; comunicacao interna da API: `db:5432`.
- Pendente: testes completos de integracao, recuperacao de conta, autorizacao dos demais perfis.

## Testes

```bash
docker compose exec api python -m pytest -q
```

Os testes do cliente MailerSend utilizam objetos simulados; nenhuma mensagem real e enviada durante o pytest.

## Carga massiva Excel — Bloco 03

Somente Administrador (perfil 001) pode usar os endpoints:

- `GET /api/v1/carga/{entity}/template` — baixa template .xlsx com aba de instrucoes;
- `POST /api/v1/carga/{entity}/import` — envia o .xlsx via multipart (campo `file`).

Entidades suportadas: `perfil`, `usuario`, `produto`, `premio`.

Regras: somente inclusao (nao atualiza registros), validacao de todas as linhas
antes da persistencia, rollback integral em falhas, maximo 500 linhas e 2 MB.
A importacao de Prêmios bloqueia produtos e deduz estoque pelo total solicitado
na transacao. A importacao de Produtos cria total/disponivel iguais ao estoque_inicial.
A criacao em massa de Usuarios valida perfil/e-mail, faz hash de senhas e obriga
troca da senha inicial. Nunca distribuir planilhas que contem senhas reais.

Em homologacao, usar o Excel de 120 Produtos gerado para testar 3 paginas no grid
(50 + 50 + 20 registros novos), com `id_vendedor=003` caso ele seja Vendedor ativo.
Nao e necessaria migration nova. Requer `openpyxl` e `python-multipart`
instalados no ambiente via `docker compose up --build -d`.



## Bloco 04 — Rifas e Bilhetes (feature/rifas-bilhetes)

Esta branch adiciona a revisão Alembic `0005_rifas_bilhetes`, modelos `RifaModel`, `BilheteModel`, `ReservaModel` e `RifaProrrogacaoModel` e endpoints `/api/v1/rifa`. **Não implementar nem presumir sorteios ou gateways de pagamento nesta etapa.**

### Atualizar uma instalação existente

```powershell
# Na pasta api/src (dentro do repositorio sysRifas)
git fetch origin
git switch feature/rifas-bilhetes
git pull --ff-only
docker compose up -d --build
docker compose run --rm api alembic upgrade head
docker compose up -d --force-recreate api
docker compose ps
docker compose exec api python -m pytest -q
```

Se a branch ainda não existir localmente, `git switch --track origin/feature/rifas-bilhetes`. **Não execute `docker compose down -v`**. O PostgreSQL com dados das versões anteriores será migrado, não recriado.

### Contratos principais

- `POST /api/v1/rifa/` — cria RASCUNHO e vincula prêmio DISPONIVEL do Vendedor (o prêmio fica reservado enquanto a rifa existir).
- `GET /api/v1/rifa/page`, `GET /api/v1/rifa/{id}`, `PUT /api/v1/rifa/{id}`, `DELETE /api/v1/rifa/{id}` — listagem, detalhe, edição restrita e exclusão lógica.
- `POST /api/v1/rifa/{id}/publicar` — gera bilhetes `1..N` atomicamente.
- `POST /api/v1/rifa/{id}/prorrogar` — Vendedor dono/Admin estendem data de encerramento com histórico.
- `GET /api/v1/rifa/{id}/bilhetes`, `GET /api/v1/rifa/{id}/indicadores` — grade de disponibilidade e contadores.
- `POST /api/v1/rifa/{id}/bilhetes/reservar` — Comprador reserva lote atômico, prazo 15 min por padrão.
- `POST /api/v1/rifa/{id}/bilhetes/venda-manual` — Vendedor/Admin registram venda a Comprador cadastrado exigindo confirmação de recebimento.
- `POST /api/v1/rifa/{id}/reservas/{reserva_id}/cancelar` — cancelar reserva ativa.
- `GET /api/v1/rifa/compradores?search=nome` — busca limitada a 20 compradores ativos para a venda manual; somente Vendedor/Admin.

A validação de concorrência usa bloqueio pessimista na Rifa antes de operações de reserva e venda. Para testá-la efetivamente, o CI usa PostgreSQL (SQLite não comprova FOR UPDATE).

**Regras:** quantidade fixa após publicação; preço alterável até a primeira venda, depois imutável; prazo vencido bloqueia novas vendas/reservas mas pode ser prorrogado pelo dono/Admin; Vendedor não exclui rifa com vendas; Admin pode excluir logicamente preservando histórico; comprador escolhe números sem limite por rifa.

O frontend correspondente está na branch `feature/rifas-bilhetes` de `luizbiano/sysRifas_Front`. Consulte o roteiro de homologação `docs/HOMOLOGACAO_RIFAS_BILHETES.md` nesse repositório.
