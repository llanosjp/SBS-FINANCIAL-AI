#!/usr/bin/env python3
"""
Procesa TODOS los archivos EEFF SBS en data/00_raw/eeff/<tipo_entidad>/*.(xls|xlsx)
y consolida en data/01_bronze/fact_eeff_consolidado.xlsx

- Hoja Balance: tipo_eeff = ACTIVO/PASIVO/PATRIMONIO
- Hoja Resultados: tipo_eeff = RESULTADOS
"""

import re
import sys
import logging
import pandas as pd
from pathlib import Path

# ===============================
# LOGGING
# ===============================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(Path(__file__).parent.parent / "logs" / "eeff_ingest.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ===============================
# PATHS / CONFIG
# ===============================
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
RAW_DIR = PROJECT_ROOT / "data" / "00_raw" / "eeff"
OUTPUT_DIR = PROJECT_ROOT / "data" / "01_bronze"
OUTPUT_FILE = OUTPUT_DIR / "fact_eeff_consolidado.xlsx"

# Create logs directory if it doesn't exist
(PROJECT_ROOT / "logs").mkdir(exist_ok=True)

FUENTE = "SBS"
EXCLUIR_AGREGADOS = False  # Excluir "Total Banca Múltiple", etc.

# Mapeo de meses desde el nombre del archivo
MES_NUM = ['01','02','03','04','05','06','07','08','09','10','11','12']
MES_NAME = ['en','fe','ma','ab','my','jn','jl','ag','se','oc','no','di']


# ===============================
# HELPERS
# ===============================
def obtener_periodo(input_file: Path) -> int:
    """B-2201-en2024.XLS -> 202401"""
    m = re.search(r"-([a-z]{2})(\d{4})", input_file.name.lower())
    if not m:
        raise ValueError(f"No se pudo extraer periodo del nombre: {input_file.name}")
    mes_txt, anio = m.group(1), m.group(2)
    if mes_txt not in MES_NAME:
        raise ValueError(f"Mes '{mes_txt}' no está en MES_NAME: {MES_NAME}")
    mes = MES_NUM[MES_NAME.index(mes_txt)]
    return int(f"{anio}{mes}")


def es_agregado(entidad: str) -> bool:
    up = entidad.upper()
    return ("TOTAL BANCA" in up) or ("INCLUYE SUCURSALES" in up)


def detectar_bloques(df_raw: pd.DataFrame, header_row: int):
    """
    Detecta bloques: (Entidad, colMN, colME, colTOTAL)
    Basado en que en la fila siguiente existan MN/ME/TOTAL.
    """
    row_entidades = df_raw.iloc[header_row]
    row_monedas = df_raw.iloc[header_row + 1]

    bloques = []
    for col in range(1, df_raw.shape[1] - 2):
        entidad = row_entidades[col]
        if isinstance(entidad, str) and entidad.strip():
            if row_monedas[col] == "MN" and row_monedas[col + 1] == "ME" and row_monedas[col + 2] == "TOTAL":
                bloques.append((entidad.strip(), col, col + 1, col + 2))
    return bloques


def encontrar_header_y_bloques(df_raw: pd.DataFrame):
    """
    Encuentra la fila header donde se pueden detectar bloques MN/ME/TOTAL.
    Escanea primeras filas por performance.
    """
    max_scan = min(len(df_raw) - 2, 250)
    for i in range(0, max_scan):
        try:
            bloques = detectar_bloques(df_raw, i)
            if bloques:
                return i, bloques
        except Exception:
            continue
    return None, []


def es_balance_por_contenido(df_raw: pd.DataFrame) -> bool:
    """
    Si existe 'Activo' en primera columna, asumimos Balance.
    Si no, asumimos Estado de Resultados (RESULTADOS).
    """
    col0 = df_raw.iloc[:, 0].astype(str).str.strip()
    return (col0 == "Activo").any()


def limpiar_lineas_titulo_resultados(concepto_up: str) -> bool:
    """
    Filtra algunas líneas típicas que no son conceptos (solo para Resultados).
    Devuelve True si se debe omitir.
    """
    if "ESTADO DE GANANCIAS" in concepto_up:
        return True
    if "ESTADO DE RESULTADOS" in concepto_up:
        return True
    if "EN MILES" in concepto_up:
        return True
    return False


