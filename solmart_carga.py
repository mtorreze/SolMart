"""Ejecuta la carga programada y deja su resultado en un registro local."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from solmart_piloto import cargar


def main():
    proyecto = Path(__file__).resolve().parent
    carpeta_logs = proyecto / "logs"
    carpeta_logs.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(carpeta_logs / "carga.log", maxBytes=1_000_000,
                                backupCount=3, encoding="utf-8"),
        ],
    )
    try:
        cantidades = cargar(proyecto / "datos_solmart", omitir_si_igual=True)
    except Exception:
        logging.exception("Carga fallida. Los cambios en SQLite se revirtieron.")
        return 1
    if cantidades is None:
        logging.info("Sin cambios en las tres fuentes.")
    else:
        logging.info("Carga completada. Ventas=%s, inventario=%s, compras=%s", *cantidades)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
