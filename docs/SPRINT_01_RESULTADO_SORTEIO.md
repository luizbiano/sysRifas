# SysRifas — Resultado e Sorteio · Sprint 01

Status: implementado em `feature/resultado-sorteio` para homologacao; nao integrar em `main` antes de revisar.

## Escopo entregue

- Alembic `0006_resultado_sprint01`: tabelas `extracao` e `rifa_premio`, referencia de extracao na Rifa e contador de reservas por Premio.
- Catalogo de extracoes futuras, com modalidades PPT, PTM, PT, PTV, PTN e COR.
- Cadastro de Rifa vinculada a uma extracao futura e com 1 a 5 posicoes premiadas.
- Quantidades permitidas para novas Rifas com extracao: 10, 20, 25, 100, 1000, 10000.
- Um premio cadastrado por posicao, com a possibilidade de reutilizar o mesmo cadastro se houver unidades suficientes.
- Estoque de unidades dos premios reservado em transacao no momento da **publicacao**, nao no rascunho.
- Exclusao de Rifa sem venda libera somente as unidades que haviam sido reservadas.
- API de consulta de premios por posicao; separacao de permissoes entre Admin/Vendedor/Comprador.
- Backfill da primeira posicao para Rifas legadas; referencia de extracao opcional apenas para registros historicos.
- Testes automatizados para quantidades permitidas, validacao de posicoes, propriedade dos premios, estoque e liberacao.
- Frontend: selecao de extracao, modalidades e premios por posicao no formulario; cadastro de extracoes por Admin.

## Endpoints

- `GET /api/v1/extracao/`: listar extracoes futuras (usuario autenticado)
- `POST /api/v1/extracao/`: cadastrar extracao futura (Admin)
- `POST /api/v1/rifa/`: criar Rifa com `id_extracao`, `quantidade_premiacoes` e `premiacoes`
- `GET /api/v1/rifa/{id}/premiacoes`: consultar posicoes e quantidade reservada
- `POST /api/v1/rifa/{id}/publicar`: reservar unidades dos premios, gerar bilhetes e publicar em transacao

Exemplo de request de Rifa:

```json
{
  "titulo": "Rifa de homologacao",
  "id_premio": "UUID-PREMIO-1",
  "id_extracao": "UUID-EXTRACAO",
  "quantidade_premiacoes": 2,
  "premiacoes": [
    {"posicao": 1, "id_premio": "UUID-PREMIO-1"},
    {"posicao": 2, "id_premio": "UUID-PREMIO-2"}
  ],
  "quantidade_bilhetes": 25,
  "valor_bilhete": 5.00,
  "data_encerramento": "2026-12-10T12:00:00Z"
}
```

O encerramento comercial deve ocorrer ate o horario da extracao (UTC no transporte; PostgreSQL armazena UTC sem timezone).

## Como validar

1. Atualize backend e frontend para `feature/resultado-sorteio` (sem atualizar a `main`).
2. Execute `docker compose up -d --build` e `docker compose run --rm api alembic upgrade head`, adaptando ao diretorio do seu compose.
3. Como Admin, cadastre uma extracao futura via Swagger ou interface.
4. Como Vendedor, cadastre dois Premios disponiveis e crie uma Rifa de 25 numeros com duas premiacoes.
5. Confirme que no rascunho os premios ainda nao possuem unidades reservadas.
6. Publique e confira que as duas posicoes foram reservadas e que 25 bilhetes foram gerados.
7. Tente publicar novamente: espera-se HTTP 409.
8. Tente utilizar o mesmo Premio em mais posicoes que seu saldo: espera-se HTTP 409.
9. Exclua uma Rifa sem vendas e confirme a liberacao das reservas dos premios.
10. Confirme que Rifas previamente existentes continuam consultaveis.

## Registro de homologação funcional

| Teste | Cenário | Situação |
|---|---|---|
| H01 | Administrador cadastra uma extração na tela independente Administração → Modelo de dados → Extrações | **Aprovado — confirmado pelo usuário** |
| H02 | Vendedor cria uma Rifa vinculada à extração previamente cadastrada pelo Administrador | **Aprovado — confirmado pelo usuário** |
| H03 | Rifa de 25 números com duas posições premiadas: confirmar que o rascunho não reserva unidades | **Aprovado — confirmado pelo usuário** |
| H04 | Publicação: gerar 25 bilhetes e reservar uma unidade por posição premiada | **Aprovado — confirmado pelo usuário** |
| H05 | Segunda tentativa de publicação retorna HTTP 409 | **Aprovado — confirmado pelo usuário** |
| H06 | Bloqueio de premiações acima do saldo | **Aprovado — confirmado pelo usuário** |
| H07 | Exclusão sem vendas libera unidades reservadas | **Aprovado — confirmado pelo usuário** |
| H08 | Compatibilidade com Rifas anteriores | **Aprovado — confirmado pelo usuário** |

**Homologação funcional da Sprint 01 concluída: H01 a H08 aprovados conforme confirmações do usuário.** Os testes H05 a H08 foram confirmados em conjunto.

## Compatibilidade e limites

- Rifas existentes nao recebem extracao retroativa nem sao apuradas nesta Sprint.
- O campo legado `rifa.id_premio` continua preenchido com o primeiro premio por compatibilidade.
- As unidades de produtos ja sao baixadas ao criar um Premio; a nova reserva distribui **unidades do Premio**, e nao debita novamente o Produto.
- A edicao de posicoes ou da extracao de um rascunho ainda nao foi adicionada: caso precise alterar essa configuracao, exclua o rascunho e cadastre novamente.
- O frontend permite cadastrar extracoes individuais; calendario recorrente, fontes independentes, reprogramacao e worker serao desenvolvidos depois.
- Nenhuma integracao externa real, sorteio ou pagamento automatico foi habilitado.
- A operacao comercial com resultados externos depende de fontes autorizadas e enquadramento juridico.

## CI

Backend: `python -m alembic upgrade head`, `pytest` e testes PostgreSQL de concorrencia.
Frontend: `npm run build` (TypeScript e Vite).
