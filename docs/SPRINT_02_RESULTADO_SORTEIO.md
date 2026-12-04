# SysRifas — Resultado e Sorteio · Sprint 02

**Situação:** código preparado para homologação na branch `feature/resultado-sorteio`. Não integrar na `main` antes de homologar.

## Escopo técnico entregue

- Migração Alembic `0007_resultado_sprint02`: status independente de apuração, histórico de reprogramações, cabeçalhos e posições de **simulações** de apuração, com restrições de unicidade.
- Retrocompatibilidade: Rifas da Sprint 01 já publicadas recebem `apuracao_status=AGUARDANDO_CORTE` na migração. Rifas legadas sem extração permanecem sem estado de apuração.
- Fórmula determinística da milhar para 10, 20, 25, 100, 1.000 e 10.000 bilhetes; valores terminados em zero mapeiam ao último bilhete/grupo.
- Apuração independente de até cinco posições, preservando repetições do bilhete vencedor.
- Controle transacional do horário de corte da extração, usando vendas confirmadas **antes** da data/hora UTC prevista.
- Reprogramação automática para o próximo sorteio programado, **independentemente da modalidade** com data futura em relação ao momento do processamento; histórico auditável por ocorrência.
- Quando não há próxima ocorrência cadastrada, situação `AGUARDANDO_CALENDARIO`, sem inventar datas e sem perda da referência original. O próximo ciclo conclui a reprogramação quando existir opção elegível.
- Rifa totalmente vendida no corte: `AGUARDANDO_RESULTADO`, sem alterar sua extração mesmo se a fonte atrasar.
- Extração cancelada: reprogramação mesmo que a Rifa esteja totalmente vendida, desde que haja próxima ocorrência cadastrada.
- Worker isolado, com intervalo configurável e repetição segura. Também há endpoint administrativo de execução manual para homologação.
- Simulação apenas por Administrador após o corte e a confirmação de todas as vendas; resultados salvos com marca `SIMULADO`, sem publicação, pagamento, baixa ou entrega de prêmios.
- Frontend: exibição de status da apuração, histórico das mudanças, formulário de simulação administrativa e botão administrativo para processar cortes.

## API

| Método | Endpoint | Acesso | Finalidade |
|---|---|---|---|
| POST | `/api/v1/resultado/processar-cortes` | Admin | Executar ciclo de cortes no horário atual |
| GET | `/api/v1/resultado/rifa/{rifa_id}/historico` | Usuários autorizados a consultar a Rifa | Consultar reprogramações |
| POST | `/api/v1/resultado/rifa/{rifa_id}/simular` | Admin | Gravar uma apuração **SIMULADA**, somente após elegibilidade |
| GET | `/api/v1/resultado/rifa/{rifa_id}/simulacao` | Admin | Consultar a última simulação |

Exemplo de entrada:

```json
{ "milhares": ["2959", "3456", "7595", "8076", "3513"] }
```

Uma Rifa de 20 bilhetes com duas premiações gerará os bilhetes `12` e `12`, concedendo duas posições ao mesmo bilhete (na simulação, não na publicação real).

## Ativação do worker

O processamento de cortes não é executado automaticamente pelo processo HTTP FastAPI. É necessário **iniciar um worker separado** com acesso ao mesmo banco:

```bash
cd api/src
python -m alembic upgrade head
python -m app.jobs.resultado_worker --interval 60
```

Para uma rodada única de teste:

```bash
python -m app.jobs.resultado_worker --once
```

**Importante:** o repositório não contém definição de Docker Compose. Adicione o processo worker à infraestrutura do ambiente de homologação/produção antes de considerar a reprogramação operacionalmente automática. Não execute múltiplas instâncias sem realizar testes de concorrência com o PostgreSQL. O job não conecta a provedores de resultados reais.

## Roteiro de homologação

