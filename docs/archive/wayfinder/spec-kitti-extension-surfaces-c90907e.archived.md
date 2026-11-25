# Inventario de Spec-Kitti `c90907e` como referencia externa

> **Estado: referencia factual.** [ADR-0002](../adr/0002-mllc-producto-autonomo.md) y [issue #18](https://github.com/itti-data/pr-ai-mllc/issues/18) eliminaron la obligación de extender, extraer o convivir con Spec-Kitti. Este inventario describe el checkout observado y puede orientar una adopción selectiva futura; no es arquitectura vigente ni backlog implícito de MLLC.

## Alcance y versión observada

Este inventario responde a [¿Qué superficies de extensión ofrece hoy Spec-Kitti?](https://github.com/itti-data/pr-ai-mllc/issues/17). Congela hechos del checkout de referencia en el commit [`c90907e33db7019ea3f1a5786bdeaf8d2b976bca`](https://github.com/itti-data/pr-coe-genai-spec-kitti/tree/c90907e33db7019ea3f1a5786bdeaf8d2b976bca), descrito por Git como `v2.15.9-2-gc90907e`. No elige arquitectura ni packaging para MLLC.

Fuentes consultadas, por orden de autoridad:

1. Código y recursos empaquetados bajo `src/spec_kitti_cli/`.
2. Pruebas del checkout.
3. Scripts de construcción de wheel y assets de release.
4. Documentación activa del checkout, usada para detectar diferencias con el comportamiento implementado.

El `pyproject.toml` todavía declara `2.15.0`, por lo que el commit y el tag descriptivo identifican mejor este corte que la versión interna del paquete ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/pyproject.toml#L1-L5)).

## Resultado ejecutivo

Spec-Kitti no tiene hoy un contrato de plugin, profile o resource pack que permita instalar un segundo modo funcional sin tocar el core. Tiene piezas que podrían sostener ese contrato, pero las compone mediante condiciones y rutas fijas.

Las piezas con separación interna más clara son:

- subapps Typer registradas en el CLI;
- catálogo versionado de golden rules con manifest de instalación;
- protocolo y registro de context engines;
- skills autocontenidas con `SKILL.md`, referencias y scripts;
- ledger JSONL y compiladores deterministas;
- scripts de resolución de constitución y repositorios.

La composición actual sigue siendo software-first:

- `init` instala un kit completo, no capacidades seleccionables;
- todos los modos comparten `.spec-kitti/`, `specs/`, nombres `spec-kitti.*`, manifest, hooks y workflows;
- `specify → plan → tasks → tasks.shape → implement` fija ramas, artefactos y gates propios del desarrollo de software;
- el materializador de templates sobrescribe rutas conocidas sin ownership por capacidad;
- el catálogo de rules sí tiene identidad y versión por entrada, pero el resto de los recursos no.

Por eso el inventario distingue entre una primitiva reusable y su ubicación actual. Un mecanismo puede ser genérico aunque hoy escriba dentro de un namespace software.

## Superficie CLI real

El entrypoint público es `spec-kitti = spec_kitti_cli:main` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/pyproject.toml#L18-L20)). El módulo raíz registra cuatro subapps, `rules`, `context-engine`, `changelog` y `sonar` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L309-L322)).

### Comandos de primer nivel

El código del checkout expone estos comandos directos:

`init`, `discover`, `specify`, `plan`, `implement`, `tasks`, `tasks-shape`, `clarify`, `amend`, `refactor`, `constitution`, `swagger`, `sync`, `sync-status`, `check`.

Las funciones están concentradas en `spec_kitti_cli.__init__`; los comandos del workflow empiezan en `discover` y delegan principalmente a scripts materializados en el proyecto ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1539-L1856)).

### Subapps

