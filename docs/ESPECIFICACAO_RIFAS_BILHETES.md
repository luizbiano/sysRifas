# SysRifas — Especificação funcional e técnica: Rifas e Bilhetes

**Status:** especificação para implementação, com regras comerciais aprovadas em 03/12/2026.  
**Escopo:** criação, publicação, prorrogação, catálogo e grade de bilhetes, reservas, vendas manuais, indicadores e auditoria. **Resultado e integração de pagamento não são implementados nesta fase.**

## 1. Decisões de negócio aprovadas

1. Uma Rifa contém **um Prêmio** nesta fase.
2. O Vendedor informa a **quantidade de bilhetes**; o sistema gera os números de **1 até N** automaticamente.
3. Depois de publicada, a quantidade de bilhetes é imutável.
4. O preço do bilhete pode ser alterado **somente enquanto a Rifa não tiver qualquer venda confirmada** (inclusive se já publicada); depois da primeira venda, fica bloqueado.
5. Prazo de reserva configurável, padrão **15 minutos**.
6. A reserva de vários bilhetes é **atômica**: todos são reservados, ou nenhum.
7. Vendedor pode selecionar um bilhete, escolher um **Comprador cadastrado** e confirmar o recebimento para marcá-lo como **VENDIDO**, com auditoria.
8. Preparar integração futura de pagamentos; **não integrar gateway agora**.
9. O Vendedor só pode cancelar/excluir logicamente Rifa sem vendas; **Rifa com vendas somente o Admin** pode excluir logicamente, preservando dados históricos.
10. O Comprador escolhe seus números numa grade visual semelhante à escolha de assentos; sem limite de bilhetes por comprador.
11. UUID interno, código amigável para Rifa e número amigável para Bilhete.
12. Ao chegar a data/hora final, novas reservas e vendas ficam bloqueadas; **Vendedor responsável ou Admin** pode prorrogar para uma data futura e continuar vendendo. Prorrogação mantém quantidade, preço já bloqueado e histórico de vendas.

## 2. Modelo relacional proposto

### 2.1 `rifa` — tabela nova

| Coluna | Tipo | Regras |
|---|---|---|
| id | VARCHAR(36) | PK UUID, mesmo padrão de Produto/Prêmio |
| codigo | VARCHAR(24) | UNIQUE, código curto amigável, gerado pelo servidor |
| id_vendedor | VARCHAR(3) | FK usuario.id, NOT NULL, dono |
| id_premio | VARCHAR(36) | FK premio.id, NOT NULL; um prêmio por rifa |
| titulo | VARCHAR(120) | NOT NULL |
| descricao | TEXT | Opcional |
| quantidade_bilhetes | INTEGER | NOT NULL, > 0, imutável após publicar |
| valor_bilhete | NUMERIC(12,2) | NOT NULL, > 0 |
| status | VARCHAR(20) | RASCUNHO / ATIVA / ENCERRADA / FINALIZADA; FINALIZADA reservada para Resultado |
| data_inicio | TIMESTAMP | Opcional; publicação exige data de início válida |
| data_encerramento | TIMESTAMP | NOT NULL ao publicar; precisa ser futura na publicação ou prorrogação |
| data_publicacao | TIMESTAMP | Definida na primeira publicação |
| primeira_venda_em | TIMESTAMP | Opcional; serve de trava permanente do preço, sem depender de reversão posterior |
| reserva_minutos | INTEGER | NOT NULL, padrão 15, > 0; política configurável |
| campos de AuditModel | — | dt_inclusao, dt_modificacao, usr_inclusao, usr_modificacao, fl_delete, dt_delete, usr_delete |

**Integridade:** o Prêmio e a Rifa devem ter o mesmo `id_vendedor`; o Prêmio deve estar `DISPONIVEL` antes do vínculo. Ao vincular, alterar o status do Prêmio para `VINCULADO` atomicamente. Não permitir reutilizar simultaneamente um prêmio por duas rifas não excluídas. Excluir/cancelar rifa sem vendas só desvincula o prêmio se o processo não o tiver utilizado; os movimentos devem preservar o saldo já comprometido no cadastro de Prêmios.

### 2.2 `bilhete` — tabela nova

| Coluna | Tipo | Regras |
|---|---|---|
| id | VARCHAR(36) | PK UUID |
| id_rifa | VARCHAR(36) | FK rifa.id, NOT NULL, indexado |
| numero | INTEGER | NOT NULL, de 1 a quantidade da Rifa |
| status | VARCHAR(16) | DISPONIVEL / RESERVADO / VENDIDO |
| id_comprador | VARCHAR(3) | FK usuario.id; preenchido para vendido e quando reservado por comprador |
| reservado_em | TIMESTAMP | Opcional |
| reserva_expira_em | TIMESTAMP | Opcional |
| vendido_em | TIMESTAMP | Opcional |
| venda_origem | VARCHAR(16) | Opcional: MANUAL / ONLINE (ONLINE preparada, sem integração nesta etapa) |
| id_vendedor_confirmacao | VARCHAR(3) | FK usuario.id, opcional; obrigatório em venda manual |
| campos de AuditModel | — | Auditoria e exclusão lógica |

