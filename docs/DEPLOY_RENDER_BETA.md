# SysRifas — publicação beta no Render

**Escopo:** ambiente novo, para testes com usuários convidados. Não migra dados locais e não deve receber pagamentos reais, distribuição real de prêmios ou cadastros sensíveis sem revisão jurídica e de segurança.

## Arquitetura

Dois repositórios GitHub:

- Backend: `luizbiano/sysRifas`, arquivo raiz `render.yaml`. Blueprint cria **Web Service FastAPI** (`sysrifas-beta-api`) e PostgreSQL separado (`sysrifas-beta-db`), ambos inicialmente `free`. A aplicação instala `requirements.txt`, executa `alembic upgrade head` e inicia Uvicorn usando a porta do Render.
- Frontend: `luizbiano/sysRifas_Front`, arquivo raiz `render.yaml`. Blueprint cria **Static Site** (`sysrifas-beta-web`), compilado com Vite e fallback SPA, apontando para a API pública pela variável de build `VITE_API_BASE_URL`.
- Rotina de cortes: não é mantida ativa automaticamente por um Static Site ou Web Service gratuitos. Durante a homologação, o **Administrador** utiliza o botão `Processar cortes` da Central de apuração. Para produção, provisionar um processo de worker/cron adequado, com alertas e tratamento de falhas.
- Render Postgres free: **expira após 30 dias, sem backup gerenciado**; não usar como fonte de dados permanente.

## Ordem de implantação

### 1. Conectar GitHub ao Render

No painel Render: **New → Blueprint** (em vez de Private Service; este último não expõe API publicamente).

1. Escolha `luizbiano/sysRifas`, branch `main`, e `render.yaml` na raiz.
2. Verifique os recursos **sysrifas-beta-api** e **sysrifas-beta-db** e confirme o plano escolhido.
3. Informe as variáveis sensíveis no próprio Render, jamais no GitHub/ChatGPT.
4. Clique **Deploy Blueprint**.

**Variáveis da API:**

| Variável | Origem | Observação |
|---|---|---|
| `DATABASE_URL` | Referência automática ao banco criado pelo Blueprint | Interna; não copiar senha |
| `JWT_SECRET_KEY` | Gerada pelo Render | Chave aleatória; nunca publicar |
| `SYS_USER_ADMIN` | E-mail escolhido para primeiro Admin | Configuração obrigatória para criar o usuário inicial; se vazio, nenhuma conta é criada |
| `MAILERSEND_API_KEY` | Segredo configurado pelo usuário | API Key válida do MailerSend |
| `MAILERSEND_FROM_EMAIL` | Endereço remetente validado no MailerSend | Obrigatório para envio de senha inicial |
| `CORS_ORIGINS` | URL HTTPS exata do site frontend (após criá-lo) | Não usar `*`; ex.: `https://seu-site.onrender.com` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | Já configurado pelo Blueprint |

**ATENÇÃO: bootstrap do Admin.** Ao iniciar com `SYS_USER_ADMIN`, o sistema cria a conta inicial e solicita o envio da senha aleatória pelo MailerSend. Se o MailerSend ainda não estiver configurado ou validado, o serviço poderá falhar ao iniciar. Ajuste o MailerSend primeiro. A senha não é exibida em logs. Não use uma senha fixa embutida em código. Se já houver Admin `001` no novo banco com outro e-mail, o bootstrap impedirá o início.

Após publicar a API, verifique `https://<backend-gerado>.onrender.com/health` → `{"status":"ok"}`. A URL efetiva é criada pelo Render; não presuma o nome do hostname.

### 2. Publicar frontend

No Render: **New → Blueprint**, escolha `luizbiano/sysRifas_Front`, branch `main` e `render.yaml`.

Configure `VITE_API_BASE_URL` com a **URL HTTPS completa do backend**, sem barra final e **sem** `/api/v1`.

Confirme o Blueprint. O endereço do site é gerado pelo Render.

Volte ao serviço backend, em **Environment**, e configure `CORS_ORIGINS` com o endereço HTTPS completo do frontend (sem barra final). Salve e faça redeploy se solicitado. Não use `*` em aplicações com autenticação.

`VITE_API_BASE_URL` é lida pelo Vite **no build**. Qualquer modificação exige novo deploy/build do Static Site.

### 3. Verificações de aceite

1. API responde `/health` com `200`.
2. Frontend carrega por HTTPS e não apresenta falhas de CORS no console.
3. Admin acessa com a senha provisória recebida via MailerSend e altera a senha no primeiro login.
4. Admin cria uma extração de teste e vendedor cadastra/publica uma Rifa de teste.
5. Testar listagem de bilhetes, reservas, venda simulada e permissão por perfil.
6. Admin testa o fluxo `Central de apuração → Processar cortes → Registrar resultado manual de TESTE → Simular apuração`.
7. Verificar bloqueio de venda fora do prazo, idempotência, histórico, política de acesso e logs.
8. Testar com usuários convidados e **dados fictícios**; revisar autorização legal aplicável antes de realizar rifas ou sorteios com dinheiro e prêmios reais.

## Operação e custos

- Plano Free: a API pode hibernar após 15 min de inatividade, e o primeiro acesso terá demora; o banco Free tem prazo de 30 dias e não possui backup gerenciado. Para beta persistente, mudar para banco pago com backup e avaliar Web Service pago.
- A conta gratuita de API e o Static Site não iniciam um worker persistente para processamento automático de cortes. O botão administrativo executa o job em uma chamada HTTP quando necessário.
- Render não importa seu banco local automaticamente. Um ambiente novo é deliberado; migrar dados requer exportação, saneamento, backup e importação controlada posteriormente.
- Não incluir `.env`, JWT, segredo MailerSend ou URLs de conexão do banco nos commits.
- Não usar ambientes de teste para movimentação financeira real ou entrega de prêmios.
- `SYS_USER_ADMIN` e MailerSend devem ser configurados **antes** de considerar a API operacional. O novo banco não possui usuários existentes.

## Diagnóstico de falhas

| Sintoma | Verificar |
|---|---|
| Backend não inicializa | Logs do Blueprint/API, `DATABASE_URL`, migração Alembic, configuração MailerSend e `SYS_USER_ADMIN` |
| API `/health` responde, mas login falha | Usuário bootstrap, e-mail de senha temporária, alteração obrigatória de senha |
| Frontend sem conexão com API | `VITE_API_BASE_URL` definida no build, redeploy Static Site |
| Console informa erro CORS | `CORS_ORIGINS` na API com origem exata do frontend |
| API lenta no primeiro acesso | Hibernação do plano Free |
| Cortes não rodam sozinhos | Acionamento manual da Central ou implantação de worker/cron pago |
| Erros após 30 dias | Expiração do PostgreSQL Free; revisar plano e backup |
