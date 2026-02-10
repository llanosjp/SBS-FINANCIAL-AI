#!/usr/bin/env python3
"""
SBS Financial AI - Punto de entrada principal.
"""

import sys
from pathlib import Path

# Cargar variables de entorno
from dotenv import load_dotenv
load_dotenv()

# Agregar src al path
sys.path.insert(0, str(Path(__file__).parent))

from src.agents import OrchestratorAgent


def main():
    """CLI interactivo para probar el agente."""
    db_path = Path(__file__).parent / "data" / "sbs_financial.db"

    if not db_path.exists():
        print(f"Error: Base de datos no encontrada en {db_path}")
        print("Ejecuta primero: python etl/load_sqlite.py")
        sys.exit(1)

    print("=" * 60)
    print("SBS Financial AI - Agente Multi-fuente")
    print("=" * 60)
    print("Escribe tu pregunta sobre el sistema financiero peruano.")
    print("Escribe 'salir' para terminar.\n")

    agent = OrchestratorAgent(db_path)

    while True:
        try:
            question = input("\nPregunta: ").strip()

            if not question:
                continue

            if question.lower() in ["salir", "exit", "quit"]:
                print("Hasta luego!")
                break

            print("\nProcesando...")
            response = agent.run(question)

            if response.success:
                print(f"\n{response.data}")

                if response.metadata:
                    print(f"\n[Agentes usados: {', '.join(response.metadata.get('agents_used', []))}]")
                    if response.metadata.get("sql"):
                        print(f"[SQL: {response.metadata['sql'][:100]}...]")
            else:
                print(f"\nError: {response.error}")

        except KeyboardInterrupt:
            print("\n\nInterrumpido. Hasta luego!")
            break
        except Exception as e:
            print(f"\nError: {e}")


if __name__ == "__main__":
    main()