**Índices/constraints:** UNIQUE(id_rifa, numero); índice (id_rifa, status); índice (id_comprador, status); status restrito aos três valores. Os bilhetes são gerados em transação na **publicação** da Rifa (não no rascunho), com números naturais 1..N. Não renumerar bilhetes publicados.

### 2.3 `rifa_prorrogacao` — histórico dedicado (recomendado)

id UUID; id_rifa FK; data_encerramento_anterior; data_encerramento_nova; usuario_responsavel FK; data_operacao; motivo opcional. Mantém trilha imutável de prorrogações, além do AuditModel da Rifa.

### 2.4 Reserva em lote / Compra futura

Para preservar atomicidade e preparar pagamento de vários bilhetes, prever `reserva_id` UUID agrupador nos bilhetes e, preferencialmente, tabela `reserva_bilhete`/entidade Reserva em iteração seguinte. Nesta fase, **adotar uma tabela `reserva`** com id UUID, id_rifa, id_comprador, status (ATIVA/EXPIRADA/CONFIRMADA/CANCELADA), criado_em, expira_em e auditoria. O bilhete guarda `id_reserva` FK opcional. Isso evita reserva parcial, facilita expiração em lote e futura Compra/Pagamento.

**Venda manual** cria registro audível de evento de venda com identificador e usuário confirmador; não criar uma tabela de Pagamento fictícia.

## 3. Transições e invariantes

### Rifa

- `RASCUNHO → ATIVA`: publicar. Validar Prêmio disponível e do mesmo dono, quantidade > 0, preço > 0, data final futura; gerar **exatamente N bilhetes** em transação única.
- `ATIVA` dentro do prazo: permite seleção/reserva e venda.
- `ATIVA` com prazo vencido: mantém status ATIVA, mas bloqueia novas reservas e vendas; prorrogação por dono/Admin desbloqueia.
- `ATIVA → ENCERRADA`: quando todos os bilhetes estão VENDIDOS (não contar RESERVADOS). Não iniciar sorteio aqui.
- `ENCERRADA → FINALIZADA`: **fora do escopo**, quando a entidade Resultado for implementada.
- `RASCUNHO/ATIVA → exclusão lógica`: Vendedor só se não existir histórico de venda; Admin pode mesmo havendo venda; nunca apagar bilhetes/histórico fisicamente.
- Não permitir prorrogar rifa excluída ou já encerrada por todos vendidos; prorrogar exige nova data > horário atual e > data anterior (aumento efetivo do prazo).

### Bilhete

- `DISPONIVEL → RESERVADO`: comprador autenticado, lote atômico, prazo vigente, Rifa ATIVA.
- `RESERVADO → DISPONIVEL`: reserva expirou ou foi cancelada; limpar ocupação ativa do número, mantendo histórico da reserva.
- `RESERVADO → VENDIDO`: confirmação válida e não expirada; integração financeira posterior.
- `DISPONIVEL → VENDIDO`: venda manual por Vendedor dono ou Admin, após escolha de comprador cadastrado e confirmação de recebimento.
- Não permitir venda de número reservado a outro comprador, nem venda duplicada.
- Uma única operação deve atualizar Bilhete(s), Reserva/evento de venda, `rifa.primeira_venda_em` (se ainda vazio) e eventual encerramento automático.

### Concorrência e expiração

- Todas as verificações de disponibilidade e transições devem ocorrer no **backend dentro de transação** com locks/condições atômicas (PostgreSQL; `SELECT ... FOR UPDATE` e ordem estável de locks para lotes).
- Se qualquer bilhete do lote não estiver disponível, devolver **409** e não reservar nenhum.
- Comparar prazo de expiração com horário do servidor/banco em UTC (convenção atual do projeto: timestamps UTC sem timezone no ORM).
- Não depender apenas de rotina agendada para expiração: tratar reservas vencidas ao consultar/selecionar e liberar com rotina idempotente.
- A grade pode retornar `RESERVADO` quando houver reserva ativa e bloquear seleção; nunca revelar outros compradores ao público.
- Inserção de eventos de venda e atualização de status na mesma transação.

## 4. Contratos REST sugeridos — prefixo `/api/v1`

### Rifa

| Método | Rota | Função |
|---|---|---|
| GET | `/rifa/` | Listar conforme perfil (Admin todas; Vendedor próprias; Comprador publicadas) |
| GET | `/rifa/page?offset=0&limit=50` | Paginação no contrato Page já existente |
| GET | `/rifa/{id}` | Obter detalhamento, respeitando perfil |
| POST | `/rifa/` | Criar RASCUNHO; Vendedor/Admin |
| PUT | `/rifa/{id}` | Alterar dados permitidos; restrições por status e primeira venda |
| POST | `/rifa/{id}/publicar` | Validar e gerar N bilhetes atomicamente |
| POST | `/rifa/{id}/prorrogar` | Corpo: `nova_data_encerramento`, `motivo?` |
| DELETE | `/rifa/{id}` | Exclusão lógica com permissão conforme histórico de vendas |
| GET | `/rifa/{id}/indicadores` | Total, disponível, reservado, vendido, arrecadação confirmada |

