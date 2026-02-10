#!/usr/bin/env python3
"""
Script de homologación de datos EEFF.
Aplica mapeos de conceptos y entidades desde la parametría.

Cruce de conceptos: tipo_eeff + id_orden + concepto
Cruce de entidades: tipo_entidad + entidad
"""

import sys
import logging
from pathlib import Path

import pandas as pd

# === CONFIGURACIÓN ===
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
LOGS_DIR = PROJECT_ROOT / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Paths
INPUT_FILE = PROJECT_ROOT / "data" / "01_bronze" / "fact_eeff_consolidado.xlsx"
PARAMETRIA_FILE = PROJECT_ROOT / "data" / "parametria" / "Parametria_eeff.xlsx"
OUTPUT_FILE = PROJECT_ROOT / "data" / "01_bronze" / "fact_eeff_homologado.xlsx"

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / 'homologar_eeff.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def cargar_parametria() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga las hojas de parametría."""
    logger.info(f"Cargando parametría: {PARAMETRIA_FILE}")

    df_conceptos = pd.read_excel(PARAMETRIA_FILE, sheet_name='Concepto')
    df_entidades = pd.read_excel(PARAMETRIA_FILE, sheet_name='Entidades')

    logger.info(f"  Conceptos: {len(df_conceptos)} registros")
    logger.info(f"  Entidades: {len(df_entidades)} registros")

    return df_conceptos, df_entidades


def homologar_conceptos(df: pd.DataFrame, df_param: pd.DataFrame) -> pd.DataFrame:
    """
    Homologa conceptos usando cruce por: tipo_eeff, id_orden, concepto
    """
    logger.info("Homologando conceptos...")

    # Crear columna id_orden en df base si no existe
    # Asumimos que el orden viene del archivo original
    if 'id_orden' not in df.columns:
        # Crear id_orden basado en el orden de aparición por tipo_eeff
        df = df.copy()
        df['id_orden'] = df.groupby('tipo_eeff').cumcount() + 1

    # Preparar parametría de conceptos
    param_conceptos = df_param[['tipo_eeff', 'id_orden', 'concepto', 'codigo_concepto', 'concepto_homologado']].copy()

    # Normalizar para el cruce (solo strip, respetando mayúsculas/minúsculas)
    df['_tipo_eeff_norm'] = df['tipo_eeff'].str.strip()
    df['_concepto_norm'] = df['concepto'].str.strip()

    param_conceptos['_tipo_eeff_norm'] = param_conceptos['tipo_eeff'].str.strip()
    param_conceptos['_concepto_norm'] = param_conceptos['concepto'].str.strip()

    # Eliminar duplicados en parametría para evitar multiplicación de registros
    param_conceptos = param_conceptos.drop_duplicates(subset=['_tipo_eeff_norm', 'id_orden', '_concepto_norm'], keep='first')

    # Merge por tipo_eeff, id_orden y concepto
    df_merged = df.merge(
        param_conceptos[['_tipo_eeff_norm', 'id_orden', '_concepto_norm', 'codigo_concepto', 'concepto_homologado']],
        on=['_tipo_eeff_norm', 'id_orden', '_concepto_norm'],
        how='left'
    )

    # Estadísticas
    total = len(df_merged)
    homologados = df_merged['concepto_homologado'].notna().sum()
    sin_homologar = total - homologados

    logger.info(f"  Total registros: {total}")
    logger.info(f"  Homologados: {homologados} ({100*homologados/total:.1f}%)")
    logger.info(f"  Sin homologar: {sin_homologar} ({100*sin_homologar/total:.1f}%)")

    # Si no hay match, dejar vacío
    # df_merged['concepto_homologado'] = df_merged['concepto_homologado'].fillna(df_merged['concepto'])

    # Limpiar columnas temporales
    df_merged = df_merged.drop(columns=['_tipo_eeff_norm', '_concepto_norm'])

    return df_merged