| Subapp | Comandos registrados | Implementación |
| --- | --- | --- |
| `rules` | `install`, `list`, `add`, `status`, `update`, `verify` | [`rules/cli_commands.py`](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/cli_commands.py) |
| `context-engine` | `enable`, `status`, `disable`, `verify`, `recommend` | [`context_engine/cli_commands.py`](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/context_engine/cli_commands.py#L477-L1072) |
| `changelog` | `compile`, `show`, `release`, `audit` | [`changelog/cli_commands.py`](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/changelog/cli_commands.py#L16-L73) |
| `sonar` | `init`, `status`, `rules`, `issues`, `plan`, `gate` | [`sonar/cli_commands.py`](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/sonar/cli_commands.py#L31-L514) |

Esto da 36 rutas ejecutables si se cuentan los 15 comandos directos y los 21 subcomandos.

### Slash commands empaquetados

El catálogo fuente tiene 16 templates:

`amend`, `changelog`, `clarify`, `constitution`, `discovery`, `docs`, `implement`, `plan`, `refactor`, `sonar`, `specify`, `swagger`, `sync-status`, `sync`, `tasks`, `tasks.shape`.

Todos usan el prefijo de archivo `spec-kitti.*`. `copy_local_template` los instala en `.cursor/commands/` o `.github/prompts/`, y para Copilot cambia la extensión a `.prompt.md` y reescribe referencias de `.cursor/skills/` a `.github/skills/` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L743-L888)).

No hay correspondencia uno a uno entre CLI y slash commands. Por ejemplo, `docs` solo existe como slash command, mientras `context-engine`, `rules` y sus operaciones solo existen como CLI. `sonar` y `changelog` tienen ambas superficies, pero con distinta granularidad.

## Qué materializa `init`

### Camino local o wheel

`init` intenta primero `copy_local_template`. Si esa copia falla, descarga el primer asset de la última release cuyo nombre contiene `spec-kitti-template-<assistant>-<script>` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L624-L741), [fallback](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1250-L1275)).

La copia local instala:

- `.spec-kitti/requirements.txt`;
- 15 scripts bash y 3 scripts Python;
- 5 templates de artefactos;
- 2 workflows fuente;
- los 16 slash commands;
- para Cursor, 3 rules y 6 skills;
- para Copilot, 3 instructions y las mismas 6 skills;
- para Copilot, `.vscode/settings.json`.

Después de copiar, `init` también puede:

- inicializar Git y crear un commit inicial;
- instalar hooks de changelog y workflows bajo `.github/workflows/`;
- materializar golden rules obligatorias y opcionales;
- escribir `.spec-kitti-rules.yaml`;
- crear o migrar archivos específicos del asistente.

El post-init de rules divide destinos por tipo: `*.rules` va a `.spec-kitti/.rules/`; el resto va al directorio de rules o instructions del asistente ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/post_init.py#L13-L45)).

### Asistentes

El runtime acepta solo `cursor-agent` y `copilot` en `AGENT_CONFIG` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L88-L105)). El constructor de assets enumera catorce variantes, entre ellas Claude, Gemini, Codex, Windsurf y Amazon Q ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/.github/workflows/scripts/create-release-packages.sh#L155-L241)). Esas variantes no son seleccionables por el `init` de este commit.

### Semántica de merge

La copia local crea directorios y ejecuta `shutil.copy2` sobre cada archivo conocido. No consulta ownership, checksum ni manifest para commands, skills, rules base, scripts o templates. Un archivo con la misma ruta se reemplaza. El camino de asset remoto también mezcla directorios y reemplaza archivos, salvo `.vscode/settings.json`, que tiene merge dedicado ([fuente local](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L743-L888), [fuente remota](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L890-L1037)).

El catálogo de golden rules es la excepción parcial. Cada rule tiene `id`, versión, categoría, dependencias, origen y nombre materializado; el parser rechaza ids y destinos duplicados dentro del catálogo ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/catalog.py#L9-L100)). El manifest registra catálogo, política de actualización, asistente y reglas instaladas ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/manifest.py#L16-L84)). El materializador todavía reemplaza el destino si un archivo ajeno ya usa ese nombre ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/materialize.py#L117-L177)).

## Acoplamiento del pipeline software

### `specify`

`specify` no es un intake genérico. El prompt:

- deriva un short name;
- consulta branches locales, remotos y `specs/`;
- crea una rama `NNN-short-name`;
- crea `specs/NNN-short-name/spec.md`;
- produce una checklist de requisitos;
- exige user stories, functional requirements, success criteria y repositorios participantes.

