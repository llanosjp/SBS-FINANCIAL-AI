"""
Orchestrator Agent - Agente principal que coordina los sub-agentes.
"""

import os
from pathlib import Path
from enum import Enum

from openai import OpenAI

from .base_agent import BaseAgent, AgentResponse
from .sql_agent import SQLAgent


class QueryIntent(Enum):
    """Tipos de intencion detectada en la consulta."""
    SQL_QUERY = "sql"           # Requiere datos numericos
    RAG_QUERY = "rag"           # Requiere contexto documental
    WEB_SEARCH = "web"          # Requiere busqueda web
    HYBRID = "hybrid"           # Requiere multiples fuentes
    UNKNOWN = "unknown"


class OrchestratorAgent(BaseAgent):
    """Orquestador que decide que agentes usar y combina respuestas."""

    CLASSIFICATION_PROMPT = """Eres un clasificador de consultas para un sistema de analisis financiero de la SBS Peru.

IMPORTANTE: Tenemos una base de datos LOCAL con estados financieros (EEFF) de bancos y financieras peruanas.
La base de datos contiene: periodos, entidades (BCP, BBVA, Interbank, etc.), conceptos financieros
(Utilidades, Gastos Financieros, Provisiones, Gastos Administrativos, Resultado Neto), y montos en MN/ME/Total.

Pregunta: {question}

Clasifica segun estas reglas:
- SQL: Preguntas sobre datos numericos, montos, utilidades, gastos, comparaciones, rankings, tendencias de bancos/financieras. USA ESTO para cualquier pregunta sobre datos de entidades financieras.
- RAG: Preguntas sobre politicas, normativas, explicaciones cualitativas, memorias anuales.
- WEB: Preguntas sobre noticias recientes, eventos actuales, contexto macroeconomico externo.
- HYBRID: Preguntas causales tipo "por que" que necesitan datos + contexto.

Responde UNICAMENTE con una palabra: SQL, RAG, WEB o HYBRID
"""

    SYNTHESIS_PROMPT = """Eres un analista financiero experto en el sistema financiero peruano.

Pregunta del usuario: {question}

Resultados obtenidos:
{results}

Genera una respuesta clara y concisa que:
1. Responda directamente la pregunta
2. Mencione los datos especificos encontrados
3. Si hay datos numericos, presentalos de forma clara
4. Los montos estan en miles de soles

No inventes datos. Si no hay suficiente informacion, indica que falta.
"""

    def __init__(self, db_path: str | Path, api_key: str | None = None):
        super().__init__(
            name="orchestrator",
            description="Orquestador principal que coordina sub-agentes"
        )
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=self.api_key)

        # Inicializar sub-agentes
        self.sql_agent = SQLAgent(db_path, api_key=self.api_key)
        # TODO: Agregar RAGAgent y WebAgent cuando esten listos
        # self.rag_agent = RAGAgent(...)
        # self.web_agent = WebAgent(...)

    def _classify_intent(self, question: str) -> QueryIntent:
        """Clasifica la intencion de la pregunta."""
        response = self.client.chat.completions.create(
            model="gpt-4o",
            max_tokens=50,
            temperature=0.0,
            messages=[
                {
                    "role": "user",
                    "content": self.CLASSIFICATION_PROMPT.format(question=question)
                }
            ]
        )

        intent_str = response.choices[0].message.content.strip().upper()

        intent_map = {
            "SQL": QueryIntent.SQL_QUERY,
            "RAG": QueryIntent.RAG_QUERY,
            "WEB": QueryIntent.WEB_SEARCH,
            "HYBRID": QueryIntent.HYBRID
        }

        return intent_map.get(intent_str, QueryIntent.UNKNOWN)

    def _format_sql_results(self, response: AgentResponse) -> str:
        """Formatea los resultados SQL para el prompt de sintesis."""
        if not response.success:
            return f"Error en consulta SQL: {response.error}"

        data = response.data
        if not data or not data.get("rows"):
            return "No se encontraron resultados en la base de datos."

        lines = [f"Datos SQL ({data['row_count']} registros):"]
        lines.append(f"Columnas: {', '.join(data['columns'])}")
        lines.append("Resultados:")

        for row in data["rows"][:20]:  # Limitar a 20 filas
            lines.append(f"  {row}")

        if data["row_count"] > 20:
            lines.append(f"  ... y {data['row_count'] - 20} registros mas")

        return "\n".join(lines)

    def _synthesize_response(self, question: str, results: str) -> str:
        """Genera respuesta final combinando resultados."""
        response = self.client.chat.completions.create(
            model="gpt-4o",
            max_tokens=2048,
            temperature=0.3,
            messages=[
                {
                    "role": "user",
                    "content": self.SYNTHESIS_PROMPT.format(
                        question=question,
                        results=results
                    )
                }
            ]
        )

        return response.choices[0].message.content.strip()

    def run(self, query: str, context: dict | None = None) -> AgentResponse:
        """
        Ejecuta el orquestador.

        Args:
            query: Pregunta del usuario
            context: Contexto adicional

        Returns:
            AgentResponse con la respuesta sintetizada
        """
        try:
            # 1. Clasificar intencion
            intent = self._classify_intent(query)

            results_parts = []
            metadata = {"intent": intent.value, "agents_used": []}

            # 2. Ejecutar agentes segun intencion
            if intent in [QueryIntent.SQL_QUERY, QueryIntent.HYBRID]:
                sql_response = self.sql_agent.run(query)
                results_parts.append(self._format_sql_results(sql_response))
                metadata["agents_used"].append("sql_agent")
                metadata["sql"] = sql_response.metadata.get("sql_generated") if sql_response.metadata else None

            if intent in [QueryIntent.RAG_QUERY, QueryIntent.HYBRID]:
                # TODO: Implementar RAG Agent
                results_parts.append("RAG Agent: No implementado aun")
                metadata["agents_used"].append("rag_agent")

            if intent in [QueryIntent.WEB_SEARCH, QueryIntent.HYBRID]:
                # TODO: Implementar Web Agent
                results_parts.append("Web Agent: No implementado aun")
                metadata["agents_used"].append("web_agent")

            if intent == QueryIntent.UNKNOWN:
                results_parts.append("No se pudo determinar el tipo de consulta")

            # 3. Sintetizar respuesta
            combined_results = "\n\n".join(results_parts)
            final_response = self._synthesize_response(query, combined_results)

            return AgentResponse(
                success=True,
                data=final_response,
                metadata=metadata
            )

        except Exception as e:
            return AgentResponse(
                success=False,
                data=None,
                error=f"Error en Orchestrator: {str(e)}"
            )
