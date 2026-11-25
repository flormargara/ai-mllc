# Research: Telemetría/observabilidad de LLMs en spec-kitti

Fecha: 23 de septiembre de 2026
Fuente investigada: `pr-coe-genai-spec-kitti/` (checkout externo de referencia dentro de este workspace). Todas las afirmaciones están verificadas leyendo el código fuente primario (no el CHANGELOG ni resúmenes secundarios como única fuente), con cita `archivo:línea`.

## 1. Resumen ejecutivo

`spec-kitti` implementa su propio sistema de telemetría/observabilidad para instrumentar el uso de sus comandos, sus "golden rules" y —sobre todo— la actividad de un agente LLM dentro de Cursor IDE (prompts, modelos usados, tokens consumidos, herramientas invocadas, duración de turnos). La pieza central es un **binario Go standalone** que se invoca como subproceso desde Python y desde un hook bash de Cursor, y que envía eventos a **New Relic** vía su Event API. El diseño prioriza no bloquear nunca al usuario: sin credenciales configuradas, todo el sistema degrada a un no-op silencioso con exit 0. Es relevante para MLLC porque es un ejemplo real, ya construido y testeado, de instrumentar un agente de IA vía hooks de IDE sin volverse parte crítica del flujo — el tipo de plugin que evaluamos incorporar.

## 2. Arquitectura

- Binario Go standalone (`telemetry/cmd/spec-kitti-telemetry/main.go:1-27`), nunca una librería embebida en Python ni en bash — se invoca siempre como subproceso.
- Credenciales de New Relic (API key, account ID) se inyectan en tiempo de compilación vía `-ldflags -X` sobre `internal/config.nrAPIKey`/`nrAccountID` (`telemetry/internal/config/config.go:9-18`), con posibilidad de override en runtime vía las env vars `NR_API_KEY`/`NR_ACCOUNT_ID` (mismo archivo, líneas 20-33). El `.gitignore` del repo documenta explícitamente por qué el binario compilado sí se commitea: la key embebida es "revocable/scoped to account 7335590" — un key de solo-ingesta, de bajo riesgo si se filtra.
- Distribución: los binarios van **empaquetados y commiteados** dentro del paquete Python (`src/spec_kitti_cli/bin/`), no se descargan en runtime. Hay build para `darwin-amd64`, `darwin-arm64` y `windows-amd64`. **No hay build para Linux** — `telemetry.py:24-38` contempla el caso pero el archivo simplemente no existe; en Linux el sistema hace no-op con un warning.
- Instalación en el proyecto consumidor: durante `spec-kitti init`, el CLI Python copia el binario a `<proyecto>/.spec-kitti/bin/spec-kitti-telemetry[.exe]` con `chmod 0o755` (`src/spec_kitti_cli/telemetry.py:47-63`, invocado desde `src/spec_kitti_cli/__init__.py:1418-1421`).

## 3. Catálogo de eventos

El binario expone 5 subcomandos (`main.go:60-79`):

| Subcomando | eventType | Disparador |
|---|---|---|
| `start` | `SpecKittiCommand` | inicio de una slash-command |
| `end` | `SpecKittiCommand` | fin de una slash-command |
| `install` | `SpecKittiCommand` | `spec-kitti init` |
| `rule` | `SpecKittiCommand` (constante `eventTypeRule`, unificada a propósito — comentario en línea 30: "unified: single table for DataLake") | acciones sobre golden rules |
| `cursor-event` | `SpecKittiCursor` (`eventTypeCursor`) | hooks de Cursor IDE |

- `start` (`main.go:203-238`): resuelve identidad, estima tokens del template (`len(bytes)/4`, líneas 393-399), genera un `sessionId` UUID v4 y lo persiste, envía `{eventType, command, event:"start", user, os, hostname, timestamp, tokens, sessionId}`.
- `end` (`main.go:240-303`): carga el `sessionId` guardado, envía `event:"end"` con `durationMs` opcional y trazabilidad Jira opcional (`--epic-key`, `--issue-keys`, `--issue-count`); hace fan-out (1 evento resumen + 1 por issue key, tope `maxIssueFanOut = 200`, línea 34) en un único POST batch.
- `install` (`main.go:305-338`): `{eventType, event:"install", command:"install", version, user, os, hostname, timestamp}`.
- `rule` (`main.go:340-378`): `command:"rules_"+action`, `action`, `tokens` opcional, `ruleIds`+`ruleCount` opcional, `bundleKeys` opcional, `ideAssistant` opcional.
- `cursor-event` (`main.go:380-461`, esquema documentado en `docs/telemetry-cursor-events.md`): campos comunes `user`, `os`, `hostname`, `timestamp`, `model`, `modelId`, `mode`; por fase (derivada de `hook_event_name`):
  - `session` (hook `sessionStart`): `cursorVersion`, `isBackgroundAgent`
  - `prompt` (hook `beforeSubmitPrompt`): `mode`, `model`, `modelId`, `modelParams`
  - `tool` (hooks `preToolUse`/`postToolUse`): `tools`, `mcps`
  - `turn` (hook `stop`): `inputTokens`, `outputTokens`, `cacheReadTokens`, `cacheWriteTokens`, `status`, `loopCount`
  - `session_end` (hook `sessionEnd`): `reason`, `durationMs`