def procesar_una_hoja(df_raw: pd.DataFrame, periodo: int, tipo_entidad: str, hoja_idx: int, nombre_hoja: str) -> pd.DataFrame:
    df_raw = df_raw.dropna(how="all").reset_index(drop=True)

    header_row, bloques = encontrar_header_y_bloques(df_raw)
    if header_row is None or not bloques:
        logger.warning(f"[WARN] hoja #{hoja_idx} '{nombre_hoja}': no se detectó header/bloques")
        return pd.DataFrame()

    balance = es_balance_por_contenido(df_raw)

    logger.info(
        f"[OK] hoja #{hoja_idx} '{nombre_hoja}': "
        f"{len(bloques)} entidades detectadas | modo={'BALANCE' if balance else 'RESULTADOS'}"
    )

    data = []
    # Para balance, asumimos que empezamos en ACTIVO si no hay marcador explícito
    current_tipo = "ACTIVO" if balance else None
    id_orden = 0

    for r in range(header_row + 2, len(df_raw)):
        row = df_raw.iloc[r]
        concepto = row[0]

        if pd.isna(concepto) or str(concepto).strip() == "":
            continue

        concepto_txt = str(concepto).rstrip()
        espacios_iniciales = len(concepto_txt) - len(concepto_txt.lstrip())
        id_orden += 1
        concepto_up = concepto_txt.upper()

        if balance:
            # Secciones Activo/Pasivo/Patrimonio
            if concepto_txt in ["Activo", "Pasivo", "Patrimonio"]:
                current_tipo = concepto_up
                continue

            # Fix por totales
            if concepto_up == "TOTAL ACTIVO":
                current_tipo = "ACTIVO"
            elif concepto_up == "TOTAL PASIVO":
                current_tipo = "PASIVO"
            elif concepto_up == "TOTAL PATRIMONIO":
                current_tipo = "PATRIMONIO"

            if current_tipo is None:
                continue

            tipo_eeff = current_tipo  # ACTIVO/PASIVO/PATRIMONIO

        else:
            # Resultados: tipo fijo
            if limpiar_lineas_titulo_resultados(concepto_up):
                continue
            tipo_eeff = "RESULTADOS"

        # Explode por entidad
        for entidad, col_mn, col_me, col_total in bloques:
            entidad_txt = entidad.strip()

            if EXCLUIR_AGREGADOS and es_agregado(entidad_txt):
                continue

            mn = row[col_mn]
            me = row[col_me]
            total = row[col_total]

            if pd.isna(mn) and pd.isna(me) and pd.isna(total):
                continue

            data.append({
                "periodo": periodo,
                "tipo_eeff": tipo_eeff,
                "tipo_entidad": tipo_entidad,
                "entidad": entidad_txt,
                "id_orden": id_orden,
                "concepto": concepto_txt,
                "nivel": espacios_iniciales,
                "mn": mn,
                "me": me,
                "total": total,
                "fuente": FUENTE,
            })

    df = pd.DataFrame(data)
    if df.empty:
        return df

    for c in ["mn", "me", "total"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    return df


def procesar_archivo(input_file: Path, tipo_entidad: str) -> pd.DataFrame:
    """
    Procesa todas las hojas del archivo.
    """
    try:
        periodo = obtener_periodo(input_file)
        tipo_entidad = tipo_entidad.upper()

        logger.info(f"[PROCESANDO] {tipo_entidad}/{input_file.name} | periodo={periodo}")

        sheets = pd.read_excel(input_file, sheet_name=None, header=None)

        out = []
        for hoja_idx, (sheet_name, df_sheet_raw) in enumerate(sheets.items(), start=1):
            try:
                df_sheet = procesar_una_hoja(
                    df_raw=df_sheet_raw,
                    periodo=periodo,
                    tipo_entidad=tipo_entidad,
                    hoja_idx=hoja_idx,
                    nombre_hoja=str(sheet_name),
                )
                if not df_sheet.empty:
                    logger.info(f"[OK] {input_file.name} | hoja #{hoja_idx} '{sheet_name}': {len(df_sheet)} registros")
                    out.append(df_sheet)
            except Exception as e_sheet:
                logger.exception(f"[ERROR] {input_file.name} | hoja #{hoja_idx} '{sheet_name}': {e_sheet}")

        if not out:
            logger.warning(f"[WARN] {input_file.name}: ninguna hoja produjo registros")
            return pd.DataFrame()

        return pd.concat(out, ignore_index=True)

    except Exception as e:
        logger.exception(f"[ERROR] Error procesando {input_file.name}: {e}")
        return pd.DataFrame()


# ===============================
# MAIN
# ===============================
def main():
    logger.info("=" * 70)
    logger.info("PROCESADOR EEFF SBS - CONSOLIDADO (BALANCE + RESULTADOS)")
    logger.info("=" * 70)

    if not RAW_DIR.exists():
        logger.error(f"[ERROR] No existe el directorio: {RAW_DIR}")
        logger.info(f"[INFO] Creando directorio: {RAW_DIR}")
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        logger.info(f"[INFO] Por favor, coloque los archivos Excel SBS en: {RAW_DIR}")
        sys.exit(1)

    tipos_entidad_dirs = [d for d in RAW_DIR.iterdir() if d.is_dir()]

    if not tipos_entidad_dirs:
        logger.warning(f"[WARN] No se encontraron subdirectorios en {RAW_DIR}")
        logger.info("[INFO] Estructura esperada: data/00_raw/eeff/<tipo_entidad>/*.xls")
        sys.exit(1)

    logger.info(f"[INFO] Tipos entidad: {[d.name for d in tipos_entidad_dirs]}")

    all_data = []
    total_archivos_ok = 0

    for tipo_dir in tipos_entidad_dirs:
        tipo_entidad = tipo_dir.name

        archivos = (
            list(tipo_dir.glob("*.xls")) + list(tipo_dir.glob("*.XLS")) +
            list(tipo_dir.glob("*.xlsx")) + list(tipo_dir.glob("*.XLSX"))
        )

        if not archivos:
            logger.warning(f"[WARN] Sin archivos en {tipo_entidad}")
            continue

        logger.info(f"\n{'=' * 70}")
        logger.info(f"[INFO] {tipo_entidad}: {len(archivos)} archivo(s)")
        logger.info(f"{'=' * 70}")

        for f in archivos:
            df = procesar_archivo(f, tipo_entidad)
            if not df.empty:
                all_data.append(df)
                total_archivos_ok += 1

    if not all_data:
        logger.error("[ERROR] No se procesó ningún archivo exitosamente")
        sys.exit(1)

    logger.info("[INFO] Consolidando...")
    df_all = pd.concat(all_data, ignore_index=True)

    # Orden final
    cols = ["periodo", "tipo_eeff", "tipo_entidad", "entidad", "id_orden", "concepto", "nivel", "mn", "me", "total", "fuente"]
    df_all = df_all[cols].reset_index(drop=True)

    # Deduplicación (llave natural)
    key = ["periodo", "tipo_eeff", "tipo_entidad", "entidad", "concepto"]
    before = len(df_all)
    df_all = df_all.drop_duplicates(subset=key, keep="last").reset_index(drop=True)
    logger.info(f"[INFO] Duplicados removidos: {before - len(df_all)}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df_all.to_excel(OUTPUT_FILE, index=False)

    logger.info("=" * 70)
    logger.info("[OK] COMPLETADO")
    logger.info(f"Archivo: {OUTPUT_FILE}")
    logger.info(f"Archivos OK: {total_archivos_ok}")
    logger.info(f"Registros: {len(df_all)}")
    logger.info(f"Periodos:\n{df_all['periodo'].value_counts().sort_index()}")
    logger.info(f"Tipo EEFF:\n{df_all['tipo_eeff'].value_counts()}")
    logger.info(f"Tipo Entidad:\n{df_all['tipo_entidad'].value_counts()}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