def homologar_entidades(df: pd.DataFrame, df_param: pd.DataFrame) -> pd.DataFrame:
    """
    Homologa entidades usando cruce por: tipo_entidad, entidad
    """
    logger.info("Homologando entidades...")

    # Preparar parametría de entidades
    param_entidades = df_param[['tipo_entidad', 'entidad', 'codigo_entidad', 'entidad_homologado']].copy()

    # Normalizar para el cruce (solo strip, respetando mayúsculas/minúsculas)
    df['_tipo_entidad_norm'] = df['tipo_entidad'].str.strip()
    df['_entidad_norm'] = df['entidad'].str.strip()

    param_entidades['_tipo_entidad_norm'] = param_entidades['tipo_entidad'].str.strip()
    param_entidades['_entidad_norm'] = param_entidades['entidad'].str.strip()

    # Eliminar duplicados en parametría para evitar multiplicación de registros
    param_entidades = param_entidades.drop_duplicates(subset=['_tipo_entidad_norm', '_entidad_norm'], keep='first')

    # Merge
    df_merged = df.merge(
        param_entidades[['_tipo_entidad_norm', '_entidad_norm', 'codigo_entidad', 'entidad_homologado']],
        on=['_tipo_entidad_norm', '_entidad_norm'],
        how='left'
    )

    # Estadísticas
    total = len(df_merged)
    homologados = df_merged['entidad_homologado'].notna().sum()
    sin_homologar = total - homologados

    logger.info(f"  Total registros: {total}")
    logger.info(f"  Homologados: {homologados} ({100*homologados/total:.1f}%)")
    logger.info(f"  Sin homologar: {sin_homologar} ({100*sin_homologar/total:.1f}%)")

    # Mostrar entidades sin homologar
    if sin_homologar > 0:
        entidades_faltantes = df_merged[df_merged['entidad_homologado'].isna()][['tipo_entidad', 'entidad']].drop_duplicates()
        logger.warning(f"  Entidades sin homologar:")
        for _, row in entidades_faltantes.iterrows():
            logger.warning(f"    - {row['tipo_entidad']}: {row['entidad']}")

    # Si no hay match, dejar vacío
    # df_merged['entidad_homologado'] = df_merged['entidad_homologado'].fillna(df_merged['entidad'])

    # Limpiar columnas temporales
    df_merged = df_merged.drop(columns=['_tipo_entidad_norm', '_entidad_norm'])

    return df_merged


def main():
    logger.info("=" * 60)
    logger.info("HOMOLOGACIÓN DE DATOS EEFF")
    logger.info("=" * 60)

    # Verificar archivos
    if not INPUT_FILE.exists():
        logger.error(f"No existe archivo de entrada: {INPUT_FILE}")
        sys.exit(1)

    if not PARAMETRIA_FILE.exists():
        logger.error(f"No existe archivo de parametría: {PARAMETRIA_FILE}")
        sys.exit(1)

    # Cargar datos
    logger.info(f"Cargando datos: {INPUT_FILE}")
    df = pd.read_excel(INPUT_FILE)
    logger.info(f"  Registros cargados: {len(df)}")

    # Cargar parametría
    df_conceptos, df_entidades = cargar_parametria()

    # Homologar
    df = homologar_conceptos(df, df_conceptos)
    df = homologar_entidades(df, df_entidades)

    # Ordenar columnas
    cols_orden = [
        'periodo', 'tipo_eeff', 'tipo_entidad',
        'entidad', 'entidad_homologado', 'codigo_entidad',
        'concepto', 'concepto_homologado', 'codigo_concepto',
        'mn', 'me', 'total', 'fuente'
    ]
    # Solo incluir columnas que existen
    cols_final = [c for c in cols_orden if c in df.columns]
    # Agregar columnas adicionales que no estén en el orden
    cols_extra = [c for c in df.columns if c not in cols_final]
    df = df[cols_final + cols_extra]

    # Guardar
    logger.info(f"Guardando archivo homologado: {OUTPUT_FILE}")
    df.to_excel(OUTPUT_FILE, index=False)

    # Resumen
    logger.info("=" * 60)
    logger.info("RESUMEN")
    logger.info("=" * 60)
    logger.info(f"Archivo entrada: {INPUT_FILE}")
    logger.info(f"Archivo salida: {OUTPUT_FILE}")
    logger.info(f"Total registros: {len(df)}")
    logger.info(f"Periodos: {df['periodo'].nunique()}")
    logger.info(f"Entidades únicas: {df['entidad'].nunique()}")
    logger.info(f"Conceptos únicos: {df['concepto'].nunique()}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