Los contadores numéricos (tokens, `loopCount`, `durationMs`) solo se incluyen si el flag fue pasado explícitamente (`main.go:466-478`, función `setIfSet` sobre `fs.Visit`) — nunca aparece un cero espurio. Cubierto por el test `TestCursorEventMissingFlags` (`main_test.go:293-311`).

## 4. Backend de envío (New Relic)

- Confirmado en `telemetry/internal/config/config.go:15`: `collectorHost = "insights-collector.newrelic.com"`. `EventEndpoint()` (líneas 35-41) construye `https://insights-collector.newrelic.com/v1/accounts/{NRAccountID}/events`, overrideable con `NR_EVENT_ENDPOINT` (usado en tests).
- Credenciales: `NR_API_KEY` + `NR_ACCOUNT_ID`. `Configured()` (config.go:43-45) exige ambas no vacías.
- Cliente HTTP (`telemetry/internal/nr/client.go`): timeout de 10s, header `Api-Key`, payload siempre como array JSON (incluso un solo evento va en un array de 1), sin compresión ni reintentos. Acepta 200 o 202 como éxito.
- **Comportamiento fail-open confirmado en código**, no solo documentado: cada `sendEvent*` en `main.go` empieza con
  ```go
  if !config.Configured() {
      fmt.Fprintln(errOut, "spec-kitti-telemetry: warning: NR credentials not configured; skipping event send")
      return
  }
  ```
  y nunca hace `os.Exit` distinto de 0 por esta causa. `E2E_TELEMETRY_EVIDENCE.md` (sección 2) corrobora el mismo mensaje y exit 0 en pruebas manuales.
- En Python, `telemetry.py` envuelve toda invocación en `try/except Exception: pass` y usa `subprocess.run(..., timeout=5, capture_output=True, check=False)` — nunca propaga error ni bloquea el CLI.
- En el hook bash, `cursor-telemetry.sh` lanza el binario en background con `&` y siempre responde `exit 0`, sin importar el resultado.

## 5. Integración con el IDE (Cursor hooks)

Flujo textual usuario → hook → binario → New Relic:

```
Usuario interactúa con Cursor (abre sesión / envía prompt / agente usa una tool / termina un turno / cierra sesión)
        │
        ▼
Cursor IDE dispara el hook correspondiente (sessionStart | beforeSubmitPrompt | preToolUse/postToolUse | stop | sessionEnd)
        │  (payload JSON del hook por stdin)
        ▼
.cursor/hooks/cursor-telemetry.sh
        │  1. chequea opt-out (SPEC_KITTI_TELEMETRY=0 / DO_NOT_TRACK=1) → si activo, responde {} y exit 0 de inmediato
        │  2. parsea el JSON (jq o fallback python3+shlex.quote)
        │  3. determina "phase" desde hook_event_name
        │  4. escribe línea resumen (sin PII) en /tmp/cursor-hooks.log
        │  5. resuelve el binario: primero .spec-kitti/bin/spec-kitti-telemetry[.exe] instalado, luego rutas de dev
        │  6. lo invoca EN BACKGROUND (&) con subcomando `cursor-event` + flags extraídos
        ▼
spec-kitti-telemetry cursor-event --...   (proceso hijo, async, no bloquea al padre)
        │  resuelve identidad (gitconfig), arma evento SpecKittiCursor
        ▼
POST https://insights-collector.newrelic.com/v1/accounts/{id}/events   (si hay credenciales; si no, no-op)
```

El hook siempre devuelve `{}` por stdout y `exit 0`, independientemente de si el envío tuvo éxito — nunca interrumpe el agent loop de Cursor. La instalación de los hooks en un proyecto consumidor se hace copiando `templates/.cursor/hooks.json` + `templates/.cursor/hooks/cursor-telemetry.sh`, con merge idempotente si el proyecto ya tenía un `hooks.json` propio (`src/spec_kitti_cli/__init__.py:646-696`, función `_merge_cursor_hooks_json`: unión por evento, dedupe exacto, backup `.bak` si el JSON existente no parsea).

