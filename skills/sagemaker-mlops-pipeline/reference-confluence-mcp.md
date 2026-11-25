# Reference: Confluence MCP — setup, uso y restricciones

Load al inicio de sesión para verificar disponibilidad, o cuando necesites consultar documentación normativa del framework.

## Propósito

El MCP `atlassian-rovo` da acceso de **solo lectura** a la documentación normativa del equipo de MLOps en Confluence. Es la fuente de verdad para:
- Cómo funciona cada pipeline (training, inference, monitoring)
- Qué parámetros soporta el framework
- Cómo se despliega
- Cómo se configuran classifiers/DreamCore

**NO es** para explorar Confluence libremente. Solo se accede a páginas dentro de la carpeta de documentación del pipeline batch.

---

## ⚠️ RESTRICCIÓN DE ACCESO — SIN FILTRO DE SERVIDOR

Este MCP (`atlassian-rovo` vía `mcp-remote`) **NO tiene filtros duros a nivel servidor**. El servidor permite acceder a cualquier page/space de Confluence. La limitación es 100% por estas instrucciones.

**Esto significa**: si no seguís las reglas, el agente PUEDE acceder a contenido fuera del scope. Por eso estas reglas son MANDATORY, no sugerencias.

### Scope permitido (HARD RULES)

| Recurso | Permitido |
|---------|-----------|
| **Ancestors válidos** | `144335831251` (docs pipelines batch), `144337797252` (servicios AWS/conceptos) |
| **Pages permitidas** | Solo IDs en lookup table + descendientes directos de los ancestors |
| **Operaciones** | Solo lectura: `getConfluencePage`, `searchConfluenceUsingCql`, `getConfluencePageDescendants`, `getConfluenceSpaces` |
| **Escritura / Jira** | PROHIBIDO — nunca usar tools de escritura ni tools de Jira |

### Lo que NO podés hacer

- Buscar sin constraint `ancestor in (144335831251, 144337797252)` en CQL
- Leer pages con IDs que no están en la lookup table NI son descendientes de los ancestors
- Seguir links a pages fuera de los ancestors (si una page referencia otra fuera del scope, ignorar)
- Usar tools de creación/edición de pages
- Usar cualquier tool de Jira
- Buscar en spaces que no sean la carpeta batch

---

## Cuándo usarlo

| Situación | Acción |
|-----------|--------|
| Pregunta cubierta por `reference-*.md` | Usar reference. NO ir a Confluence. |
| Concepto no cubierto por references | Consultar Confluence via lookup table |
| Usuario pregunta algo que contradice references | Verificar en Confluence cuál es versión actual |
| Necesitás más detalle sobre un patrón de un reference | Ir a page de Confluence correspondiente |

**Regla**: references primero, Confluence si no alcanza. No cargar pages "por las dudas".

---

## Cómo usarlo

### Leer una page conocida (lookup table)

```
Tool: getConfluencePage
Params:
  cloudId: "itti-digital.atlassian.net"
  pageId: "<id_de_la_tabla>"
  contentFormat: "markdown"
```

**Solo usar page IDs de la lookup table o descendientes de los ancestors.** Si no sabés el ID exacto, buscar primero con CQL.

### Buscar contenido

```
Tool: searchConfluenceUsingCql
Params:
  cloudId: "itti-digital.atlassian.net"
  cql: "ancestor in (144335831251, 144337797252) AND type = page AND text ~ \"término\""
  limit: 10
```

**La constraint `ancestor in (144335831251, 144337797252)` es OBLIGATORIA en TODA búsqueda.**

#### Ejemplos

✅ CORRECTO:
```
cql: "ancestor in (144335831251, 144337797252) AND type = page AND text ~ \"batch transform\""
```

❌ INCORRECTO (sin ancestor — busca en TODO Confluence):
```
cql: "type = page AND text ~ \"batch transform\""
```

❌ INCORRECTO (ancestor equivocado):
```
cql: "ancestor = 999999999 AND type = page AND text ~ \"batch transform\""
```

❌ INCORRECTO (space filter en vez de ancestor):
```
cql: "space = \"MLOPS\" AND type = page AND text ~ \"batch transform\""
```

### Explorar descendientes

```
Tool: getConfluencePageDescendants
Params:
  cloudId: "itti-digital.atlassian.net"
  pageId: "144335831251"
```

Útil para ver qué sub-pages hay si necesitás descubrir contenido nuevo dentro del scope.

