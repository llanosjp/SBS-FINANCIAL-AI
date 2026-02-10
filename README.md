# FintelliSBS - Financial Intelligence for Peruvian Banking

Sistema RAG que permite consultar datos financieros del sector bancario peruano (SBS) usando lenguaje natural. Procesa estados financieros oficiales de la Superintendencia de Banca, Seguros y AFP, y los expone a traves de un agente de IA que traduce preguntas en espanol a queries SQL.

## El Problema

Los estados financieros de la SBS se publican como archivos Excel con estructura compleja (multiples hojas, entidades como columnas, conceptos como filas). Analizar tendencias o comparar bancos requiere trabajo manual repetitivo. FintelliSBS automatiza este proceso y permite hacer preguntas directas como _"Cual banco tiene mas utilidades?"_.

## Arquitectura

```mermaid
graph TD
    A[Archivos Excel SBS] -->|ETL Pipeline| B[Bronze: Consolidado]
    B -->|Homologacion| C[Silver: SQLite DB]
    C --> D[SQL Agent]
    D -->|OpenAI GPT-4o| E[Genera SQL]
    E -->|SQLExecutor| F[Ejecuta Query]

    G[Usuario] -->|Pregunta en espanol| H[Orchestrator Agent]
    H -->|Clasifica intent| D
    H -->|intent: RAG| I[RAG Agent - WIP]
    H -->|intent: WEB| J[Web Agent - WIP]

    F --> K[Sintesis de respuesta]
    K --> L[FastAPI REST API]
    L --> M[Frontend Next.js]
    L --> N[CLI interactivo]
```

### Flujo de datos

```
SBS Excel (.xls)  -->  ETL (pandas)  -->  SQLite  -->  SQL Agent (GPT-4o)  -->  API/CLI
```

1. **ETL Pipeline**: Descarga y procesa archivos Excel de la SBS, detecta estructura dinamica, consolida y normaliza
2. **Orchestrator Agent**: Clasifica la intencion del usuario (SQL/RAG/WEB) y enruta al sub-agente correcto
3. **SQL Agent**: Convierte lenguaje natural a SQL usando GPT-4o, ejecuta contra SQLite
4. **FastAPI API**: Expone endpoints REST con soporte SSE streaming
5. **Frontend Next.js**: Interfaz de chat para interactuar con el sistema

## Ejemplos de Consultas

### 1. Ranking de entidades por utilidades

**Pregunta:** _"Cuales son los 5 bancos con mayores utilidades en el ultimo periodo?"_

**SQL generado:**
```sql
SELECT entidad_homologado, total
FROM eeff
WHERE concepto_homologado LIKE '%Resultado Neto%'
  AND tipo_entidad = 'BANCOS'
ORDER BY total DESC
LIMIT 5
```

**Respuesta:**
> Los 5 bancos con mayores utilidades (Resultado Neto) en el ultimo periodo disponible son:
> 1. BCP - S/ 1,245,320 miles
> 2. BBVA Peru - S/ 523,180 miles
> 3. Scotiabank Peru - S/ 412,750 miles
> 4. Interbank - S/ 389,200 miles
> 5. BanBif - S/ 98,430 miles

### 2. Comparacion entre entidades

**Pregunta:** _"Compara los gastos financieros de Interbank y BBVA"_

**SQL generado:**
```sql
SELECT entidad_homologado, periodo, total
FROM eeff
WHERE concepto_homologado LIKE '%Gastos Financieros%'
  AND (entidad_homologado LIKE '%Interbank%' OR entidad_homologado LIKE '%BBVA%')
ORDER BY periodo DESC, entidad_homologado
```

**Respuesta:**
> Comparando los gastos financieros de ambas entidades:
> - BBVA Peru: S/ 1,890,450 miles (ultimo periodo)
> - Interbank: S/ 1,234,560 miles (ultimo periodo)
> BBVA presenta gastos financieros un 53% superiores a Interbank.

### 3. Exploracion de datos

**Pregunta:** _"Cuantas entidades financieras hay en la base de datos y de que tipos?"_

**SQL generado:**
```sql
SELECT tipo_entidad, COUNT(DISTINCT entidad_homologado) as cantidad
FROM eeff
GROUP BY tipo_entidad
ORDER BY cantidad DESC
```

**Respuesta:**
> La base de datos contiene entidades de los siguientes tipos:
> - BANCOS: 17 entidades
> - CAJAS_MUNICIPALES: 12 entidades
> - FINANCIERAS: 9 entidades
> - EDPYME: 7 entidades
> - CAJAS_RURALES: 5 entidades
> Total: 50 entidades del sistema financiero peruano.

