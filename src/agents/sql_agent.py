"""
SQL Agent - Agente especializado en generar y ejecutar queries SQL.
"""

import os
from pathlib import Path

from openai import OpenAI

from .base_agent import BaseAgent, AgentResponse
from ..tools.sql_executor import SQLExecutor


class SQLAgent(BaseAgent):
    """Agente que convierte preguntas en lenguaje natural a SQL."""

    SYSTEM_PROMPT = """Eres un experto en SQL especializado en datos financieros de la SBS Peru.

Tu trabajo es convertir preguntas en lenguaje natural a queries SQL validas para SQLite.

{schema}

Valores de ejemplo en la base de datos:
- Entidades: {entidades}
- Conceptos KPI: {conceptos}
- Periodos disponibles: {periodos}
- Tipos de entidad: {tipos_entidad}

MAPEO DE TERMINOS COMUNES:
- "Utilidades" o "utilidad" = concepto_homologado LIKE '%RESULTADO NETO%' OR concepto_homologado LIKE '%Resultado Neto%'
- "BCP" o "Banco de Credito" = entidad_homologado LIKE '%Bcp%' OR entidad_homologado LIKE '%BCP%'
- "BBVA" = entidad_homologado LIKE '%BBVA%'
- "Interbank" = entidad_homologado LIKE '%Interbank%'

REGLAS IMPORTANTES:
1. SOLO genera queries SELECT (nunca INSERT, UPDATE, DELETE)
2. Usa concepto_homologado para filtrar conceptos financieros
3. Usa entidad_homologado para filtrar bancos/financieras
4. USA LIKE con % para busquedas flexibles (ej: LIKE '%Bcp%')
5. El periodo es formato YYYYMM (ej: 202510 = octubre 2025)
6. Los montos estan en miles de soles
7. Columnas de montos: mn (moneda nacional), me (moneda extranjera), total
8. SIEMPRE intenta generar una query, nunca digas que no puedes

Responde UNICAMENTE con la query SQL, sin explicaciones ni markdown ni bloques de codigo.
"""

    def __init__(self, db_path: str | Path, api_key: str | None = None):
        super().__init__(
            name="sql_agent",
            description="Genera y ejecuta queries SQL sobre datos financieros"
        )
        self.executor = SQLExecutor(db_path)
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))

    def _build_system_prompt(self) -> str:
        """Construye el prompt del sistema con schema y ejemplos."""
        schema = self.executor.get_schema()
        samples = self.executor.get_sample_values()

        return self.SYSTEM_PROMPT.format(
            schema=schema,
            entidades=", ".join(samples.get("entidades", [])[:5]),
            conceptos=", ".join(samples.get("conceptos", [])[:5]),
            periodos=", ".join(str(p) for p in samples.get("periodos", [])[:5]),
            tipos_entidad=", ".join(samples.get("tipos_entidad", []))
        )

    def _generate_sql(self, question: str) -> str:
        """Usa el LLM para generar SQL a partir de la pregunta."""
        response = self.client.chat.completions.create(
            model="gpt-4o",
            max_tokens=1024,
            temperature=0.0,
            messages=[
                {"role": "system", "content": self._build_system_prompt()},
                {"role": "user", "content": question}
            ]
        )

        return response.choices[0].message.content.strip()

    def run(self, query: str, context: dict | None = None) -> AgentResponse:
        """
        Ejecuta el agente SQL.

        Args:
            query: Pregunta en lenguaje natural
            context: Contexto adicional (no usado actualmente)

        Returns:
            AgentResponse con los resultados de la query
        """
        try:
            # 1. Generar SQL
            sql = self._generate_sql(query)

            # Verificar si hubo error en la generacion
            if sql.startswith("ERROR:"):
                return AgentResponse(
                    success=False,
                    data=None,
                    error=sql
                )

            # 2. Ejecutar SQL
            result = self.executor.execute(sql)

            if not result.success:
                return AgentResponse(
                    success=False,
                    data=None,
                    error=result.error,
                    metadata={"sql_generated": sql}
                )

            # 3. Retornar resultados
            return AgentResponse(
                success=True,
                data={
                    "columns": result.columns,
                    "rows": result.rows,
                    "row_count": result.row_count
                },
                metadata={
                    "sql_generated": sql,
                    "question": query
                }
            )

        except Exception as e:
            return AgentResponse(
                success=False,
                data=None,
                error=f"Error en SQLAgent: {str(e)}"
            )