---

## Lookup table (page IDs permitidas)

| Tema | Page ID |
|------|---------|
| Training pipeline / DAG-1 | `144336748769` |
| Inference pipeline / DAG-2 | `144336388370` |
| Monitoring pipeline / DAG-3 | `144336945360` |
| Pipeline custom | `144337633379` |
| Deployment, CI/CD, branches | `144363257894` |
| Cómo probar / Airflow UI | `144369287190` |
| Logs (CloudWatch, Airflow) | `144477782110` |
| Classifiers / DreamCore | `144476143747` |
| Introducción framework batch | `144335962334` |

Si una page dentro del scope referencia OTRA page dentro del mismo ancestor, podés seguir ese link. Si apunta fuera del ancestor, **no seguirlo**.

---

## Setup e instalación

Config en archivo MCP del agente:

| Agente | Archivo de config |
|--------|-------------------|
| Kiro | `.kiro/settings/mcp.json` o `~/.kiro/settings/mcp.json` |
| Cursor | `.cursor/mcp.json` |
| GitHub Copilot | `.github/copilot/mcp.json` |
| Windsurf | `.windsurf/mcp.json` |

### Configuración actual

**Kiro** (`.kiro/settings/mcp.json`):
```json
{
  "mcpServers": {
    "atlassian-rovo": {
      "url": "https://mcp.atlassian.com/v1/mcp/authv2",
      "disabled": false,
      "autoApprove": [
        "getConfluencePage",
        "searchConfluenceUsingCql",
        "getConfluenceSpaces",
        "getConfluencePageDescendants"
      ]
    }
  }
}
```

**Cursor** (`.cursor/mcp.json`):
```json
{
  "mcpServers": {
    "atlassian-rovo": {
      "url": "https://mcp.atlassian.com/v1/mcp/authv2"
    }
  }
}
```

**Notas**:
- Usa conexión directa vía `url` (Streamable HTTP). NO usar `mcp-remote` — es método legacy que causa problemas de estabilidad
- `autoApprove` incluye solo tools de lectura
- Kiro y Cursor modernos soportan `url` nativo para remote MCP servers (sin proxy stdio)
- **NO soporta filtros de servidor** como `CONFLUENCE_SPACES_FILTER` — eso es del paquete `mcp-atlassian` (sooperset), que es otro MCP distinto
- La autenticación se configura al primer uso (OAuth con Atlassian, abre browser)

### Health check protocol

**Run this at skill activation (SKILL.md step 1). Not optional.**

#### Step 1: Probe

Call:
```
Tool: getConfluencePage
Params:
  cloudId: "itti-digital.atlassian.net"
  pageId: "144335962334"
  contentFormat: "markdown"
```

- ✅ Returns page titled "Introducción a procesos Batch" → MCP healthy. Continue.
- ❌ Any error → go to Step 2.

#### Step 2: Diagnose

Classify the failure:

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| Tool not found / not available | MCP server not loaded by IDE | Config missing or IDE didn't connect. Check config file exists (see Setup table above). Ask user to open MCP panel and verify server status. |
| 401 / 403 / auth error | OAuth token expired or revoked | Ask user to re-authenticate: MCP panel → `atlassian-rovo` → Reconnect (triggers OAuth flow in browser). |
| Timeout / connection refused | Network issue or Atlassian outage | Retry once. If persists, inform user — may be transient. |
| `disabled: true` in config | Server intentionally disabled | Ask user if they want to re-enable. |
| Unknown error | — | Show exact error to user. Do not guess. |

#### Step 3: Act

1. If the fix requires user action (re-auth, UI interaction): tell them exactly what to do, wait for confirmation, then re-run probe.
2. If the fix is config-based and you can edit the file: propose the edit, apply after user confirms, then re-run probe.
3. After fix: re-run probe (Step 1). If still failing, show the new error — do not loop more than twice.

#### Step 4: Degrade gracefully

If MCP cannot be restored after user interaction:
```
⚠️ MCP `atlassian-rovo` no disponible tras intentar fix.

Puedo seguir trabajando con los reference-*.md locales, pero:
- No puedo verificar si la documentación de Confluence está actualizada
- No puedo resolver dudas conceptuales no cubiertas por references
- Si encontrás inconsistencias, puede ser por docs desactualizadas

Cuando quieras reintentar la conexión, decime "verificar MCP".
```

Continue with references only. Do NOT silently pretend Confluence is available.