## Stack Tecnologico

| Capa | Tecnologia |
|------|-----------|
| **ETL** | Python, Pandas, openpyxl, xlrd |
| **Base de datos** | SQLite (via SQLAlchemy) |
| **LLM** | OpenAI GPT-4o |
| **Orquestacion** | Custom agents (sin framework pesado) |
| **API** | FastAPI + Uvicorn (SSE streaming) |
| **Frontend** | Next.js 14, React 18, Tailwind CSS |
| **Datos** | SBS Peru - Estados Financieros oficiales |

## Estructura del Proyecto

```
FintelliSBS/
├── app.py                    # CLI interactivo
├── api/
│   └── main.py               # FastAPI REST API con streaming
├── src/
│   ├── agents/
│   │   ├── base_agent.py      # Clase base abstracta
│   │   ├── sql_agent.py       # NL -> SQL con GPT-4o
│   │   └── orchestrator_agent.py  # Clasificacion + enrutamiento
│   └── tools/
│       └── sql_executor.py    # Ejecucion segura (solo SELECT)
├── etl/
│   ├── download_sbs.py        # Descarga datos SBS
│   ├── eeff_ingest.py         # Procesa Excel -> Consolidado
│   ├── homologar_eeff.py      # Estandariza conceptos/entidades
│   └── load_sqlite.py         # Carga a SQLite
├── config/
│   └── agents_config.yaml     # Configuracion de agentes
├── frontend/                  # Next.js chat UI
│   ├── app/page.tsx           # Pagina principal con chat
│   └── app/api/chat/route.ts  # API route (NL -> SQL -> respuesta)
├── data/                      # Excluido de git (ver Setup)
│   ├── 00_raw/                # Excel originales SBS
│   ├── 01_bronze/             # Consolidado
│   └── 02_silver/             # SQLite procesado
├── .env.example
├── requirements.txt
└── README.md
```

## Setup

### Requisitos

- Python 3.10+
- API Key de OpenAI ([obtener aqui](https://platform.openai.com/api-keys))
- Node.js 18+ (solo si quieres usar el frontend)

### Instalacion

```bash
# 1. Clonar repositorio
git clone https://github.com/llanosjp/SBS-FINANCIAL-AI.git
cd SBS-FINANCIAL-AI

# 2. Crear entorno virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar API key
copy .env.example .env       # Windows
# cp .env.example .env       # Linux/Mac
# Editar .env y agregar tu OPENAI_API_KEY
```

### Preparar datos

```bash
# Descargar archivos de la SBS (coloca archivos .xls en data/00_raw/eeff/<tipo_entidad>/)
python etl/download_sbs.py

# Procesar y consolidar
python etl/eeff_ingest.py

# Homologar conceptos
python etl/homologar_eeff.py

# Cargar a SQLite
python etl/load_sqlite.py
```

### Usar

```bash
# Opcion 1: CLI interactivo
python app.py

# Opcion 2: API REST
uvicorn api.main:app --reload --port 8000
# Luego abrir http://localhost:8000/docs para Swagger UI

# Opcion 3: Frontend (requiere Node.js)
cd frontend
npm install
npm run dev
# Abrir http://localhost:3000
```

## Decisiones de Diseno

- **Agentes custom vs LangChain puro**: El orchestrator y SQL agent en `src/` usan OpenAI directamente para mayor control. La API en `api/main.py` usa LangChain para comparar ambos enfoques.
- **SQLite como base de datos**: Suficiente para el volumen de datos de la SBS (~50 entidades, ~12 periodos). Sin necesidad de infraestructura externa.
- **Solo SELECT**: El `SQLExecutor` rechaza cualquier query que no sea SELECT, previniendo modificaciones accidentales.
- **Homologacion de datos**: Los nombres de conceptos y entidades varian entre periodos en los archivos SBS. El ETL los estandariza para permitir queries consistentes.

## Roadmap

- [x] ETL Pipeline (descarga, ingesta, homologacion, carga)
- [x] SQL Agent con GPT-4o
- [x] Orchestrator Agent con clasificacion de intent
- [x] FastAPI REST API con SSE streaming
- [x] Frontend Next.js con chat UI
- [ ] RAG Agent para documentos cualitativos (memorias anuales, normativas)
- [ ] Web Agent para noticias y contexto macroeconomico
- [ ] Evaluacion automatica de queries (accuracy benchmarks)
- [ ] Deploy en cloud (Railway/Render)

## Licencia

MIT

## Autor

**Jean Pierre Llanos Gutierrez**
