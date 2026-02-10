#!/usr/bin/env python3
"""
Script para descargar archivos XLS de la SBS (Superintendencia de Banca y Seguros).
Descarga estados financieros, castigos e indicadores de diferentes tipos de entidades.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import requests


# === CONFIGURACIÓN DE LOGGING ===
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
LOGS_DIR = PROJECT_ROOT / "logs"
LOGS_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / 'download_sbs.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# === PARÁMETROS GENERALES ===
DEST_ROOT = PROJECT_ROOT / "data" / "00_raw"

URL_BASE = "https://intranet2.sbs.gob.pe/estadistica/financiera"

MES_NOMBRE = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
    "Agosto", "Setiembre", "Octubre", "Noviembre", "Diciembre"
]

MES_ABREV = ["en", "fe", "ma", "ab", "my", "jn", "jl", "ag", "se", "oc", "no", "di"]


# === CATEGORÍAS Y CÓDIGOS SBS ===
CATEGORIAS: Dict[str, Dict[str, str]] = {
    "eeff": {
        "bancos": "B-2201",
        "cajas_municipales": "C-1101",
        "cajas_rurales": "C-2101",
        "edpyme": "C-4103",
        "financieras": "B-3101",
    },
    "castigos": {
        "bancos": "B-2369",
        "cajas_municipales": "C-1253",
        "cajas_rurales": "C-2258",
        "edpyme": "C-4242",
        "financieras": "B-3234",
    },
    "indicadores": {
        "bancos": "B-2401",
        "cajas_municipales": "C-1301",
        "cajas_rurales": "C-2301",
        "edpyme": "C-4301",
        "financieras": "B-3301",
    }
}


def validar_fecha(mes: int) -> bool:
    """Valida que el mes sea válido (entre 1-12)."""
    return 1 <= mes <= 12


def descargar_archivo(
    url: str,
    dest: Path,
    sobrescribir: bool = False,
    timeout: int = 60
) -> bool:
    """
    Descarga un archivo desde una URL a un destino local.

    Args:
        url: URL del archivo a descargar
        dest: Ruta de destino del archivo
        sobrescribir: Si True, descarga incluso si el archivo ya existe
        timeout: Tiempo máximo de espera en segundos

    Returns:
        True si la descarga fue exitosa, False en caso contrario
    """
    # Verificar si el archivo ya existe
    if dest.exists() and not sobrescribir:
        logger.info(f"[SKIP] Ya existe (omitido): {dest.name}")
        return True

    # Crear directorio si no existe
    dest.parent.mkdir(parents=True, exist_ok=True)

    try:
        logger.info(f"[DOWN] Descargando: {url}")
        response = requests.get(url, timeout=timeout)

        # Verificar código de estado HTTP
        if not response.ok:
            logger.warning(f"[ERROR] Error HTTP {response.status_code}: {url}")
            return False

        # Verificar que hay contenido
        if not response.content:
            logger.warning(f"[ERROR] Respuesta vacia: {url}")
            return False

        # Verificar que el contenido parece ser un archivo Excel
        content_type = response.headers.get('content-type', '').lower()
        if 'html' in content_type:
            logger.warning(f"[ERROR] La respuesta parece HTML en vez de Excel: {url}")
            return False

        # Guardar archivo
        with open(dest, "wb") as f:
            f.write(response.content)

        logger.info(f"[OK] Guardado: {dest}")
        return True

    except requests.exceptions.Timeout:
        logger.error(f"[ERROR] Timeout al descargar: {url}")
        return False
    except requests.exceptions.ConnectionError:
        logger.error(f"[ERROR] Error de conexion: {url}")
        return False
    except requests.exceptions.RequestException as e:
        logger.error(f"[ERROR] Error en la peticion: {url} - {e}")
        return False
    except IOError as e:
        logger.error(f"[ERROR] Error al guardar archivo {dest}: {e}")
        return False


def descargar_sbs(
    fechas: List[Tuple[int, int]],
    sobrescribir: bool = False,
    categorias_filtro: List[str] = None,
    entidades_filtro: List[str] = None
) -> Dict[str, int]:
    """
    Descarga archivos de la SBS según los parámetros especificados.

    Args:
        fechas: Lista de tuplas (año, mes)
        sobrescribir: Si True, descarga incluso si los archivos ya existen
        categorias_filtro: Lista de categorías a descargar (None = todas)
        entidades_filtro: Lista de entidades a descargar (None = todas)

    Returns:
        Diccionario con estadísticas de descarga
    """
    stats = {"exitosos": 0, "fallidos": 0, "omitidos": 0}

    # Filtrar categorías si se especificó
    categorias_a_procesar = CATEGORIAS.items()
    if categorias_filtro:
        categorias_a_procesar = [
            (k, v) for k, v in CATEGORIAS.items() if k in categorias_filtro
        ]

    logger.info(f"[INFO] Iniciando descarga de archivos SBS")
    logger.info(f"[INFO] Destino: {DEST_ROOT}")
    logger.info(f"[INFO] Fechas: {fechas}")

    for categoria, rutas in categorias_a_procesar:
        # Filtrar entidades si se especificó
        entidades_a_procesar = rutas.items()
        if entidades_filtro:
            entidades_a_procesar = [
                (k, v) for k, v in rutas.items() if k in entidades_filtro
            ]

        for anio, mes in fechas:
            # Validar fecha
            if not validar_fecha(mes):
                logger.error(f"[ERROR] Fecha invalida: anio={anio}, mes={mes}")
                stats["fallidos"] += 1
                continue

            carpeta_mes = MES_NOMBRE[mes - 1]
            abrev = MES_ABREV[mes - 1]

            for entidad, codigo in entidades_a_procesar:
                url = f"{URL_BASE}/{anio}/{carpeta_mes}/{codigo}-{abrev}{anio}.XLS"
                dest = DEST_ROOT / categoria / entidad / f"{codigo}-{abrev}{anio}.XLS"

                exito = descargar_archivo(url, dest, sobrescribir)

                if exito:
                    if dest.exists():
                        stats["exitosos"] += 1
                    else:
                        stats["omitidos"] += 1
                else:
                    stats["fallidos"] += 1

    return stats


def parse_args():
    """Parsea los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Descarga archivos XLS de la SBS",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python download_sbs.py --fechas 2024 12
  python download_sbs.py --fechas 2024 11 2024 12
  python download_sbs.py --fechas 2024 12 --sobrescribir
  python download_sbs.py --fechas 2024 12 --categorias eeff indicadores
  python download_sbs.py --fechas 2024 12 --entidades bancos financieras
        """
    )

    parser.add_argument(
        '--fechas',
        nargs='+',
        type=int,
        help='Lista de años y meses (ej: 2024 11 2024 12 para nov y dic 2024)'
    )

    parser.add_argument(
        '--sobrescribir',
        action='store_true',
        help='Sobrescribir archivos existentes'
    )

    parser.add_argument(
        '--categorias',
        nargs='+',
        choices=list(CATEGORIAS.keys()),
        help='Categorías específicas a descargar'
    )

    parser.add_argument(
        '--entidades',
        nargs='+',
        choices=['bancos', 'cajas_municipales', 'cajas_rurales', 'edpyme', 'financieras'],
        help='Entidades específicas a descargar'
    )

    return parser.parse_args()


def main():
    """Función principal."""
    args = parse_args()

    # Procesar fechas
    if args.fechas:
        if len(args.fechas) % 2 != 0:
            logger.error("[ERROR] Error: Debes proporcionar pares de anio-mes")
            sys.exit(1)

        fechas = [
            (args.fechas[i], args.fechas[i + 1])
            for i in range(0, len(args.fechas), 2)
        ]
    else:
        # Fechas por defecto (todo el año 2025)
        fechas = [
            (2023, 1), (2023, 2), (2023, 3), (2023, 4),
            (2023, 5), (2023, 6), (2023, 7), (2023, 8),
            (2023, 9), (2023, 10), (2023, 11), (2023, 12),

            (2024, 1), (2024, 2), (2024, 3), (2024, 4),
            (2024, 5), (2024, 6), (2024, 7), (2024, 8),
            (2024, 9), (2024, 10), (2024, 11), (2024, 12),

            (2025, 1), (2025, 2), (2025, 3), (2025, 4),
            (2025, 5), (2025, 6), (2025, 7), (2025, 8),
            (2025, 9), (2025, 10), (2025, 11)
        ]
        logger.info(f"[WARN] No se especificaron fechas. Usando por defecto (todo 2025): {fechas}")

    # Ejecutar descarga
    stats = descargar_sbs(
        fechas=fechas,
        sobrescribir=args.sobrescribir,
        categorias_filtro=args.categorias,
        entidades_filtro=args.entidades
    )

    # Mostrar resumen
    logger.info("\n" + "="*50)
    logger.info("RESUMEN DE DESCARGA")
    logger.info("="*50)
    logger.info(f"[OK] Exitosos: {stats['exitosos']}")
    logger.info(f"[SKIP] Omitidos (ya existian): {stats['omitidos']}")
    logger.info(f"[ERROR] Fallidos: {stats['fallidos']}")
    logger.info(f"[INFO] Total procesados: {sum(stats.values())}")
    logger.info("="*50)

    if stats['fallidos'] > 0:
        logger.warning("[WARN] Hubo archivos que no se pudieron descargar")
        sys.exit(1)
    else:
        logger.info("[OK] Proceso completado exitosamente")
        sys.exit(0)


if __name__ == "__main__":
    main()
