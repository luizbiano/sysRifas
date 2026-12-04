"""Worker isolado: python -m app.jobs.resultado_worker [--once] [--interval 60].

Nao captura resultados externos nem publica ganhadores; processa apenas
cortes e reprogramacoes. Execute em processo dedicado no ambiente.
"""
import argparse
import logging
import time

from app.core.database import SessionLocal
from app.service.resultado_service import ResultadoService

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("resultado_worker")


def run_once():
    total = {"avaliadas": 0, "elegiveis": 0, "reprogramadas": 0, "aguardando_calendario": 0}
    # Processar lotes ate esgotar candidatos que mudam de estado.
    # Pendencias de calendario permanecem na fila para proxima rodada.
    with SessionLocal() as db:
        total.update(ResultadoService.processar_cortes(db))
    log.info("Cortes processados: %s", total)
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    if args.interval < 10:
        parser.error("Intervalo minimo: 10 segundos")
    while True:
        try:
            run_once()
        except Exception:
            log.exception("Falha no processamento; nova tentativa no proximo ciclo")
            if args.once:
                raise
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