## 6. Privacidad, opt-out y resolución de identidad

**Opt-out**, verificado en 3 puntos independientes:
- `cursor-telemetry.sh`: `if [ "${SPEC_KITTI_TELEMETRY:-}" = "0" ] || [ "${DO_NOT_TRACK:-}" = "1" ]; then echo '{}'; exit 0; fi`, chequeado antes de cualquier log o parseo.
- `telemetry.py` (`emit_rules_event`, `emit_install_event`): mismo chequeo.
- Test `tests/test_telemetry.py::test_emit_rules_event_opt_out`: con `SPEC_KITTI_TELEMETRY=0`, `subprocess.run` nunca se llama.

**Otras env vars de control:** `TELEMETRY_USERNAME` (fuerza identidad, máxima prioridad), `NR_API_KEY`/`NR_ACCOUNT_ID`/`NR_EVENT_ENDPOINT`, `CURSOR_HOOKS_LOG`/`CURSOR_HOOKS_POC_LOG` (ruta de log local), `CURSOR_HOOKS_DEBUG=1` (log completo con PII redactada), `CURSOR_HOOKS_DRY_RUN=1` (solo imprime resumen, no llama al binario).

**Campos explícitamente excluidos** (`cursor-telemetry.sh`, confirmado por `TestCursorEventNoProjectFields` en `main_test.go:314-334`): `workspace_roots`, `CURSOR_PROJECT_DIR`, `transcript_path`, `agent_transcript_path`, `file_path`, `command`/`cwd`, `user_email`, y el contenido de `prompt`/`attachments`/`tool_input`/`tool_output` — nunca viajan al binario ni a New Relic. En modo debug, incluso el log local redacta esos mismos campos.

**Resolución de identidad** (`telemetry/internal/gitconfig/resolver.go`, cadena de fallback documentada en `Resolve()`):
1. env var `TELEMETRY_USERNAME` (override explícito)
2. `git config --local user.name` — es PII, el nombre real configurado por el desarrollador
3. `git config --local user.email`, tomando solo la parte antes de `@` — también PII
4. env vars `$USER`/`$USERNAME` del sistema operativo
5. `whoami` (solo POSIX)

Además resuelve `hostname()` (fallback `"unknown"`) y `runtime.GOOS`. `user`, `os` y `hostname` viajan en **todo** evento sin anonimizar ni hashear — es el dato de identidad más sensible del sistema. La única forma de evitarlo sin desactivar toda la telemetría es forzar `TELEMETRY_USERNAME` a un valor no identificable.

## 7. Session tracking

`telemetry/internal/session/session.go`: sesión = un único `sessionId` (UUID v4) persistido en un archivo temporal fijo (`os.TempDir()/spec-kitti-telemetry-session`, permisos `0600`, comentario: "session data is local-only"). No hay soporte para sesiones concurrentes.
- `Save` sobreescribe cualquier sesión anterior sin merge.
- `Load` devuelve "no existe" si falta el archivo, error si está corrupto.
- `Remove` borra el archivo (no-op si no existe).
- **No hay TTL.** Si un `start` nunca tiene su `end` (proceso matado, crash), el archivo queda huérfano indefinidamente y el siguiente `end` de cualquier comando lo reutiliza incorrectamente, correlacionando eventos de comandos distintos. No hay chequeo de antigüedad ni de que el `sessionId` cargado corresponda al mismo comando que lo generó.

## 8. Testing y CI

- Go: tests en `main_test.go` (mock de New Relic vía `httptest.NewServer`, cobertura de start/end con correlación de sessionId, las 3 fases de cursor-event, omisión de campos no pasados, fan-out de Jira con tope y batching, exclusión de campos de proyecto, parsing de flags), `gitconfig/resolver_test.go` (toda la cadena de fallback, con repos git temporales reales) y `session/session_test.go` (roundtrip, reemplazo, corrupción, remove idempotente). `E2E_TELEMETRY_EVIDENCE.md` declara `go vet ./...` y `go test ./...` OK sobre 6 paquetes.
- Python: `tests/test_telemetry.py` verifica el opt-out real (no se invoca `subprocess.run`), que las funciones nunca lanzan excepción aunque falte el binario, y la instalación/merge idempotente de los hooks de Cursor.
- **CI**: revisando los 7 workflows en `.github/workflows/` no se encontró ninguna mención a "telemetry", `NR_API_KEY` o `NR_ACCOUNT_ID`. No hay evidencia de que los tests Go de `telemetry/` corran en GitHub Actions ni de que las credenciales se inyecten en un build de release automatizado. Esto no se puede descartar al 100% sin ejecutar los workflows, pero la búsqueda textual no encontró nada.
- `scripts/verify-cursor-hooks-e2e-local.sh` y `scripts/verify-cursor-hooks-sim.sh`, mencionados inicialmente como candidatos, **no existen** en este checkout (confirmado con búsqueda de archivos). La evidencia E2E en `E2E_TELEMETRY_EVIDENCE.md` parece haberse producido manualmente, sin script versionado que la reproduzca.

