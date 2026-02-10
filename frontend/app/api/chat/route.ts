import Database from "better-sqlite3";
import OpenAI from "openai";
import path from "path";

const DB_PATH = path.join(process.cwd(), "..", "data", "sbs_financial.db");

function getDbInfo() {
  const db = new Database(DB_PATH, { readonly: true });

  const columns = db.pragma("table_info(eeff)") as { name: string; type: string }[];
  const schema = "Tabla: eeff\nColumnas:\n" + columns.map((c) => `  - ${c.name} (${c.type})`).join("\n");

  const entidades = db
    .prepare("SELECT DISTINCT entidad_homologado FROM eeff WHERE entidad_homologado IS NOT NULL LIMIT 10")
    .all()
    .map((r: any) => r.entidad_homologado);

  const conceptos = db
    .prepare("SELECT DISTINCT concepto_homologado FROM eeff WHERE concepto_homologado IS NOT NULL LIMIT 10")
    .all()
    .map((r: any) => r.concepto_homologado);

  const periodos = db
    .prepare("SELECT DISTINCT periodo FROM eeff ORDER BY periodo DESC LIMIT 6")
    .all()
    .map((r: any) => r.periodo);

  const tipos = db
    .prepare("SELECT DISTINCT tipo_entidad FROM eeff")
    .all()
    .map((r: any) => r.tipo_entidad);

  db.close();
  return { schema, entidades, conceptos, periodos, tipos };
}

function executeQuery(sql: string): { columns: string[]; rows: any[]; error?: string } {
  const cleaned = sql.replace(/^```sql\s*/i, "").replace(/```\s*$/, "").replace(/;\s*$/, "").trim();
  if (!cleaned.toUpperCase().startsWith("SELECT")) {
    return { columns: [], rows: [], error: "Solo se permiten queries SELECT" };
  }

  const db = new Database(DB_PATH, { readonly: true });
  try {
    const stmt = db.prepare(sql);
    const rows = stmt.all();
    const columns = rows.length > 0 ? Object.keys(rows[0] as object) : [];
    return { columns, rows };
  } catch (e: any) {
    return { columns: [], rows: [], error: e.message };
  } finally {
    db.close();
  }
}

function json(data: any, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export async function POST(req: Request) {
  try {
    const { message } = await req.json();

    if (!message) {
      return json({ error: "message is required" }, 400);
    }

    const apiKey = process.env.OPENAI_API_KEY;
    if (!apiKey) {
      return json({ error: "OPENAI_API_KEY not configured" }, 500);
    }

    const client = new OpenAI({ apiKey });
    const info = getDbInfo();

    // Step 1: Generate SQL
    const sqlResponse = await client.chat.completions.create({
      model: "gpt-4o",
      max_tokens: 1024,
      temperature: 0,
      messages: [
        {
          role: "system",
          content: `Eres un experto en SQL especializado en datos financieros de la SBS Peru.
Convierte preguntas en lenguaje natural a queries SQL validas para SQLite.

${info.schema}

Valores de ejemplo:
- Entidades: ${info.entidades.slice(0, 5).join(", ")}
- Conceptos: ${info.conceptos.slice(0, 5).join(", ")}
- Periodos: ${info.periodos.slice(0, 5).join(", ")}
- Tipos: ${info.tipos.join(", ")}

MAPEO DE TERMINOS COMUNES (IMPORTANTE - usa estos valores exactos):
- "utilidades" o "ganancias" = concepto_homologado = 'RESULTADO NETO DEL EJERCICIO'
- "activos" o "total activo" = concepto_homologado = 'TOTAL ACTIVO'
- "pasivos" o "total pasivo" = concepto_homologado = 'TOTAL PASIVO'
- "patrimonio" = concepto_homologado = 'PATRIMONIO'
- "gastos financieros" = concepto_homologado = 'GASTOS FINANCIEROS'
- "gastos administrativos" = concepto_homologado = 'GASTOS ADMINISTRATIVOS'
- "ingresos financieros" = concepto_homologado = 'INGRESOS FINANCIEROS'
- "provisiones" = concepto_homologado = 'PROVISIONES PARA CREDITOS DIRECTOS'
- "depositos" = concepto_homologado = 'OBLIGACIONES CON EL PUBLICO'
- "margen financiero" = concepto_homologado = 'MARGEN FINANCIERO BRUTO'

REGLAS:
1. SOLO genera queries SELECT
2. Usa concepto_homologado para conceptos financieros
3. Usa entidad_homologado para bancos/financieras
4. Para conceptos clave usa = con el valor exacto del MAPEO arriba
5. Para otros conceptos usa LIKE con %
6. Periodo formato YYYYMM (202510 = octubre 2025)
7. Montos en miles de soles
8. Columnas de montos: mn, me, total
9. Filtra entidad_homologado IS NOT NULL para evitar nulls
10. Para el ultimo periodo usa: (SELECT MAX(periodo) FROM eeff)

Responde UNICAMENTE con la query SQL, sin explicaciones ni markdown.`,
        },
        { role: "user", content: message },
      ],
    });

    let sql = sqlResponse.choices[0].message.content?.trim() || "";
    // Clean up: remove markdown code blocks and trailing semicolons
    sql = sql.replace(/^```sql\s*/i, "").replace(/```\s*$/, "").replace(/;\s*$/, "").trim();

    // Step 2: Execute SQL
    const result = executeQuery(sql);

    if (result.error) {
      return json({ response: `Error ejecutando la consulta: ${result.error}`, sql, success: false });
    }

    // Step 3: Synthesize response
    const dataStr =
      result.rows.length > 0
        ? `Columnas: ${result.columns.join(", ")}\nResultados (${result.rows.length} filas):\n${JSON.stringify(result.rows.slice(0, 20), null, 2)}`
        : "No se encontraron resultados.";

    const synthesisResponse = await client.chat.completions.create({
      model: "gpt-4o",
      max_tokens: 2048,
      temperature: 0.3,
      messages: [
        {
          role: "user",
          content: `Eres un analista financiero experto en el sistema financiero peruano.

Pregunta del usuario: ${message}

SQL ejecutado: ${sql}

Resultados:
${dataStr}

Genera una respuesta clara y concisa que:
1. Responda directamente la pregunta
2. Mencione datos especificos
3. Presenta numeros de forma clara
4. Los montos estan en miles de soles

No inventes datos.`,
        },
      ],
    });

    const answer = synthesisResponse.choices[0].message.content?.trim() || "No se pudo generar respuesta";

    return json({ response: answer, sql, success: true, row_count: result.rows.length });
  } catch (error: any) {
    console.error("Chat API error:", error);
    return json({ error: error.message || "Internal server error", success: false }, 500);
  }
}
