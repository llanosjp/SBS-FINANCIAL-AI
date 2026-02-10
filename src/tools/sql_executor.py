"""
SQL Executor - Herramienta para ejecutar queries en SQLite.
"""

import sqlite3
from pathlib import Path
from dataclasses import dataclass


@dataclass
class QueryResult:
    """Resultado de una query SQL."""
    success: bool
    columns: list[str] | None = None
    rows: list[tuple] | None = None
    row_count: int = 0
    error: str | None = None


class SQLExecutor:
    """Ejecuta queries SQL de forma segura en SQLite."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Base de datos no encontrada: {db_path}")

    def execute(self, query: str, params: tuple | None = None) -> QueryResult:
        """
        Ejecuta una query SQL.

        Args:
            query: Query SQL a ejecutar
            params: Parametros para la query (previene SQL injection)

        Returns:
            QueryResult con los resultados
        """
        # Validar que sea solo SELECT (seguridad)
        query_upper = query.strip().upper()
        if not query_upper.startswith("SELECT"):
            return QueryResult(
                success=False,
                error="Solo se permiten queries SELECT"
            )

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()

            conn.close()

            return QueryResult(
                success=True,
                columns=columns,
                rows=rows,
                row_count=len(rows)
            )

        except sqlite3.Error as e:
            return QueryResult(
                success=False,
                error=f"Error SQL: {str(e)}"
            )
        except Exception as e:
            return QueryResult(
                success=False,
                error=f"Error inesperado: {str(e)}"
            )

    def get_schema(self) -> str:
        """Obtiene el schema de la tabla eeff."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("PRAGMA table_info(eeff)")
        columns = cursor.fetchall()

        conn.close()

        schema_lines = ["Tabla: eeff", "Columnas:"]
        for col in columns:
            col_name = col[1]
            col_type = col[2]
            schema_lines.append(f"  - {col_name} ({col_type})")

        return "\n".join(schema_lines)

    def get_sample_values(self) -> dict:
        """Obtiene valores de ejemplo para ayudar al LLM."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        samples = {}

        # Entidades
        cursor.execute("SELECT DISTINCT entidad_homologado FROM eeff WHERE entidad_homologado IS NOT NULL LIMIT 10")
        samples["entidades"] = [row[0] for row in cursor.fetchall()]

        # Conceptos homologados
        cursor.execute("SELECT DISTINCT concepto_homologado FROM eeff WHERE concepto_homologado IS NOT NULL LIMIT 10")
        samples["conceptos"] = [row[0] for row in cursor.fetchall()]

        # Periodos
        cursor.execute("SELECT DISTINCT periodo FROM eeff ORDER BY periodo DESC LIMIT 6")
        samples["periodos"] = [row[0] for row in cursor.fetchall()]

        # Tipos entidad
        cursor.execute("SELECT DISTINCT tipo_entidad FROM eeff")
        samples["tipos_entidad"] = [row[0] for row in cursor.fetchall()]

        conn.close()

        return samples