| Teste | Cenário | Status |
|---|---|---|
| H09 | Calcular a correspondência das milhares nas seis quantidades de bilhetes, inclusive zeros | **Aprovado — conferência manual das seis quantidades (milhar 2959)** |
| H10 | Uma mesma milhar/intervalo resultar no mesmo bilhete em duas posições | **Aprovado — bilhete 6 contemplado na 2ª e 4ª posições (teste manual)** |
| H11 | Rifa totalmente vendida antes do corte aguardar o resultado sem reprogramação | **Aprovado — R-F7EB8063A095 ENCERRADA / AGUARDANDO_RESULTADO, extração PT 14h preservada** |
| H12 | Rifa com bilhetes pendentes após o corte mudar para o próximo sorteio disponível (inclusive outra modalidade) | Aguardando homologação |
| H13 | Reprogramar novamente após nova extração não elegível, sem limite e com histórico | Aguardando homologação |
| H14 | Falta de próxima extração resultar em `AGUARDANDO_CALENDARIO` até o cadastro da próxima | Aguardando homologação |
| H15 | Admin simular cinco milhares depois do corte em Rifa elegível e receber posições acumulativas, sem publicação real | **Aprovado — simulação Admin: milhar 1695 → bilhete 5, comprador 002, sem publicação oficial** |
| H16 | Reexecutar corte e simulação sem gerar duplicações | Aguardando homologação |

Os testes unitários e de integração automatizados do CI são distintos da homologação funcional, que precisa de aprovação explícita.

## Restrição de segurança

Esta Sprint **não permite que a simulação gere ganhadores reais**. Não existe endpoint para lançar apurações reais, validar fontes, publicar resultados ou criar entregas. Esses fluxos permanecem bloqueados até a integração qualificada e as próximas sprints. A origem/cadastro de extrações em homologação não comprova autorização regulatória da operação.

## Extensão de homologação — cadastro manual de resultados

Criada a tela administrativa **Administração → Modelo de dados → Resultados de extrações**, com:

- Botão **Importar amostra 04/12**: grava uma única vez três registros de AMOSTRA (PPT, PTM e PT) da imagem fornecida pelo usuário. Conserva as **sete posições e grupos**, preserva os zeros à esquerda e guarda também o texto original quando veio com 3 dígitos (316, 328 ou 959). Como a imagem não informa o horário de cada resultado, **não vincula** amostras a extrações ou Rifas automaticamente.
- Botão **Cadastrar resultado**: permite ao Admin selecionar uma extração cadastrada no calendário, inclusive após seu horário, e digitar de cinco a sete milhares (quatro dígitos) com grupo opcional, por posição.
- Registros são persistidos como `TESTE`; requisições duplicadas para a mesma extração retornam HTTP 409. A API impede lançamentos antes da hora programada (HTTP 409), rejeita milhares inválidas (422) e restringe o acesso a Admin (403).
- **Não há alteração do status da extração nem disparo de apuração oficial ou de entrega.** O módulo é uma etapa preparatória para futura API e validação de duas fontes independentes. Para testes de contemplados, permanece disponível a simulação separada de apuração.

### Endpoints novos

- `GET /api/v1/extracao/admin`: lista as extrações passadas e futuras para seleção, exclusivamente Admin.
- `GET /api/v1/resultado-manual/`: lista os resultados cadastrados, exclusivamente Admin.
- `POST /api/v1/resultado-manual/`: salva resultado manual de teste após o horário de uma extração cadastrada, exclusivamente Admin.
- `POST /api/v1/resultado-manual/importar-amostra-2026-12-04`: importação idempotente da foto, exclusivamente Admin.

Migração incremental: **`0008_resultado_manual`**, preservando dados anteriores.

## Ajuste de visibilidade das extrações na interface

- Os cards de Rifas e a tela de detalhes agora exibem **modalidade, data e hora (Brasília)** da extração vinculada, além do estado legível de apuração.
- Uma consulta autenticada em lote `GET /api/v1/extracao/referencias?ids=...` recupera também extrações passadas, com acesso restrito às Rifas visíveis por perfil. O catálogo normal `GET /extracao/` segue voltado a extrações futuras.
- Em `AGUARDANDO_CALENDARIO`, a extração apresentada é explicitamente identificada como **última extração**, sem inventar próxima data. A mensagem orienta a cadastrar o próximo sorteio futuro (de qualquer modalidade) ou vincular manualmente a Rifa.
- Em `AGUARDANDO_RESULTADO`, a Rifa encerrada aparece elegível sem confundir vencimento comercial com pendência de resultado.
- A lista e o detalhe são recarregados a cada 30 segundos enquanto a aba está visível, ao ganhar foco e ao clicar em **Atualizar**, refletindo as alterações do worker.