### Bilhete

| Método | Rota | Função |
|---|---|---|
| GET | `/rifa/{id}/bilhetes?offset=0&limit=100` | Grade numerada + estados; sem dados privados de terceiros |
| POST | `/rifa/{id}/bilhetes/reservar` | Corpo: `numeros: [1,2,...]`; comprador autenticado, operação atômica |
| POST | `/rifa/{id}/bilhetes/venda-manual` | Corpo: `numeros: [1,...], id_comprador, recebimento_confirmado: true`; dono/Admin |
| POST | `/rifa/{id}/reservas/{reserva_id}/cancelar` | Cancelamento da própria reserva/dono conforme política |
| GET | `/rifa/{id}/bilhetes/{numero}` | Detalhes públicos ou administrativos conforme perfil |

**Padrões:** erros FastAPI 400/403/404/409/422 com mensagens em pt-BR; 201 para criação, 204 para exclusão; respostas paginadas `Page` como entidades existentes. O id numérico visível é local à rifa; não expor UUID de ligação na interface.

## 5. Frontend — escopo mínimo

- Vendedor/Admin: tela Minhas Rifas / Rifas, criar e editar, selecionar prêmio próprio DISPONIVEL, publicar, prorrogar prazo, visualizar indicadores e grade, confirmar venda manual selecionando comprador pelo buscador.
- Comprador: catálogo de Rifas ATIVAS dentro do prazo, grade de bilhetes com cores/status, seleção múltipla, reserva por lote e temporizador. Não exibir opção de confirmação de pagamento enquanto não houver fluxo financeiro implementado.
- Comprador não pode abrir telas administrativas; Vendedor só acessa rifas/bilhetes próprios; Admin opera todas.
- Exibição do código amigável e números preenchidos com zeros é somente visual (o número armazenado é INTEGER).

## 6. Critérios de aceite e testes obrigatórios

1. Criar rascunho e publicar gera exatamente N bilhetes numerados 1..N; segunda publicação não duplica números.
2. Vendedor A não consegue criar/editar/vender bilhetes em Rifa do Vendedor B, incluindo acesso direto via API.
3. Prêmio de outro vendedor ou já vinculado é rejeitado; uma rifa não pode competir pelo mesmo Prêmio.
4. Quantidade imutável depois de publicar; preço editável após publicar somente antes da primeira venda; preço não pode mudar depois.
5. Seleção de vários números atômica; lote misto com número indisponível falha inteiro com 409.
6. Reservas expiram no tempo configurado (padrão 15m) e liberam os números; chamadas repetidas não duplicam transições.
7. Dois compradores concorrentes não conseguem reservar/vender o mesmo número.
8. Venda manual exige comprador existente e `recebimento_confirmado=true`, gera auditoria e altera o status para VENDIDO.
9. Nenhuma venda/reserva nova ocorre após vencimento; prorrogação por dono/Admin restaura operação e grava histórico.
10. Vendedor não exclui Rifa com vendas; Admin pode fazer exclusão lógica sem destruir histórico e sem reabrir números.
11. Comprador não acessa dados privados de reservas/vendas de outros compradores.
12. Todos vendidos encerra Rifa; RESERVADOS não contam como vendidos.

## 7. Integração com o repositório existente

- Seguir `app/controller` → `app/service` → `app/data`, SQLAlchemy, schema Pydantic e `AuditModel`.
- Reutilizar `require_active_session`, `catalogo_access`, `Page` e convenção de perfis `001` Admin, `002` Vendedor, `003` Comprador.
- Nova revisão Alembic proposta: `0005_rifas_bilhetes`, sobre `0004_produtos_premios`.
- Backend deve validar todas as regras: controles de UX no frontend nunca são substitutos de autorização/locking no Service.
- Preservar `main` até testes automatizados e homologação desta etapa; desenvolver em `feature/rifas-bilhetes`.

## 8. Limites e premissas explícitos

- **Entidade Resultado/sorteio não implementada.** `FINALIZADA` é status futuro.
- **Gateway/Pagamento não implementado.** Reserva do comprador não é venda e não gera recibo. A confirmação de venda, nesta fase, é manual pelo vendedor autorizado.
- Prazo pode ser prorrogado pelo Vendedor dono/Admin; **não reduzir prazo** pelo endpoint de prorrogação.
- Uma Rifa publicada sem vendas que vencer pode ser prorrogada normalmente.
- Regras de conformidade legal/regulatória para operação real devem ser avaliadas antes de receber pagamentos ou realizar sorteios.
