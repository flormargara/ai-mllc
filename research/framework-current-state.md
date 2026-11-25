# Estado actual del framework Spec-Kitti

## Actualización de referencia

Este corte describe `HEAD c90907e`, después del pull `fcd5faf..c90907e`. El
rango modifica 353 archivos, con 29.715 inserciones y 26.214 eliminaciones. El
cambio incorpora subsistemas completos de changelog, contexto, gates, Sonar,
documentación viva y sincronización de estado. Por esa magnitud, este documento
reconstruye el sistema completo y no registra una lista cronológica de cambios.

## Alcance, método y taxonomía

La fuente de verdad es el repositorio en `c90907e`: código Python, scripts,
plantillas empaquetadas, prompts, skills, rules, workflows y pruebas. No se
usaron fuentes externas. Las afirmaciones se clasifican así:

- **Código determinista**: Python, Bash, PowerShell o CI ejecutan y comprueban la
  operación sin delegar su significado a un modelo.
- **Protocolo de agente**: un command, rule o skill ordena al agente leer,
  decidir y escribir. El contrato existe, pero un programa no garantiza toda la
  conducta.
- **Solo documentado**: una guía anuncia una capacidad sin implementación ni
  protocolo instalable coherente.
- **Residual**: un consumidor o texto activo conserva un contrato antiguo cuya
  implementación física ya no está en el árbol canónico.

La CLI publicada es `spec-kitti`, aunque el objeto Typer se llama `itti`. El
paquete requiere Python 3.11 o superior y expone `spec_kitti_cli:main`
([`pyproject.toml`](../../pyproject.toml)).

## 1. Resumen de la arquitectura

Spec-Kitti no tiene un motor central ni una máquina de estados única. Coordina
CLI, scripts, agentes y servicios mediante archivos Markdown, JSON, YAML y TOML.
Los subsistemas deterministas crecieron, pero los pasos semánticos de specify,
plan, tasks, docs, Swagger e implementación siguen dependiendo del agente.

```mermaid
graph TB
  user[Desarrollador o CI] --> cli[CLI Typer]
  user --> ide[Commands del IDE]
  cli --> py[Subsistemas Python]
  cli --> scripts[Scripts instalados]
  ide --> scripts
  ide --> skills[Skills y rules]
  scripts --> fs[Artefactos locales]
  py --> fs
  skills --> fs
  catalog[Catálogo schema 2] --> rules[Rules verify]
  rules --> reports[Gate reports]
  sonar[Servidor Sonar] --> sonarCli[Sonar CLI]
  sonarCli --> fs
  jira[Jira y Confluence] --> pull[Sync pull read-only]
  pull --> fs
  fs --> push[Sync-status explícito]
  push --> jira
  figma[Figma MCP] --> ui[Implementación UI]
  ds[gv-ds-core-web MCP] --> ui
  context[Context engines] --> skills
```

| Capa | Clasificación | Responsabilidad real |
| --- | --- | --- |
| Empaquetado | Código determinista | Construye wheel y releases; incluye catálogo y templates |
| CLI | Código determinista | Inicializa proyectos, despacha workflows y registra `rules`, `context-engine`, `changelog` y `sonar` |
| Commands | Protocolo de agente | Define entrevistas, decisiones, escrituras y handoffs semánticos |
| Scripts | Código determinista | Resuelve raíces, crea esqueletos, indexa, sincroniza y persiste reportes |
| Skills y rules | Protocolo de agente | Ejecuta discovery semántico, docs, sync, Sonar preventivo y loop Executor-Reviewer |
| Estado | Mixto | Git, checkboxes, ledger, manifests y JSON parciales |
| Integraciones | Mixto | Sonar y Atlassian tienen clientes deterministas; Figma y DS entran por MCP y protocolo |