### Registro dos testes de corte de 04/12/2026

Resultado informado pelo usuário: `{'avaliadas': 2, 'elegiveis': 1, 'reprogramadas': 0, 'aguardando_calendario': 1}`.

- **H11**: Rifa `R-F7EB8063A095` exibida com `ENCERRADA`, 10 de 10 vendidos e `AGUARDANDO_RESULTADO` (conferido pela captura de tela do usuário).
- **H12/H14**: a outra Rifa foi encaminhada a `AGUARDANDO_CALENDARIO`; não houve reprogramação porque o worker não encontrou uma próxima extração futura elegível. A comprovação visual da Rifa H12 e sua futura reprogramação ainda depende de validação após cadastrar nova ocorrência.

## Homologação da Rifa encerrada — visualização dos resultados de teste

A Rifa `R-F7EB8063A095` (PT, 04/12/2026 às 14h, 10 de 10 bilhetes vendidos)
permanece corretamente com status **comercial** `ENCERRADA` e status de apuração
`AGUARDANDO_RESULTADO`. Esses status não são contraditórios.

A amostra importada da foto foi persistida como `AMOSTRA` sem vínculo a
uma extração específica, já que a imagem não apresenta o horário individual.
Portanto, nenhuma apuração é criada automaticamente por essa importação.

A interface da Rifa permite agora, exclusivamente ao Admin, **selecionar de
forma explícita** um resultado de TESTE da mesma modalidade e data para
pré-preencher a simulação. A opção sem horário validado mostra um alerta
inequívoco. O botão **Simular apuração** continua sendo uma ação separada:
persiste o resultado `SIMULADO` e exibe as posições, mas não altera o
status comercial, não publica vencedores reais nem libera prêmios.

O fluxo de homologação é: abrir Rifa elegível como Admin → selecionar amostra
PT de 04/12 → conferir as cinco milhares → Simular apuração → verificar
bilhete contemplado e comprador. A escolha não afirma que a amostra pertence
à extração das 14h.

## Vinculação explícita de Rifa à próxima extração

**Requisito solicitado em homologação:** permitir ao Admin escolher e confirmar a nova extração diretamente na Central de apuração, em vez de depender do botão global de processamento de cortes.

Fluxo: selecionar a Rifa `R-A4A4DFB14394` com `AGUARDANDO_CALENDARIO` → cadastrar a próxima extração futura, como `PTV` ou `PTN`, caso não exista → selecionar em **Vincular Rifa à próxima extração** → confirmar → verificar `AGUARDANDO_CORTE`, novo `id_extracao` e histórico. Depois, prorrogar separadamente o prazo comercial e concluir os bilhetes pendentes antes do novo corte.

**Endpoint:** `POST /api/v1/resultado/rifa/{rifa_id}/vincular-extracao`

```json
{"id_extracao": "<UUID da próxima extração>"}
```

Somente Administrador, somente Rifa ativa em `AGUARDANDO_CALENDARIO`, somente a próxima extração **cronológica, programada e futura, de qualquer modalidade**; a troca entre modalidades é permitida, mas saltar uma extração anterior cadastrada não é. Operação transacional com bloqueio da Rifa, atualização do evento anterior do histórico (sem duplicação) e preservação do encerramento comercial. Duplicação ou estado inválido: HTTP 409; perfil não autorizado: HTTP 403. O botão **Processar cortes** continua disponível para operação automática global, mas não é necessário para esta vinculação manual.

## Operação exclusivamente pela interface — Central de apuração

Incluída no frontend a tela **Administração → Modelo de dados → Central de apuração** para Admin, reunindo:

