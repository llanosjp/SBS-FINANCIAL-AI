"""
Base Agent - Clase base para todos los agentes del sistema.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class AgentResponse:
    """Respuesta estandar de un agente."""
    success: bool
    data: Any
    error: str | None = None
    metadata: dict | None = None


class BaseAgent(ABC):
    """Clase base abstracta para todos los agentes."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    @abstractmethod
    def run(self, query: str, context: dict | None = None) -> AgentResponse:
        """
        Ejecuta el agente con una consulta.

        Args:
            query: Consulta o pregunta del usuario
            context: Contexto adicional (historial, metadata, etc.)

        Returns:
            AgentResponse con el resultado
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name='{self.name}')"
