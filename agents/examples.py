#!/usr/bin/env python3
"""
Ejemplos de preguntas que puedes hacerle al SQL Agent
"""

from sql_agent import SBSFinancialAgent


def run_examples():
    """
    Ejecuta una serie de preguntas de ejemplo
    """
    print("=" * 70)
    print("SBS FINANCIAL AI - EJEMPLOS DE PREGUNTAS")
    print("=" * 70)
    print()

    # Inicializar agente (verbose=False para output más limpio)
    agent = SBSFinancialAgent(verbose=False)

    # Lista de preguntas de ejemplo
    questions = [
        "¿Cuántas entidades financieras diferentes hay en la base de datos?",
        "¿Cuántos periodos diferentes están disponibles?",
        "Muestra las 5 entidades con mayor total de activos en el último periodo",
        "¿Cuál es el total de provisiones del BCP?",
        "Compara las utilidades de Interbank y BBVA",
        "¿Qué banco tiene más gastos financieros?",
        "Lista las 3 entidades con mayores gastos administrativos",
        "¿Cuál es el total de patrimonio de Scotiabank?",
    ]

    # Ejecutar cada pregunta   
    for i, question in enumerate(questions, 1):
        print(f"\n{'='*70}")
        print(f"PREGUNTA {i}/{len(questions)}")
        print(f"{'='*70}")
        print(f"❓ {question}")
        print()

        try:
            answer = agent.ask(question)
            print(f"✅ RESPUESTA:")
            print(answer)
        except Exception as e:
            print(f"❌ ERROR: {e}")

        print()
        input("Presiona Enter para continuar...")

    print("\n" + "=" * 70)
    print("✅ EJEMPLOS COMPLETADOS")
    print("=" * 70)


if __name__ == "__main__":
    run_examples()