1. Selecionar a Rifa e acompanhar indicadores e situação comercial/de apuração.
2. Cadastrar a próxima extração (qualquer modalidade) diretamente no formulário e usar **Processar cortes** para executar o endpoint administrativo sem terminal.
3. Se a Rifa foi reprogramada (`AGUARDANDO_CORTE` com extração futura), prorrogar o prazo de vendas por formulário, com justificativa e data até a próxima extração. O prazo **não é alterado automaticamente**.
4. Após o horário de corte, registrar **cinco milhares de TESTE** vinculadas à extração e executar **Simular apuração** quando a Rifa estiver `AGUARDANDO_RESULTADO`. Resultado já registrado é exibido sem permitir duplicação.
5. Apresentar as posições, os números contemplados e os compradores da simulação já salva.

**Regra preservada:** a Rifa `R-A4A4DFB14394` (`teste 2`) tinha 5 bilhetes vendidos de 10 na extração PT das 14h; logo, ela não pode ser contemplada pela extração anterior. Seu estado `AGUARDANDO_CALENDARIO` está correto. O operador deve cadastrar a próxima extração, processar a reprogramação, prorrogar explicitamente o encerramento comercial e garantir que todos os bilhetes sejam vendidos até o novo corte. Só então, após executar o corte e cadastrar as milhares, a opção de simulação será habilitada.

**Limite:** toda apuração continua sendo de **homologação**. Não há resultado oficial, consulta a fontes independentes, notificação ou entrega de prêmio. O usuário não precisa executar comandos no backend para essas operações administrativas, mas precisa atualizar o frontend na branch de feature para receber a nova tela.


## Regra revisada — sequência cronológica entre modalidades (04/12/2026)

O usuário esclareceu que `PPT`, `PTM`, `PT`, `PTV`, `PTN` e `COR` representam diferentes horários da sequência diária, e não modalidades fixas que precisem permanecer iguais. **Esta decisão substitui expressamente a regra anterior de reprogramar somente na mesma modalidade.**

- Ordenar todas as extrações cadastradas `PROGRAMADA` por `data_extracao`, independentemente da modalidade; selecionar a primeira que ainda esteja no futuro e após a referência anterior.
- Exemplo: uma Rifa pendente em `PT` passa para `PTV`; se ainda não vender todos os bilhetes no corte de `PTV`, passa para `PTN`; depois para `COR`; e depois para o primeiro horário futuro cadastrado.
- Horários informados pelo usuário são **aproximações de publicação dos resultados**, não uma autorização para criar extrações automaticamente: PPT ~09h20–09h30; PTM ~11h20–11h30; PT ~14h20–14h30; PTV ~16h20–16h30; PTN ~18h20–18h30 (sábado às vezes ~19h30–19h50, podendo não ocorrer em alguns dias); COR ~21h30. O motor usa **a data/hora programada cadastrada** em cada extração, que também define o corte comercial; não inventa ocorrências.
- A regra vale tanto para o worker automático quanto para o vínculo explícito do Admin. Histórico permanece completo e sem duplicações. A prorrogação comercial exige ação separada; nunca é feita silenciosamente.
- **Validação:** testes de transição PT→PTV e PTV→PTN, seleção cronológica sobre modalidade, proibição de pular a próxima extração, permissões e idempotência.

## Comandos para atualização

Backend:

```bash
git switch feature/resultado-sorteio
git pull --ff-only origin feature/resultado-sorteio
cd api/src
python -m alembic upgrade head
```

Frontend:

```bash
git switch feature/resultado-sorteio
git pull --ff-only origin feature/resultado-sorteio
npm install
npm run dev
```

**Não reinicializar banco nem executar comandos de remoção de volumes.**

### Evidência funcional complementar — H15

Em 04/12/2026, o usuário confirmou a simulação da Rifa `R-F7EB8063A095`: extração `PT` das 14h, 10 de 10 bilhetes vendidos; a primeira milhar `1695` produziu o bilhete `5`, comprador `002`, em posição `1`, com indicação `SIMULAÇÃO (NÃO OFICIAL)`. Os estados comerciais e de apuração permaneceram, respectivamente, `ENCERRADA` e `AGUARDANDO_RESULTADO`, como esperado.
