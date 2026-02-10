#!/usr/bin/env python3
"""
Carga los datos homologados de EEFF a SQLite.
Input: data/01_bronze/fact_eeff_homologado.xlsx
Output: data/sbs_financial.db
"""

import sys
import logging
import sqlite3
from pathlib import Path

import pandas as pd

# === CONFIGURACION ===
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
LOGS_DIR = PROJECT_ROOT / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Paths
INPUT_FILE = PROJECT_ROOT / "data" / "01_bronze" / "fact_eeff_homologado.xlsx"
DB_FILE = PROJECT_ROOT / "data" / "sbs_financial.db"

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / 'load_sqlite.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def crear_campos_tiempo(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega campos de tiempo derivados del periodo."""
    df = df.copy()
    df['periodo'] = df['periodo'].astype(int)
    df['anio'] = df['periodo'] // 100
    df['mes'] = df['periodo'] % 100
    # Fecha como primer dia del mes
    df['fecha'] = pd.to_datetime(df['anio'].astype(str) + '-' + df['mes'].astype(str).str.zfill(2) + '-01')
    return df


def cargar_a_sqlite(df: pd.DataFrame, db_path: Path) -> None:
    """Carga el DataFrame a SQLite."""
    logger.info(f"Conectando a SQLite: {db_path}")

    conn = sqlite3.connect(db_path)

    # Crear tabla (reemplazar si existe)
    df.to_sql('eeff', conn, if_exists='replace', index=False)

    # Crear indices para mejorar performance de queries
    logger.info("Creando indices...")
    cursor = conn.cursor()

    indices = [
        "CREATE INDEX IF NOT EXISTS idx_eeff_periodo ON eeff(periodo)",
        "CREATE INDEX IF NOT EXISTS idx_eeff_entidad ON eeff(entidad_homologado)",
        "CREATE INDEX IF NOT EXISTS idx_eeff_concepto ON eeff(concepto_homologado)",
        "CREATE INDEX IF NOT EXISTS idx_eeff_tipo_entidad ON eeff(tipo_entidad)",
        "CREATE INDEX IF NOT EXISTS idx_eeff_fecha ON eeff(fecha)",
    ]

    for idx_sql in indices:
        cursor.execute(idx_sql)

    conn.commit()

    # Verificar
    cursor.execute("SELECT COUNT(*) FROM eeff")
    count = cursor.fetchone()[0]
    logger.info(f"Registros en tabla eeff: {count}")

    # Mostrar schema
    cursor.execute("PRAGMA table_info(eeff)")
    columns = cursor.fetchall()
    logger.info("Schema de tabla eeff:")
    for col in columns:
        logger.info(f"  {col[1]} ({col[2]})")

    conn.close()


def main():
    logger.info("=" * 60)
    logger.info("CARGA DE DATOS A SQLITE")
    logger.info("=" * 60)

    # Verificar archivo de entrada
    if not INPUT_FILE.exists():
        logger.error(f"No existe archivo de entrada: {INPUT_FILE}")
        sys.exit(1)

    # Cargar datos
    logger.info(f"Cargando datos: {INPUT_FILE}")
    df = pd.read_excel(INPUT_FILE)
    logger.info(f"Registros cargados: {len(df)}")

    # Agregar campos de tiempo
    logger.info("Agregando campos de tiempo...")
    df = crear_campos_tiempo(df)

    # Crear directorio de salida si no existe
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Cargar a SQLite
    cargar_a_sqlite(df, DB_FILE)

    # Resumen
    logger.info("=" * 60)
    logger.info("COMPLETADO")
    logger.info(f"Base de datos: {DB_FILE}")
    logger.info(f"Tabla: eeff")
    logger.info(f"Registros: {len(df)}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
