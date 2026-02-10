#!/usr/bin/env python3
"""
Convierte el archivo Excel consolidado a base de datos SQLite
para que el SQL Agent pueda consultarlo.
"""

import sys
import logging
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
EXCEL_FILE = PROJECT_ROOT / "data" / "01_bronze" / "fact_eeff_consolidado.xlsx"
DB_DIR = PROJECT_ROOT / "data" / "02_silver"
DB_FILE = DB_DIR / "eeff.db"


def create_database():
    """
    Crea la base de datos SQLite desde el archivo Excel consolidado
    """
    logger.info("=" * 70)
    logger.info("CONVERSIÓN EXCEL → SQLite")
    logger.info("=" * 70)

    # Verificar que existe el archivo Excel
    if not EXCEL_FILE.exists():
        logger.error(f"[ERROR] No existe el archivo: {EXCEL_FILE}")
        logger.info("[INFO] Ejecuta primero: python etl/eeff_ingest.py")
        sys.exit(1)

    # Crear directorio para DB si no existe
    DB_DIR.mkdir(parents=True, exist_ok=True)

    # Leer Excel
    logger.info(f"[INFO] Leyendo archivo: {EXCEL_FILE}")
    df = pd.read_excel(EXCEL_FILE)
    logger.info(f"[INFO] Registros leídos: {len(df):,}")

    # Crear conexión SQLite
    engine = create_engine(f"sqlite:///{DB_FILE}")
    logger.info(f"[INFO] Creando base de datos: {DB_FILE}")

    # Cargar datos en tabla
    df.to_sql("fact_eeff", engine, if_exists="replace", index=False)
    logger.info("[OK] Tabla 'fact_eeff' creada exitosamente")

    # Crear índices para mejorar performance de consultas
    logger.info("[INFO] Creando índices...")
    with engine.connect() as conn:
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_periodo ON fact_eeff(periodo)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_entidad ON fact_eeff(entidad)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_tipo_eeff ON fact_eeff(tipo_eeff)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_concepto ON fact_eeff(concepto)"))
        conn.commit()
    logger.info("[OK] Índices creados")

    # Estadísticas
    with engine.connect() as conn:
        result = conn.execute(text("SELECT COUNT(*) as total FROM fact_eeff")).fetchone()
        total_rows = result[0]

        result = conn.execute(text("SELECT COUNT(DISTINCT entidad) as total FROM fact_eeff")).fetchone()
        total_entidades = result[0]

        result = conn.execute(text("SELECT COUNT(DISTINCT periodo) as total FROM fact_eeff")).fetchone()
        total_periodos = result[0]

    logger.info("=" * 70)
    logger.info("[OK] CONVERSIÓN COMPLETADA")
    logger.info(f"Base de datos: {DB_FILE}")
    logger.info(f"Total registros: {total_rows:,}")
    logger.info(f"Total entidades: {total_entidades}")
    logger.info(f"Total periodos: {total_periodos}")
    logger.info("=" * 70)


def show_schema():
    """
    Muestra el esquema de la base de datos
    """
    if not DB_FILE.exists():
        logger.error(f"[ERROR] Base de datos no existe: {DB_FILE}")
        return

    engine = create_engine(f"sqlite:///{DB_FILE}")

    logger.info("\n" + "=" * 70)
    logger.info("ESQUEMA DE LA BASE DE DATOS")
    logger.info("=" * 70)

    with engine.connect() as conn:
        # Obtener info de la tabla
        result = conn.execute(text("PRAGMA table_info(fact_eeff)")).fetchall()

        logger.info("\nTabla: fact_eeff")
        logger.info("-" * 70)
        for row in result:
            col_name = row[1]
            col_type = row[2]
            logger.info(f"  {col_name:<20} {col_type}")

        # Mostrar algunos registros de ejemplo
        logger.info("\n" + "=" * 70)
        logger.info("REGISTROS DE EJEMPLO (primeros 5)")
        logger.info("=" * 70)

        df_sample = pd.read_sql("SELECT * FROM fact_eeff LIMIT 5", conn)
        print(df_sample.to_string())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Convierte Excel consolidado a SQLite")
    parser.add_argument("--schema", action="store_true", help="Mostrar esquema de la base de datos")
    args = parser.parse_args()

    if args.schema:
        show_schema()
    else:
        create_database()
        show_schema()