El script `create-new-feature.sh` implementa branch y directorio, cambia la rama activa y emite `feature.specified` al ledger ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/create-new-feature.sh#L57-L273)). El template de spec confirma el vocabulario de feature, user stories, requisitos y resultados medibles ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/templates/spec-template.md)).

### `plan`

`plan` consume `spec.md` y la constitución efectiva. Produce `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md` y contexto técnico del agente. El contrato exige lenguaje, dependencias, storage, testing, estructura de source code y un plan jerárquico de Work Units ([prompt](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/commands/spec-kitti.plan.md), [template](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/templates/plan-template.md)).

### `tasks` y `tasks.shape`

`tasks` requiere `spec.md` y `plan.md`; organiza tareas por user story, rutas de código y dependencias. Puede añadir `figma:` y `jira:`. `tasks.shape` cambia de modelo y transforma el plan en Work Units ligadas a archivos, parity anchors, business rules y legacy tests ([tasks](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/commands/spec-kitti.tasks.md), [tasks.shape](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/commands/spec-kitti.tasks.shape.md)).

El resolver común fija las rutas `spec.md`, `plan.md`, `tasks.md`, `research.md`, `data-model.md`, `quickstart.md` y `contracts/` bajo la feature derivada de la rama ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/common.sh#L7-L134)). `check-prerequisites.sh` exige rama de feature y `plan.md`; con flags adicionales exige `tasks.md` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/check-prerequisites.sh#L1-L167)).

### `implement`

El contrato documentado requiere Work Unit, parity contract, plan, constitución efectiva, branch y spec. El skill implementa gates de repositorios y constitución, un loop Executor-Reviewer de hasta cinco iteraciones, gate de golden rules, actualización de `tasks.md` y sincronización de constitución local ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.cursor/skills/spec-kitti-implement/SKILL.md)).

Estos contratos no representan una pipeline neutral. Sus identidades canónicas son feature, user story, task, Work Unit, archivo de código, branch, commit, parity contract y PR.

## Inventario clasificado