La fuente física única de instalación es
[`src/spec_kitti_cli/templates/`](../../src/spec_kitti_cli/templates/). La copia
local falla si ese árbol no existe. Ya no hay fallback al antiguo `templates/`
de la raíz
([`copy_local_template`](../../src/spec_kitti_cli/__init__.py#L741-L869)).
Las rutas `.spec-kitti/...` que aparecen más abajo son destinos de runtime
materializados desde esa fuente.

## 2. Instalación y superficies ejecutables

### 2.1 Materialización

`spec-kitti init` valida el destino, copia `.spec-kitti`, commands y extras de
Cursor o Copilot, prepara Git y rules, y añade automatización de changelog. Los
archivos para Cursor salen de `.cursor/`; los de Copilot salen de `.github/`.
Las referencias cruzadas de commands se adaptan al árbol del asistente.

El init añade dos piezas sin reemplazar configuración ajena:

1. El workflow `.github/workflows/changelog-gate.yml`, salvo
   `--no-changelog-gate`, únicamente si no existe.
2. Shims `pre-commit` y `post-commit` en `.git/hooks`, salvo que el proyecto use
   `core.hooksPath` o ya tenga hooks no gestionados por Spec-Kitti.

El mismo patrón aditivo provisiona el gate de golden rules. La garantía de merge
reside en CI; los hooks locales son conveniencia best-effort
([`src/spec_kitti_cli/__init__.py`](../../src/spec_kitti_cli/__init__.py#L449-L550)).

### 2.2 Dos superficies

- Los slash commands combinan scripts y protocolo de agente. Son la superficie
  funcional completa.
- Los subcomandos Typer ejecutan código y terminan. `specify` y `plan` preparan
  artefactos; `tasks`, `implement`, `clarify`, `amend`, `refactor`,
  `constitution` y `swagger` ejecutan principalmente precondiciones. No hacen el
  trabajo semántico por sí solos.

Discovery y sync resuelven en runtime si el proyecto usa
`.cursor/skills` o `.github/skills`. El antiguo sesgo que forzaba Cursor quedó
resuelto. La selección de script también cae al `.sh` cuando el `.ps1`
declarado no existe, aunque esto no equivale a paridad PowerShell completa
([`src/spec_kitti_cli/__init__.py`](../../src/spec_kitti_cli/__init__.py#L1579-L1793)).

## 3. Changelog como ledger, hooks y gate de CI

El estado canónico del changelog es
`.spec-kitti/history/changelog.jsonl`, un ledger append-only. Cada línea es un
evento con timestamp, tipo, feature, command y `source`; puede incluir actor,
resumen, change type, tareas, archivos, trazas, versión de constitución y
reporte. Un evento de flujo nace sin `commit`, es decir, pendiente de sellado
([`changelog_ledger.py`](../../scripts/python/changelog_ledger.py#L40-L103)).

```mermaid
stateDiagram-v2
  [*] --> PENDING: append o persist-report
  PENDING --> SEALED: hook post-commit añade hash
  SEALED --> COMPILED: compile genera CHANGELOG.md
  COMPILED --> RELEASED: release agrega evento de versión
  PENDING --> RECONCILED: audit o reconcile detecta commits sin evento
  RECONCILED --> COMPILED
```

Los comandos deterministas son `changelog compile`, `show`, `release` y
`audit`. El helper también implementa `append`, `persist-report`, `seal` y
`reconcile`. Los workflows de specify, implementation, refactor, sync,
discovery, amend, constitution y docs registran eventos o reportes de forma
best-effort. Un fallo del ledger no debe romper el flujo funcional.

El `pre-commit` recompila `CHANGELOG.md` y nunca bloquea. El `post-commit` sella
los eventos pendientes y reconcilia commits sin evento. Esto deja de forma
intencional el sellado para el commit siguiente. CI recompila desde el ledger y
falla si `git diff --exit-code CHANGELOG.md` detecta deriva
([`changelog-gate.yml`](../../src/spec_kitti_cli/templates/.spec-kitti/workflows/changelog-gate.yml)).

Invariantes:

- El ledger es la fuente; `CHANGELOG.md` es una vista compilada.
- Los hooks no reemplazan hooks ajenos ni hacen cumplir el gate.
- El gate tolera que aún no exista ledger, pero no tolera un changelog stale.
- Los reportes persistidos quedan bajo
  `.spec-kitti/history/reports/<feature>/<kind>-<date>.md`.

## 4. Context engine y discovery

### 4.1 Motores disponibles

`context-engine` registra exactamente tres engines con una interfaz común
([`engines.py`](../../src/spec_kitti_cli/context_engine/engines.py)).

| Engine | Ejecución | Artefacto y consulta | MCP |
| --- | --- | --- | --- |
| `builtin` | Default zero-dependency; regex e indexador propio | `.spec-kitti/discovery/raw_index.json` y `graph.json` | No |
| `graphify` | `uvx --from graphifyy==0.9.30 graphify` | `.spec-kitti/discovery/graphify/graphify-out/graph.json`; consultas CLI | No |
| `codebase-memory` | Binario `codebase-memory-mcp` | Store en `.spec-kitti/discovery/codebase-memory/` por default; consultas on-demand | Sí |

`codebase-memory --global-store` opta por el cache compartido. Graphify está
pinneado y no usa un binario `graphify` arbitrario del PATH. Activar un engine
limpia entradas MCP anteriores o legacy, crea su output, escribe
`.spec-kitti/context-engine.json`, fusiona MCP si aplica e indexa salvo
`--no-index`.

Los comandos son `enable`, `status`, `disable`, `verify` y `recommend`.
`disable` revierte a builtin y puede limpiar MCPs huérfanos aun si la config está
corrupta. `verify` comprueba imports, registry, config, merge MCP, condicionales
de prompts y disponibilidad. `recommend` usa cantidad de archivos, tamaño del
índice y densidad cuando existen.

Hay dos familias de estado, no un booleano único:

| Dominio | Estados | Significado |
| --- | --- | --- |
| Herramienta | `ok`, `broken`, `missing` | Ejecuta, existe pero no funciona, o no está |
| Índice del proyecto | `ok`, `empty`, `missing`, `unknown` | Utilizable, vacío, ausente o ilegible/no clasificable |

Config ausente significa builtin. Config corrupta emite warning y usa builtin.
Un grafo builtin con nodos y cero aristas queda `ok`, pero muestra que no tiene
relaciones
([`cli_commands.py`](../../src/spec_kitti_cli/context_engine/cli_commands.py#L356-L472)).

### 4.2 Discovery corregido

El orquestador busca hacia arriba el directorio dueño de `.spec-kitti/`, luego
prueba la raíz Git y solo al final usa un fallback de layout. Escribe en
`<project>/.spec-kitti/discovery/`; el defecto que escribía dentro del árbol de
skills ya no existe
([`spec-kitti-discovery-orchestrator.sh`](../../scripts/bash/spec-kitti-discovery-orchestrator.sh#L1-L60)).

```mermaid
flowchart LR
  code[Código] --> index[Indexador builtin]
  index --> raw[raw_index.json]
  raw --> graph[graph builder]
  graph --> graphJson[graph.json]
  raw --> modules[modules.md]
  graphJson --> architecture[architecture.md]
  modules --> architecture
  architecture --> contexts[bounded-contexts.md]
  contexts --> local[local-constitution.md]
  config[context-engine.json] --> semantic[Consultas del agente]
  graphify[Graphify graph] --> semantic
  cbm[Codebase-memory store] --> semantic
  raw --> semantic
```

El indexador extrae árbol, módulos, manifests e imports para Java, Kotlin,
Groovy, Python, JavaScript/TypeScript y Go. El builder resuelve imports relativos
y absolutos internos: módulo de `go.mod`, roots Python incluido `src`, nombres
JVM y aliases de `tsconfig`. Ordena candidatos para mantener determinismo y
avisa si hubo imports pero ninguna arista. Los caps de archivos e imports siguen
existiendo; el orden de recorrido puede sesgar qué imports entran cuando se
alcanza el límite
([`discovery_graph_builder.py`](../../scripts/python/discovery_graph_builder.py#L91-L732)).

El orquestador builtin produce los dos JSON. El skill produce por protocolo
`modules.md`, `architecture.md`, `bounded-contexts.md` y el bootstrap de
`local-constitution.md`. Los engines opcionales no sustituyen silenciosamente
los JSON: cambian la vía de consulta semántica que los prompts eligen según
`context-engine.json`.

No existe en HEAD un pipeline físico de discovery que produzca
`endpoint_mapping_schema.json`. Ese nombre sobrevive únicamente como contrato
residual en consumidores de implementación. No debe describirse como pipeline
presente.

## 5. Golden rules y quality gate schema 2

El catálogo canónico es [`rules-catalog/rules.yaml`](../../rules-catalog/rules.yaml)
y usa schema 2. Cada regla puede declarar un bloque `verification.checks`. El
runner soporta tres tiers
([`verification.py`](../../src/spec_kitti_cli/rules/verification.py)):

1. `tool`: ejecuta un comando nativo y evalúa su exit code.
2. `semgrep`: ejecuta una regla inline con semántica `forbidden` o `required`.
3. `attestation`: consume el JSON del Reviewer.

La attestation no se acepta por confianza. El runner comprueba que cada
`path:line:quote` exista dentro de la raíz y coincida con el archivo. Los checks
que lo exigen requieren además `counterexample_absent=true`.

El contrato global de salida es:

| Exit | Resultado | Estado interno dominante |
| --- | --- | --- |
| `0` | Todos los checks blocking pasan | `pass` o `skip` no bloqueante |
| `1` | Hay una violación | `fail` |
| `2` | No se pudo evaluar con seguridad | `error` |

Para tier `tool`, `expect_exit` significa pass. Cada check puede declarar
`unknown_exits`; esos códigos producen error y exit global 2. Cualquier otro
código inesperado produce fail y exit 1. `unknown_exits` debe ser una lista de
enteros, admite negativos y no puede repetir `expect_exit`. La decisión es por
check; no existe una tabla universal de exits de herramientas.

El scope tecnológico también forma parte del gate. Las reglas agnósticas siempre
aplican. Una regla de stack solo aplica con `--technology/-t` compatible con su
stack o tags. Sin tecnología no se ejecutan gates específicos de otro stack. Si
no hay checks verificables, el comando sale 0 pero informa por separado deuda de
cobertura y reglas excluidas por falta de stack
([`cli_commands.py`](../../src/spec_kitti_cli/rules/cli_commands.py#L860-L969)).

`rules verify` escribe `gate-report.json` y `gate-report.md`. Con `--json`, stdout
contiene únicamente JSON y el resumen humano va a stderr. La CI de golden rules
se provisiona de forma aditiva durante init.

## 6. Sonar

Sonar es un sub-CLI Python determinista con seis comandos. La integración
preventiva dentro de implement sigue siendo best-effort y protocolo de agente.

| Comando | Acción y artefactos | Exits |
| --- | --- | --- |
| `sonar init` | Escribe `.spec-kitti/sonar.toml` y el derivado `sonar.resolved`; gitignorea `.spec-kitti/.env` | `0/1` |
| `sonar status` | Muestra host, org, proyecto, scope, token y drift; prueba conexión | `0` activo, `1` inválido/no alcanzable, `2` off |
| `sonar rules -l` | Cuenta reglas activas del profile para el scope configurado | `0/1/2` |
| `sonar issues` | Descarga issues, revisión de seguridad, métricas y gate a `.spec-kitti/quality/sonar-report.json` schema 1 | `0` escrito, `1` sin datos/error, `2` off |
| `sonar plan` | Lee schema 1, agrupa lotes y escribe `sonar-remediation-plan.md` | `0/1` |
| `sonar gate` | Traduce el quality gate remoto a contrato de merge | `0` pass, `1` block, `2` no evaluable |

`init --sync` regenera solo el derivado y preserva comentarios del TOML. No
requiere que el host esté disponible. `issues` rechaza proyectos inexistentes o
nunca analizados para evitar un falso reporte vacío; escribe con temporal y
rename. El reporte queda gitignoreado salvo `--keep-in-git`.

`plan` no modifica código ni ejecuta handoffs. Aplica la política `[plan]`,
enruta lotes a plan/refactor/tasks y deja los casos de revisión humana sin ruta.
También escribe atómicamente.

`gate` delega el veredicto al servidor y aplica `[gate]`: condiciones requeridas,
estados `block_on` y frescura máxima. Config inválida, Sonar off, API ausente,
payload deformado, status desconocido, cero condiciones cuando se exigen o
análisis stale/futuro producen exit 2. Sus ocho líneas finales caben como
evidencia de un check tier `tool`; el catálogo puede declarar
`unknown_exits: [2]`
([`gate.py`](../../src/spec_kitti_cli/sonar/gate.py),
[`cli_commands.py`](../../src/spec_kitti_cli/sonar/cli_commands.py)).

Antes del loop de una WU, el skill puede escribir
`.spec-kitti/implementation/<WU-ID>-sonar-rules.md`. Si faltan credenciales o
Sonar falla, el loop continúa. Este fetch preventivo no equivale al gate
bloqueante explícito.

## 7. Flujos funcionales

### 7.1 Greenfield e implementación

```mermaid
flowchart LR
  constitution[constitution opcional] --> specify[specify]
  specify --> clarify[clarify]
  clarify --> plan[plan]
  plan --> tasks[tasks]
  tasks --> shape[tasks-shape declarado]
  shape --> implement[implement]
  implement --> reviewer{Reviewer}
  reviewer -->|APPROVED| complete[Checkbox y sync local]
  reviewer -->|NEEDS_REVISION o REJECTED| implement
```

`specify` y `plan` combinan scripts deterministas con escritura por agente.
`clarify`, `tasks`, `amend`, `refactor`, `constitution`, `swagger` e implement
son principalmente protocolos. El skill implement tiene modo WU desde
`.spec-kitti/work-units/<WU-ID>.json` y modo conversacional. Resuelve primero
repositorios y constitución efectiva, aplica gates UI cuando corresponden,
ejecuta Executor y Reviewer hasta cinco veces, y solo `APPROVED` marca completo
([`SKILL.md`](../../src/spec_kitti_cli/templates/.cursor/skills/spec-kitti-implement/SKILL.md)).

Tasks produce `T###` en `specs/<feature>/tasks.md`. Para tareas importadas puede
incluir `jira:`; para UI exige `figma:`. El contrato tasks-shape sigue roto: la
CLI busca `.spec-kitti/scripts/bash/itti-tasks-shape.sh`, pero ese filename no
existe en la fuente canónica. Tampoco existe el antiguo
`spec-kitti-tasks-shape.sh`. El command que describía el shaping fue eliminado
junto con el árbol raíz, por lo que la capacidad queda anunciada por CLI y docs,
no ejecutable en HEAD.

### 7.2 Pull Atlassian y push de estado

`/spec-kitti.sync` importa Jira y Confluence hacia archivos locales. Respecto de
Atlassian es read-only, aunque puede usar HTTP POST para búsquedas. El wrapper
acepta correctamente el modo posicional que envía Typer. El hallazgo anterior de
sync posicional roto ya no aplica.

`/spec-kitti.sync-status` es una capacidad separada y mutante. Nunca se dispara
automáticamente desde implement ni desde el pull.

```mermaid
sequenceDiagram
  participant User
  participant Pull as sync pull
  participant Atl as Jira y Confluence
  participant FS as Artefactos locales
  participant Push as sync-status

  User->>Pull: jira, confluence o both
  Pull->>Atl: lecturas y búsquedas
  Pull->>FS: raw, sync_context, import_report
  User->>Push: feature-dir y flags
  Push->>FS: leer tasks.md y estado previo
  Push->>Atl: obtener transiciones
  alt 100% completo y sin huérfanas
    Push->>Atl: transición y comentario opcional
    Push->>FS: unir key al historial idempotente
  else incompleto, huérfano o ya enviado
    Push-->>User: skip con razón
  end
```

Sync-status agrupa tareas por metadata `jira:`. Solo habilita una story con 100 %
de sus tareas enlazadas en `[x]`. Si una sección de User Story mezcla tareas con
Jira y tareas huérfanas, la bloquea por default. `--allow-orphan-tasks` requiere
un override explícito. Setup, Foundational y Polish sin keys Jira no son riesgo.

El comando busca una transición cuyo destino coincida con
`JIRA_DONE_TRANSITION` o nombres Done-like. `--dry-run` evita toda escritura;
`--no-comment` omite el comentario; `--force` reintenta una story sin borrar el
historial de otras keys. El archivo
`specs/<feature>/.spec-kitti-jira-push-status.json` evita retransiciones y se
actualiza como unión
([`push_status.py`](../../src/spec_kitti_cli/templates/.cursor/skills/spec-kitti-sync/scripts/atlassian_sync/cli/push_status.py#L250-L395)).

La idempotencia es local y no transaccional con Jira. Una transición remota
exitosa seguida de un fallo al guardar estado puede repetirse. El estado se
escribe sin lock ni rename atómico.

### 7.3 Documentación viva y Swagger

`/spec-kitti.docs` mantiene documentación viva multi-repo. El script
`detect-doc-relevant-changes.sh` decide CREATE o UPDATE, usa como baseline el
último commit que tocó docs o `--since`, incorpora working tree y untracked, y
excluye tests. El skill solo puede escribir en el `docs/` del hijo:

- `docs/openapi.yaml`;
- `docs/architecture.md`;
- `docs/data-structures.md`, solo si hay estructuras persistentes que documentar.

UPDATE limita el análisis a `changed_files` y debe dejar intacto un artefacto si
ningún cambio lo afecta. La clasificación del impacto y la redacción son
protocolo de agente. El reporte se persiste en el ledger best-effort
([`spec-kitti-docs/SKILL.md`](../../src/spec_kitti_cli/templates/.cursor/skills/spec-kitti-docs/SKILL.md)).

`/spec-kitti.swagger` coexiste, no se fusiona con docs. Escanea un único repo por
protocolo y solo puede escribir `swagger/openapi.yaml` en OpenAPI 3.0.0. Pide
confirmación para modificar o eliminar endpoints existentes
([`spec-kitti.swagger.md`](../../src/spec_kitti_cli/templates/commands/spec-kitti.swagger.md)).
No hay sincronizador entre `docs/openapi.yaml` y `swagger/openapi.yaml`, por lo
que pueden divergir.

## 8. Constitución compuesta

El modelo actual separa dos autoridades:

| Fragmento | Ruta preferida | Contenido |
| --- | --- | --- |
| Global | `.spec-kitti/memory/global-constitution.md` del padre | Reglas humanas y de equipo |
| Local | `<child>/local-constitution.md` | DNA tecnológico del repo hijo |

`memory/constitution.md` está deprecado y conserva compatibilidad. El command
constitution escribe local por default y global con `--global`; prohíbe detalles
de stack en global. Discovery hace bootstrap del fragmento local.

`resolve-constitution-context.sh` infiere el hijo por argumento, path o la
sección `## Repositories` del spec. Busca primero las rutas nuevas y luego
fallbacks legacy, emite warnings por fragmentos ausentes y concatena
`global ∥ local`. Falta de fragmentos no bloquea por sí sola al script, pero el
skill implement exige aceptación explícita cuando no encuentra ninguno
([`resolve-constitution-context.sh`](../../scripts/bash/resolve-constitution-context.sh)).

La regla de precedencia es que local especializa el stack pero no contradice la
gobernanza global. El resultado compuesto entra en plan, implement y review.

## 9. Figma y Design System MCP

Para UI hay dos fuentes complementarias. Figma aporta estructura, intención y
referencia visual. El MCP `gv-ds-core-web` aporta el contrato técnico de
componentes, props, variantes, stories, assets y tokens. Una no sustituye a la
otra
([`design-system-mcp-integration.md`](design-system-mcp-integration.md)).

Las tareas UI deben tener URL o node ID `figma:`. El gate Figma es hard stop
antes de escribir UI. El preflight DS se activa únicamente si la WU es UI, el
proyecto declara `@ittidigital/gv-ds-core-web` y la golden rule MCP/DS está
instalada. Spec-Kitti no configura ese MCP ni instala automáticamente las rules
DS. Si el MCP falta, se permite documentación local o versionada; no se puede
inferir una API desde Figma. Un componente, prop, token o asset no documentado se
registra como gap DS/Figma y requiere decisión.

El alcance implementado es DS Web con React. Mobile y Flutter quedan fuera del
contrato actual.

## 10. Estados y artefactos

### 10.1 Estados observables

| Dominio | Estados | Autoridad |
| --- | --- | --- |
| Feature | ausente o directorio `NNN-*` | Rama, `SPECIFY_FEATURE` y filesystem |
| Spec | draft y contenido acumulado | Markdown, sin transición formal |
| Task | `[ ]` o `[x]`; JSON opcional usa otros vocabularios | `tasks.md` y protocolos |
| Review | `APPROVED`, `NEEDS_REVISION`, `REJECTED` | Reviewer |
| Changelog | pending, sealed, compiled, released/reconciled | Ledger y Git |
| Context tool | `ok`, `broken`, `missing` | Probe ejecutable |
| Context index | `ok`, `empty`, `missing`, `unknown` | Artefacto del proyecto |
| Rules check | `pass`, `fail`, `error`, `skip` | Gate runner |
| Sonar | activo, inválido/no alcanzable, off; gate pass/block/unknown | CLI y servidor |
| Jira push | incomplete, orphan, already pushed, no transition, pushed, error | tasks, Jira y estado local |

### 10.2 Matriz de artefactos

| Artefacto | Productor efectivo | Consumidor | Estado |
| --- | --- | --- | --- |
| `specs/<feature>/spec.md` | Script base más agente | clarify, plan, tasks | Activo |
| `plan.md` y auxiliares | Script base más agente | tasks, implement, amend | Activo |
| `specs/<feature>/tasks.md` | Agente tasks | implement, amend, sync-status | Activo |
| `task-status.json` | Amend puede crearlo si falta | Amend y docs que lo prometen | Productor inicial ausente |
| `.spec-kitti/work-units.json` | Protocolo tasks-shape eliminado | Docs y command implement | Residual/incoherente |
| `.spec-kitti/work-units/<WU>.json` | Sin productor coherente | Skill implement | Consumidor activo |
| `raw_index.json`, `graph.json` | Discovery builtin | Prompts, recommend | Activo |
| `modules.md`, `architecture.md`, `bounded-contexts.md` | Agente discovery | Implement y humano | Protocolo activo |
| `endpoint_mapping_schema.json` | Sin productor físico en HEAD | Prompt y headless implement | Contrato residual |
| `context-engine.json` | Context-engine CLI | Status y prompts | Activo |
| `changelog.jsonl` | Helpers y hooks | Compile, audit y CI | Activo |
| `gate-report.json`, `gate-report.md` | Rules verify | CI y humano | Activo |
| `sonar.toml`, `sonar.resolved` | Sonar init | Sonar CLI y skill | Activo |
| `sonar-report.json` | Sonar issues | Sonar plan | Activo, schema 1 |
| `sonar-remediation-plan.md` | Sonar plan | Humano y handoff | Activo |
| `*-sonar-rules.md` | Fetch preventivo | Executor y Reviewer | Best-effort |
| `sync_context.md`, `import_report.md`, raw Atlassian | Sync pull | Agente y auditoría | Activo |
| `.spec-kitti-jira-push-status.json` | Sync-status | Idempotencia local | Activo, sin lock |
| `docs/*.md`, `docs/openapi.yaml` | Docs skill | Humanos y otros procesos | Protocolo activo |
| `swagger/openapi.yaml` | Swagger command | Externo al framework | Protocolo paralelo |

## 11. Catálogo de comandos

| Comando | Clasificación | Resultado real |
| --- | --- | --- |
| `init` | Código determinista | Materializa fuente canónica, Git, rules, hooks y CI |
| `changelog` | Código determinista | Compile, show, release y audit del ledger |
| `rules verify` | Código determinista | Gate schema 2, reports y exits 0/1/2 |
| `context-engine` | Código determinista | Enable/status/disable/verify/recommend |
| `sonar` | Código determinista | Init/status/rules/issues/plan/gate |
| `discovery` | Mixto | JSON deterministas más análisis semántico por agente |
| `specify`, `plan` | Mixto | Scripts preparan; agente completa |
| `clarify`, `tasks`, `implement` | Protocolo de agente | Entrevista, tareas y loop de review |
| `tasks-shape` | Solo documentado/residual | Entry point apunta a filename ausente |
| `sync` | Mixto, pull read-only | Importa Jira/Confluence y prepara contexto |
| `sync-status` | Código determinista, push explícito | Transiciona Jira con guards e idempotencia local |
| `docs` | Protocolo más detector determinista | Documentación viva multi-repo |
| `swagger` | Protocolo de agente | `swagger/openapi.yaml` single-repo |
| `constitution`, `amend`, `refactor` | Protocolo de agente | Edita contexto o planificación bajo constraints |

## 12. Puntos de extensión

- **Rules**: nuevos bloques `verification` schema 2, con checks por tier, scope y
  exits explícitos. La materialización sigue protegiendo paths.
- **Context engines**: implementan la interfaz `Engine`, output, instalación,
  guidance y MCP opcional. La config y los prompts deben reconocer el nombre.
- **Discovery**: se amplía mediante extractores y resolvers por lenguaje; los
  scripts raíz y sus copias empaquetadas deben conservar paridad.
- **Sonar**: políticas versionadas en `sonar.toml`, report schema 1 y rutas de
  plan. El servidor conserva la definición del quality gate.
- **Atlassian**: estrategias de lectura, renderizadores y clientes. Las
  operaciones mutantes deben permanecer detrás de sync-status explícito.
- **Skills**: Cursor y Copilot reciben árboles equivalentes. Hay skills de
  discovery, implement, docs, sync, Sonar y SonarQube; ya no son solo dos.
- **Commands y templates**: se editan únicamente bajo
  `src/spec_kitti_cli/templates/`. No existe espejo raíz que corregir después.
- **Constitución**: global añade gobernanza común; local añade restricciones de
  stack sin contradecir global.

## 13. Supuestos e invariantes actuales

1. `.spec-kitti/` identifica la raíz operativa; Git es fallback o fuente de
   identidad, no la única raíz.
2. El filesystem es el bus entre fases. Paths y headings funcionan como schema.
3. La autoridad efectiva es constitución global, constitución local, rules y
   skills aplicables, plan y unidad de trabajo.
4. Solo `APPROVED` completa una unidad. Agotar iteraciones no cambia su estado a
   completo.
5. Changelog, rules y Sonar distinguen violación de imposibilidad de evaluar.
   Un verde no puede fabricarse ante datos ausentes.
6. Sync pull no escribe Atlassian. Sync-status sí puede hacerlo, solo mediante
   invocación explícita y sus guards.
7. Figma define intención visual. El DS define APIs válidas. Ninguna fuente
   autoriza inventar la otra.
8. Los engines opcionales deben tener herramienta e índice utilizables; la
   presencia de config no prueba salud.
9. Los artefactos Sonar `issues` y `plan` usan escritura atómica. Muchos estados
   legacy y sync-status no la usan.
10. Los scripts y prompts pueden degradar best-effort en changelog, constitución
    o Sonar preventivo. Los gates explícitos conservan exits estrictos.
11. Una instalación se materializa desde el paquete. Cualquier referencia a un
    antiguo `templates/` raíz es histórica, no fallback.
12. No hay namespace general de ejecución, locks, claims ni scheduler.

## 14. Deudas vigentes y huecos comprobados

| Prioridad | Hallazgo vigente | Consecuencia |
| --- | --- | --- |
| Alta | `tasks-shape` apunta a `itti-tasks-shape.sh`, filename ausente | El subcomando falla antes de crear WUs |
| Alta | Conviven `T###`, `WU-###`, checkboxes y JSON | No hay identidad ni estado canónico compartido |
| Alta | El agregado `work-units.json` y los JSON individuales tienen productores/consumidores distintos | Implement no recibe de forma garantizada lo que tasks-shape promete |
| Alta | `endpoint_mapping_schema.json` no tiene productor físico | El handoff headless que lo exige es residual y no cierra |
| Alta | No hay scheduler topológico, claim de WU ni locks | `[P]` y `parallel_safe` son metadata, no ejecución concurrente segura |
| Media | Varias capacidades dependen del prompt/skill del IDE | Invocar Typer no reproduce por sí solo el workflow completo |
| Media | `task-status.json` no nace con tasks y sus vocabularios difieren | Amend y tracking no comparten una fuente inicial fiable |
| Media | Sync-status guarda idempotencia local sin transacción ni lock | Puede repetir una transición tras fallo parcial o carrera |
| Media | Docs y Swagger mantienen OpenAPI en rutas distintas | Los contratos pueden divergir sin detección |
| Media | El estado global sigue distribuido entre Git, Markdown, JSON y servicios | No existe una máquina de estados persistente única |
| Baja | Caps del indexador pueden sesgar imports por orden de recorrido | El grafo puede perder cobertura en repos grandes |
| Baja | Variantes PowerShell declaradas no siempre existen | El fallback Bash ayuda, pero no aporta paridad nativa |

Hallazgos retirados porque HEAD los resolvió:

- Discovery ya no calcula un root incorrecto.
- `spec-kitti sync both` ya no rompe por modo posicional.
- Atlassian no es globalmente read-only; sync-status es la excepción mutante
  explícita.
- No existe fallback activo al árbol `templates/` raíz.
- El producto tiene más de dos skills instalables.

## 15. Límites de este estado

Este documento describe contratos observables en `c90907e`. No afirma que una
instrucción de agente sea una garantía programática. Tampoco trata los antiguos
scripts eliminados bajo `templates/` como capacidades presentes. Cuando un
consumidor todavía nombra un artefacto eliminado, se registra como contrato
residual, no como pipeline operativo.

Las principales pruebas de regresión del rango están en `tests/test_changelog_*`,
`tests/test_context_engine.py`, `tests/test_rules_*`, `tests/test_sonar_*`,
`tests/test_sync_status.py`, `tests/test_discovery_project_root.py` y
`tests/test_indexer_baseline.py`. Esas pruebas respaldan los contratos
específicos; no eliminan las deudas de integración entre T, WU y JSON ni la
falta de coordinación concurrente.