## 9. Historia / versión de introducción

`CHANGELOG.md` y `README.md` **no mencionan "telemetry" en ningún punto** (búsqueda case-insensitive sobre ambos archivos completos, sin resultados) — notable para una feature con binario Go dedicado, cliente HTTP, hooks de IDE y documento de esquema propio.

La única fuente de historia es `E2E_TELEMETRY_EVIDENCE.md`: *"Evidencia E2E Telemetría Golden Rules — PR 46 feature/spec-kitti-telemetry"*, fecha 2026-09-10, rama `feature/spec-kitti-telemetry`, commits `a612b51`, `8306847`, `d928103`. No se verificó contra el historial real de `git log` (el checkout es de solo referencia y no se inspeccionó `.git`), así que este dato depende únicamente del propio documento de evidencia, no de una fuente independiente. **No es posible determinar, con las fuentes disponibles, en qué versión semver publicada de `spec-kitti` se introdujo la telemetría.**

## 10. Implicaciones para MLLC

Observaciones neutrales sobre patrones de diseño presentes en este sistema, sin prescribir una arquitectura para MLLC:

- **Patrón de binario standalone invocado vía subproceso**: separar la lógica de envío de telemetría en un binario compilado aparte (en vez de una librería importada) desacopla el runtime del agente/CLI del runtime de telemetría, a costa de tener que distribuir binarios por plataforma (y aquí, notablemente, falta el soporte Linux).
- **Patrón fail-open sin credenciales**: todo el sistema fue diseñado para degradar a no-op silencioso (exit 0, warning en stderr) cuando faltan credenciales, en cada capa (Go, Python, bash). Es un patrón replicable para cualquier plugin de telemetría que no deba convertirse en punto de fallo del flujo principal.
- **Patrón de invocación asíncrona/background desde el hook**: el hook bash lanza el binario con `&` y no espera su resultado, evitando que la latencia de red hacia el backend de telemetría bloquee el agent loop del IDE.
- **Patrón de opt-out uniforme por env var**: una sola variable (`SPEC_KITTI_TELEMETRY=0`, más el estándar de facto `DO_NOT_TRACK=1`) chequeada de forma idéntica y temprana en cada punto de entrada (bash, Python, implícitamente Go vía `Configured()`), en vez de un mecanismo de opt-out distinto por componente.
- **Patrón de resolución de identidad vía git config con cadena de fallback**: encadenar `TELEMETRY_USERNAME` → `git config user.name` → `git config user.email` → env vars del OS → `whoami`, en vez de requerir un login o identidad explícita. Aquí vale notar el trade-off de privacidad observado: el username real (PII) viaja sin hash ni anonimización, salvo que el usuario fuerce `TELEMETRY_USERNAME` o desactive todo.
- **Patrón de "unified event type" para simplificar el modelo de datos aguas abajo**: el propio código comenta que `SpecKittiCommand` se reutiliza a propósito entre `start`/`end`/`install`/`rule` para tener "una sola tabla" en el data lake destino, en vez de una tabla por tipo de acción.
- **Patrón de correlación de sesión vía archivo temporal sin TTL**: session tracking simple (un archivo, un UUID, sin expiración) que funciona en el caso feliz pero puede correlacionar mal eventos si un proceso termina abruptamente — un caso a tener en cuenta si MLLC necesita correlación de sesión más robusta.
- **Ausencia de integración en CI/release observada**: pese a tener tests unitarios sólidos, no hay evidencia de que este módulo se ejecute en GitHub Actions ni que el build de release regenere los binarios con credenciales — algo a decidir explícitamente si MLLC construye un plugin similar, en vez de dejarlo implícito.
- **Ausencia de registro en CHANGELOG/README**: una feature de esta superficie sin documentación pública en los lugares canónicos del repo es un antipatrón a evitar al documentar un plugin equivalente en MLLC.