`Candidata genérica` significa que el contrato interno ya está separado o es pequeño. No significa que pueda reutilizarse sin cambiar rutas. `Específica software` significa que su interfaz o estado expresa el flujo SDD. `Incierta` significa que el mecanismo y su vocabulario están mezclados y la separación queda para [¿Cómo materializa Spec-Kitti el comportamiento MLLC acordado?](https://github.com/itti-data/pr-ai-mllc/issues/14).

| Primitiva observada | Clasificación | Hecho que sustenta la clasificación | Límite actual |
| --- | --- | --- | --- |
| Typer root y `add_typer` | Candidata genérica | Las subapps se registran como módulos separados. | El root importa cada subapp de forma estática; no hay discovery de plugins. |
| Subapps `rules`, `context-engine`, `changelog`, `sonar` | Candidata genérica | Cada una tiene su propio `Typer` y módulo. | El montaje requiere editar `__init__.py`; nombres y ayuda siguen bajo `spec-kitti`. |
| `AGENT_CONFIG` | Incierta | Centraliza folder, extensión y requisito de CLI. | Solo admite Cursor y Copilot y el copy tiene branches específicos por asistente. |
| Templates de slash command con frontmatter | Candidata genérica | Un mismo body declara scripts sh/ps y el release builder sustituye `{SCRIPT}`, `{ARGS}` y `{AGENT_SCRIPT}`. | Todos viven en un catálogo plano `spec-kitti.*`; no tienen id, versión, owner ni dependencias. |
| Constructor de assets por asistente | Incierta | Genera variantes de formato y ubicación para catorce asistentes. | La lista está en un `case`; no es un provider y no coincide con `AGENT_CONFIG`. |
| Skills `SKILL.md + references + scripts` | Candidata genérica | Cada capacidad se distribuye como directorio autocontenido y Cursor/Copilot llevan árboles equivalentes. | `init` copia un conjunto fijo de seis skills; no existe selección o manifest de skills. |
| Rules o instructions pasivas | Candidata genérica | El mismo concepto se adapta a `.mdc` o `.instructions.md`. | Las tres rules base se copian siempre y usan semántica y rutas de Spec-Kitti software. |
| Catálogo de golden rules | Candidata genérica | Tiene schema, versión de catálogo, ids, versiones por rule, bundles, dependencias y destinos. | Un único manifest y directorio de orquestador cubren todo el proyecto; no hay dimensión `mode`. |
| Verificación Tier 1/2/3 de rules | Candidata genérica | `rules verify` separa checks de tool, semgrep y attestation, con reportes JSON y Markdown. | El scope de stack viene del plan software y los reportes van a `.spec-kitti`. |
| Protocolo `Engine` y registro `ENGINES` | Candidata genérica | `Engine` encapsula detección, config MCP, output, guidance e instalación; un dict registra implementaciones ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/context_engine/engines.py#L15-L68)). | `enable` y los prompts están pensados para Discovery; estado y outputs viven bajo `.spec-kitti/discovery/`. |
| Merge de `mcp.json` | Candidata genérica | Preserva servers y claves ajenas, es idempotente y limpia entradas propias; las pruebas cubren coexistencia ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/tests/test_context_engine.py#L116-L250)). | La implementación escribe `.cursor/mcp.json`; no adapta el destino según `AGENT_CONFIG`. |
| Indexers deterministas de Discovery | Incierta | Separan extracción mecánica de análisis por agente. | Sus outputs y guidance pertenecen a `.spec-kitti/discovery` y al análisis de codebases. |
| Ledger JSONL append-only | Candidata genérica | Append, seal, dedupe, persistencia de reportes y compile son deterministas y stdlib-only; las pruebas fijan atomicidad y preservación ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/python/changelog_ledger.py#L1-L111)). | El schema exige `feature_id` y `command`; el vocabulario enumera eventos software y docs. |
| Compilador a `CHANGELOG.md` | Específica software | Proyecta eventos a Keep a Changelog y commits. | No representa por sí mismo el journey MLLC, revisiones vigentes o decisiones del Data Scientist. |
| Hooks de changelog y CI gate | Específica software | Sellan eventos contra commits y verifican que `CHANGELOG.md` esté compilado. | Hooks y workflows son globales al repo; una segunda capacidad puede disputar los mismos archivos. |
| Resolver global y local de constitución | Incierta | Resuelve contexto por workspace, child repo y archivo sin depender del lenguaje. | Los nombres, fallbacks y sync están ligados a repositorios de software y Work Units. |
| Helpers multi-repo | Específica software | Detectan child Git repos, repos afectados por una spec y targets de docs. | El dominio es repositorios clonados, archivos fuente y constituciones técnicas. |
| `.spec-kitti/` como raíz de estado | Específica software | Agrupa discovery, implementation, history, quality, scripts, templates y rules del flujo actual. | No tiene namespaces internos por modo ni ownership de archivos. |
| `specs/NNN-name` y branch resolver | Específica software | La feature activa se deriva de `SPECIFY_FEATURE` o de la rama Git. | MLLC no puede asumir una rama por iniciativa ni identidad de feature numerada. |
| Templates `spec`, `plan`, `tasks` | Específica software | Sus schemas expresan user stories, implementation plan, source tree y tareas de código. | No son contratos MLLC extensibles; adaptar secciones no elimina sus supuestos. |
| Work Units y task tracker | Específica software | Una WU se asocia a un archivo, subtareas, imports, legacy tests y estado de implementación. | La unidad de trabajo MLLC acordada es una etapa o experimento, no un archivo de código. |
| Loop Executor-Reviewer | Incierta | El patrón de ejecutar, evaluar y corregir puede ser reusable. | La instancia actual genera código, exige parity contract, modifica `tasks.md` y evalúa quality rules de software. |
| Sonar integration | Específica software | Descarga deuda de código, crea planes de remediación y evalúa quality gates. | Es una capacidad del modo software, no infraestructura MLLC común por defecto. |
| Jira/Confluence sync | Incierta | La skill encapsula import, generación y push de estado. | Genera `spec.md`, mapea Jira a user stories/tasks y transiciona historias al completar código. |
| Figma y living docs | Específica software | Sus contratos producen UI y documentación de repositorios hijos. | Operan sobre archivos de producto y no sobre etapas MLLC. |

## Colisiones previsibles al instalar software y MLLC juntos

Esta sección enumera colisiones del mecanismo actual. No prescribe cómo resolverlas.

| Recurso compartido | Comportamiento actual | Colisión si MLLC lo reutiliza sin aislamiento |
| --- | --- | --- |
| Namespace de comandos | Todos los templates usan `spec-kitti.*`; CLI usa un root único. | Un comando con igual nombre se reemplaza o queda semánticamente ambiguo. |
| `.spec-kitti/` | Estado y ejecutables de todas las capacidades viven bajo una raíz fija. | `history`, `discovery`, `implementation`, `quality`, `templates`, `scripts` y configs pueden mezclar dominios. |
| `specs/` y branch activa | La feature actual se resuelve desde `NNN-*`. | Una iniciativa MLLC puede seleccionar o modificar una spec software por accidente. |
| Constitución | Core rule exige global ∥ local antes de tocar código. | Una constitución MLLC con distinta autoridad podría leerse como rule técnica o sobrescribirla. |
| `.spec-kitti-rules.yaml` | Registra un catálogo y un `ide_assistant`. | No distingue rules software de rules MLLC ni permite políticas de actualización separadas. |
| Directorios de rules del IDE | El materializador escribe por `materialize_as`. | Un mismo filename reemplaza contenido preexistente; solo se detectan duplicados dentro de un catálogo. |
| Skills | `init` copia nombres fijos `spec-kitti-*`. | Una segunda distribución puede reemplazar skills compartidas o sus referencias. |
| Changelog ledger | Un archivo `.spec-kitti/history/changelog.jsonl` recibe eventos. | Los eventos MLLC tendrían que adoptar `feature_id` o extender un vocabulario global sin ownership. |
| Git hooks | `init` instala shims `pre-commit` y `post-commit`. | Otro modo puede necesitar hooks distintos o provocar orden y failure semantics no definidos. |
| GitHub workflows | `init` provisiona nombres fijos para changelog y golden rules. | Dos paquetes pueden intentar administrar el mismo workflow. |
| Context engine | Config global `.spec-kitti/context-engine.json`; outputs bajo `discovery/`. | Un engine o índice MLLC puede cambiar el activo para Discovery software o compartir artefactos incompatibles. |
| Template update | La copia local y la extracción remota reemplazan rutas. | Actualizar software podría borrar personalizaciones o recursos MLLC instalados en la misma ruta. |
| `.github/prompts` de Copilot | Commands generados y prompts auxiliares comparten directorio. | Namespaces planos y extensión común aumentan el riesgo de overwrite. |

La garantía fijada en [¿Pueden convivir el flujo software y MLLC en un mismo repositorio?](https://github.com/itti-data/pr-ai-mllc/issues/16) exige comandos, estado, artefactos y semántica independientes. El mecanismo actual no satisface por sí solo esa garantía para un segundo modo.

## Diferencias entre documentación, código y distribución

Estas diferencias afectan cualquier extensión porque hacen inseguro tomar la documentación como único contrato.

1. **`update-commands` está documentado pero no implementado.** La guía de estructura afirma que `spec-kitti update-commands` actualiza commands, skills y rules. No existe función o registro equivalente en el CLI de este commit ([documentación](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/docs/architecture/project-structure.md#L245-L255), [CLI real](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1539-L1856)).
2. **El inventario documental de recursos está incompleto.** La guía enumera dos rules y tres skills, pero el árbol empaquetado tiene tres rules o instructions y seis skills.
3. **El runtime y el release builder soportan conjuntos de asistentes distintos.** `AGENT_CONFIG` admite dos; el builder genera catorce variantes. Los ejemplos del docstring de `init` todavía nombran asistentes no aceptados por el runtime ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1115-L1132)).
4. **El camino local y el asset remoto materializan extras en ubicaciones diferentes.** La copia local activa `.cursor/rules`, `.cursor/skills`, `.github/instructions` y `.github/skills`. El builder copia el árbol no-command dentro de `.spec-kitti/templates/` y solo genera commands en el directorio activo del asistente ([builder](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/.github/workflows/scripts/create-release-packages.sh#L111-L197)).
5. **`tasks.shape` apunta a un script que no está empaquetado.** El prompt declara `.spec-kitti/scripts/bash/itti-tasks-shape.sh` y el CLI apunta al mismo basename, pero el árbol materializado no lo contiene ([prompt](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/commands/spec-kitti.tasks.shape.md#L1-L8), [CLI](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1682-L1691)).
6. **El orchestrator bash de implementación depende de scripts ausentes.** Busca `spec-kitti-executor-agent.sh` y `spec-kitti-code-reviewer-agent.sh` junto a sí mismo, pero ninguno forma parte del árbol empaquetado ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/spec-kitti-implementation-orchestrator.sh#L139-L151)). La skill de implementación describe un loop dirigido por el agente, lo que deja dos mecanismos superpuestos.
7. **El comando CLI `implement` no acepta una Work Unit.** Solo ejecuta `check-prerequisites.sh`, mientras el slash command y la skill presentan `WU-ID` como entrada principal ([CLI](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L1656-L1665), [skill](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.cursor/skills/spec-kitti-implement/SKILL.md#L10-L20)).
8. **La nomenclatura conserva restos de Spec-Kit e Itti-Kit.** Los archivos se llaman `spec-kitti.*`, pero varios prompts instruyen ejecutar `/speckit.*`, `tasks.shape` se declara core de Itti-Kit y los scripts usan `SPECIFY_FEATURE`. Estos aliases no están formalizados como compatibilidad.
9. **El binario disponible en el entorno de esta investigación está detrás del checkout.** Su `--help` no muestra `context-engine`, `changelog`, `sonar` ni `sync-status`. Se usó solo como señal de drift de runtime; el inventario se basa en el commit fijado.
10. **El wheel ha perdido antes el catálogo de rules.** Las pruebas documentan que v2.15.4 y v2.15.5 se publicaron sin el catálogo por interacción entre `.gitignore` y Hatchling; el hook actual fuerza su inclusión ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/tests/test_packaging_rules_catalog.py#L1-L15)). Esto confirma que “está en source” y “llega instalado” son contratos distintos.

## Hechos que quedan para la decisión de comportamiento

[¿Cómo materializa Spec-Kitti el comportamiento MLLC acordado?](https://github.com/itti-data/pr-ai-mllc/issues/14) puede partir de estos hechos y decidir, sin redescubrir el framework:

- qué primitivas candidatas se comparten como infraestructura y cuáles necesitan un wrapper o contrato nuevo;
- cómo se registran commands y subapps sin editar listas y `case` centrales;
- qué namespace separa comandos, estado, artefactos y semántica MLLC;
- si el catálogo y verifier de rules admiten una dimensión de modo o necesitan manifests independientes;
- si el ledger conserva su motor con otro schema de eventos o si su identidad de changelog lo hace software-only;
- si context engines son un servicio común y dónde vive su estado cuando los modos deben ser independientes;
- cómo instalar, actualizar y retirar commands, skills, rules, scripts y templates sin reemplazar archivos de otro owner;
- cuál es el contrato canónico de etapa MLLC y cómo evita heredar branches, `specs/`, user stories, Work Units y archivos de código;
- qué divergencias deben corregirse antes de apoyar MLLC sobre una superficie dada.

## Hechos que quedan para packaging

[¿Cómo se distribuyen juntos pero separados Spec-Kitti software y MLLC?](https://github.com/itti-data/pr-ai-mllc/issues/15) conserva estas preguntas, deliberadamente no resueltas aquí:

- ownership del core y de los recursos MLLC;
- compatibilidad de versiones y releases;
- paquete único, paquetes coordinados o distribución paraguas;
- instalación, selección, actualización, migración y desinstalación;
- ubicación física de recursos sin violar la garantía de convivencia;
- prevención de drift entre source, wheel, assets y templates instalados.

## Cierre factual

El seam más maduro hoy es el catálogo de golden rules porque ya tiene identidad, versión, dependencias, selección, manifest y update. Typer, context engines, skills y ledger tienen límites internos útiles, pero carecen de un contrato común de instalación y ownership. El resto del flujo expresa desarrollo de software de punta a punta.

Esto no decide que MLLC deba reutilizar esas piezas. Solo reduce [¿Cómo materializa Spec-Kitti el comportamiento MLLC acordado?](https://github.com/itti-data/pr-ai-mllc/issues/14) a la pregunta correcta: qué contratos conviene extraer o adaptar, sabiendo exactamente dónde están los acoplamientos y qué colisiona hoy.
