# Homologação local — Federal, importação e cards (08/12/2026)

## Preparação

Em dois terminais, use as branches `feature/melhorias-extracoes-rifas-202612` **dos dois repositórios**, sem fazer merge na main.

**Backend** (diretório `sysRifas/api/src`):

```powershell
git fetch origin
git switch --track origin/feature/melhorias-extracoes-rifas-202612
cd api/src
docker compose up --build -d
docker compose run --rm api alembic upgrade head
docker compose up -d --force-recreate api
docker compose exec api python -m pytest -q
```

Se a branch local já existir, use `git switch feature/melhorias-extracoes-rifas-202612` e `git pull --ff-only` em vez de `--track`. Não execute `docker compose down -v`, pois isso exclui dados do PostgreSQL local.

**Frontend** (diretório `sysRifas_Front`):

```powershell
git fetch origin
git switch --track origin/feature/melhorias-extracoes-rifas-202612
npm install
npm run build
npm run dev
```

Acesse http://localhost:5173 e a API Swagger em http://localhost:8000/docs.

## Casos para testar

1. **FED / Loteria Federal:** como Admin, abra Extrações > Nova extração e selecione `FED`. Cadastrar uma quarta-feira a partir das 20h e um domingo a partir das 11h (Brasília) deve funcionar. Dia fora da grade, quarta antes das 20h e domingo antes das 11h devem retornar erro de validação. Não há geração automática de calendário.
2. **Carga de Extrações:** Extrações > Baixar template. Preencha horários ISO 8601 com offset (por exemplo `2027-01-06T20:00:00-03:00`), modalidade FED e timezone America/Sao_Paulo; use Carga massiva. Confirme inclusões e rejeição integral quando houver uma linha inválida ou duplicada.
3. **Carga de Resultados:** Resultados de extrações > Baixar template. Selecione ID de extração que já tenha ocorrido, informe 5 a 7 milhares de quatro dígitos (preserve zeros à esquerda). Carga massiva deve salvar como `TESTE`, sem apurar ou liberar prêmios. IDs inexistentes/futuros e resultados repetidos devem cancelar toda a planilha.
4. **Carga de Rifas:** Rifas e bilhetes > Baixar template (Admin). Informe IDs já cadastrados de vendedor, prêmio principal e extração futura, título, quantidade (10, 20, 25, 100, 1000 ou 10000), valor, encerramento em ISO com offset e reserva em minutos. Carga massiva deve criar **rascunhos**, uma premiação principal por linha, sem publicar nem vender bilhetes. Um ID inválido deve provocar rollback.
5. **Imagens:** configure `imagem_url` HTTPS no Produto associado ao prêmio principal; confirme a foto no card da lista e no cabeçalho do detalhe da rifa para Admin, Vendedor e Comprador autorizado.
6. **Preço:** confira valor do bilhete em destaque no card (negrito e fonte maior), inclusive em tela pequena.
7. **Regressão:** verifique login, criação manual de extração, importação antiga de Produtos/Prêmios, publicação e venda já existentes.

**Limites**: até 500 linhas e 2 MB por arquivo; somente Admin importa; carga `INSERT-only`, sem alterações de registros existentes; não subir no Render antes da homologação.
