"""
API FastAPI para SBS Financial AI
Expone el SQL Agent como servicio REST con streaming
"""

import os
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from langchain_community.utilities import SQLDatabase
from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent

load_dotenv()

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_FILE = PROJECT_ROOT / "data" / "02_silver" / "eeff.db"

# SQL Agent instance (singleton)
sql_agent = None


SPANISH_PREFIX = """Eres un agente experto en analisis de datos financieros de la SBS Peru.
SIEMPRE responde en ESPANOL.
Tu trabajo es responder preguntas sobre estados financieros de bancos, financieras, cajas y EDPYMEs.

Los montos estan en miles de soles.
La columna 'entidad' contiene los nombres de las instituciones financieras.
La columna 'concepto' contiene las partidas contables (ACTIVO, PASIVO, PATRIMONIO, etc).
La columna 'periodo' tiene formato YYYYMM (ej: 202312 = diciembre 2023).
La columna 'total' es la suma de mn (moneda nacional) + me (moneda extranjera).

Responde de forma clara y concisa en espanol."""


def get_sql_agent():
    """Obtiene o crea el SQL Agent (singleton)"""
    global sql_agent

    if sql_agent is None:
        if not DB_FILE.exists():
            raise FileNotFoundError(f"Base de datos no encontrada: {DB_FILE}")

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY no configurada")

        db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")
        llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0, api_key=api_key)

        sql_agent = create_sql_agent(
            llm=llm,
            db=db,
            agent_type="zero-shot-react-description",
            verbose=False,
            max_iterations=10,
            max_execution_time=30,
            prefix=SPANISH_PREFIX,
        )

    return sql_agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa el agente al arrancar"""
    try:
        get_sql_agent()
        print("[OK] SQL Agent inicializado")
    except Exception as e:
        print(f"[WARN] SQL Agent no inicializado: {e}")
    yield


app = FastAPI(
    title="SBS Financial AI API",
    description="API para consultas en lenguaje natural sobre datos financieros de la SBS Peru",
    version="1.0.0",
    lifespan=lifespan
)

# CORS para permitir requests desde el frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Models
# ============================================================================

class ChatRequest(BaseModel):
    message: str
    chat_history: Optional[List[Dict[str, str]]] = None


class ChatResponse(BaseModel):
    response: str
    success: bool
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    database: str
    agent: str


# ============================================================================
# Endpoints
# ============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Verifica el estado del servicio"""
    db_status = "ok" if DB_FILE.exists() else "not_found"

    try:
        get_sql_agent()
        agent_status = "ok"
    except Exception as e:
        agent_status = f"error: {str(e)}"

    return HealthResponse(
        status="healthy" if db_status == "ok" and agent_status == "ok" else "unhealthy",
        database=db_status,
        agent=agent_status
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Endpoint principal para consultas al SQL Agent
    """
    try:
        agent = get_sql_agent()
        response = agent.invoke({"input": request.message})
        answer = response.get("output", "No se pudo generar una respuesta")

        return ChatResponse(response=answer, success=True)

    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        return ChatResponse(response="", success=False, error=str(e))


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Endpoint con streaming para respuestas en tiempo real (SSE)
    """
    async def generate():
        try:
            agent = get_sql_agent()

            # Enviar status inicial
            yield f"data: {json.dumps({'type': 'status', 'content': 'Procesando consulta...'})}\n\n"

            # Ejecutar agente
            response = agent.invoke({"input": request.message})
            answer = response.get("output", "No se pudo generar una respuesta")

            # Enviar respuesta completa
            yield f"data: {json.dumps({'type': 'response', 'content': answer})}\n\n"

            # Enviar fin
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@app.get("/api/info")
async def get_info():
    """Informacion sobre la base de datos"""
    if not DB_FILE.exists():
        raise HTTPException(status_code=503, detail="Base de datos no disponible")

    try:
        db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")
        schema = db.get_table_info()

        return {
            "database": str(DB_FILE),
            "schema": schema,
            "tables": db.get_usable_table_names()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
