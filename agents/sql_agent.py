#!/usr/bin/env python3
"""
SQL Agent - Responde preguntas en lenguaje natural sobre los datos financieros SBS
usando LangChain y OpenAI.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent

# Load environment variables
load_dotenv()

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DB_FILE = PROJECT_ROOT / "data" / "02_silver" / "eeff.db"


SPANISH_PREFIX = """Eres un agente experto en analisis de datos financieros de la SBS Peru.
SIEMPRE responde en ESPANOL.
Tu trabajo es responder preguntas sobre estados financieros de bancos, financieras, cajas y EDPYMEs.

Los montos estan en miles de soles.
La columna 'entidad' contiene los nombres de las instituciones financieras.
La columna 'concepto' contiene las partidas contables (ACTIVO, PASIVO, PATRIMONIO, etc).
La columna 'periodo' tiene formato YYYYMM (ej: 202312 = diciembre 2023).
La columna 'total' es la suma de mn (moneda nacional) + me (moneda extranjera).

Responde de forma clara y concisa en espanol."""


class SBSFinancialAgent:
    """
    Agente de IA que responde preguntas sobre datos financieros SBS
    """

    def __init__(self, verbose: bool = True):
        """
        Inicializa el agente SQL

        Args:
            verbose: Si True, muestra el proceso de razonamiento del agente
        """
        # Verificar que existe la base de datos
        if not DB_FILE.exists():
            raise FileNotFoundError(
                f"Base de datos no encontrada: {DB_FILE}\n"
                f"Ejecuta primero: python etl/excel_to_sqlite.py"
            )

        # Verificar API Key
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY no encontrada.\n"
                "1. Copia el archivo .env.example a .env\n"
                "2. Agrega tu API key de OpenAI en el archivo .env"
            )

        # Conectar a la base de datos
        self.db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")

        # Crear LLM (modelo de lenguaje)
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0,
            api_key=api_key
        )

        # Crear el agente SQL con instrucciones en espanol
        self.agent = create_sql_agent(
            llm=self.llm,
            db=self.db,
            agent_type="zero-shot-react-description",
            verbose=verbose,
            max_iterations=10,
            max_execution_time=30,
            prefix=SPANISH_PREFIX,
        )

        print("[OK] SQL Agent inicializado correctamente")
        print(f"[DB] Base de datos: {DB_FILE}")
        print(f"[AI] Modelo: gpt-3.5-turbo")
        print("-" * 70)

    def ask(self, question: str) -> str:
        """
        Hace una pregunta al agente

        Args:
            question: Pregunta en lenguaje natural

        Returns:
            Respuesta del agente
        """
        try:
            response = self.agent.invoke({"input": question})
            return response.get("output", "No se pudo generar una respuesta")
        except Exception as e:
            return f"Error: {str(e)}"

    def get_schema_info(self) -> str:
        """
        Retorna información sobre el esquema de la base de datos
        """
        return self.db.get_table_info()


def main():
    """
    Función principal para pruebas interactivas
    """
    print("=" * 70)
    print("SBS FINANCIAL AI - SQL AGENT")
    print("=" * 70)
    print()

    try:
        # Inicializar agente
        agent = SBSFinancialAgent(verbose=True)

        # Modo interactivo
        print("\nModo interactivo (escribe 'salir' para terminar)")
        print("Ejemplos de preguntas:")
        print("  - Cuantas entidades diferentes hay en la base de datos?")
        print("  - Cual es el total de activos del BCP en el ultimo periodo?")
        print("  - Muestra las 5 entidades con mayores utilidades")
        print("  - Cual es la tendencia de provisiones de Interbank?")
        print()

        while True:
            question = input("\nTu pregunta: ").strip()

            if not question:
                continue

            if question.lower() in ["salir", "exit", "quit"]:
                print("\nHasta luego!")
                break

            print("\nProcesando...\n")
            answer = agent.ask(question)
            print(f"\nRespuesta:\n{answer}")
            print("-" * 70)

    except FileNotFoundError as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nPrograma interrumpido por el usuario")
        sys.exit(0)


if __name__ == "__main__":
    main()
