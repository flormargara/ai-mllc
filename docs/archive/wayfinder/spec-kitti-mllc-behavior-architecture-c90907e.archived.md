# Arquitectura de comportamiento MLLC sobre Spec-Kitti (supersedida)

> **Estado: antecedente supersedido por [ADR-0002](../adr/0002-mllc-producto-autonomo.md) y [issue #18](https://github.com/itti-data/pr-ai-mllc/issues/18).** Este documento conserva la arquitectura explorada cuando MLLC se concebía como un modo de Spec-Kitti. El kernel compartido, la extracción obligatoria, la convivencia, la migración compatible y el packaging coordinado ya no son requisitos. El modelo canónico y los invariantes puramente MLLC pueden reutilizarse como insumos de diseño, no como decisiones vigentes. La fuente normativa actual es ADR-0002.

## Alcance y decisión original

Este documento resuelve [¿Cómo materializa Spec-Kitti el comportamiento MLLC acordado?](https://github.com/itti-data/pr-ai-mllc/issues/14). Parte del inventario de Spec-Kitti en el commit [`c90907e33db7019ea3f1a5786bdeaf8d2b976bca`](https://github.com/itti-data/pr-coe-genai-spec-kitti/tree/c90907e33db7019ea3f1a5786bdeaf8d2b976bca), de los contratos MLLC resueltos en el [mapa](https://github.com/itti-data/pr-ai-mllc/issues/1) y de la garantía de convivencia fijada en [¿Qué convivencia debe garantizar V1?](https://github.com/itti-data/pr-ai-mllc/issues/16).

La recomendación es separar dos capas:

1. Un **kernel neutral** extraído de mecanismos de Spec-Kitti. Registra recursos, materializa archivos con ownership, persiste eventos tipados, resuelve contexto y ejecuta verificadores. No conoce features de software, etapas MLLC ni decisiones de Data Science.
2. Un **runtime MLLC** que posee sus comandos, schemas, contratos, rules, bindings de skills, eventos y proyecciones. Usa el kernel, pero no usa el workflow `specify → plan → tasks → implement` ni sus identidades.

Esta decisión fija límites de comportamiento y contratos lógicos. [¿Cómo se distribuyen juntos pero separados Spec-Kitti software y MLLC?](https://github.com/itti-data/pr-ai-mllc/issues/15) decidirá si las capas viven en uno o varios paquetes y repositorios, cómo se versionan y dónde se instalan físicamente.

## Por qué hace falta una capa neutral

Spec-Kitti ya registra subapps Typer de forma modular, pero el root las importa de manera estática ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L309-L322)). Su catálogo de rules sí tiene ids, versiones, dependencias y un manifest ([catálogo](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/catalog.py#L9-L100), [manifest](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/manifest.py#L16-L84)). El protocolo `Engine` separa detección, configuración y uso de context engines, aunque sus rutas pertenecen a Discovery software ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/context_engine/engines.py#L15-L68)). El ledger implementa append, deduplicación y persistencia determinista, pero exige `feature_id` y eventos de changelog ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/python/changelog_ledger.py#L1-L111)).

Esos mecanismos son aprovechables. Sus schemas y rutas actuales no lo son. `init` copia un kit fijo y reemplaza archivos conocidos sin ownership general ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/__init__.py#L743-L888)). El flujo software deriva identidad y artefactos de una rama `NNN-*` y de `specs/` ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/create-new-feature.sh#L57-L273)), mientras el resolver común fija `spec.md`, `plan.md`, `tasks.md` y otros artefactos de implementación ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/templates/.spec-kitti/scripts/bash/common.sh#L7-L134)). Reutilizar esos contratos trasladaría el dominio software a MLLC.

## Límite entre kernel y modos

El kernel comparte mecanismos, no significado. Cada recurso registrado lleva como mínimo `resource_id`, `mode`, `kind`, `schema_version`, `owner`, destinos permitidos, checksum y dependencias. El materializador rechaza una escritura cuando otro owner controla el destino. Una actualización solo reemplaza recursos del mismo owner y conserva un manifest auditable.

El kernel contiene cinco contratos:

- **Registro de recursos.** Descubre commands, skills, contracts, rule packs, context providers y scripts mediante manifests. El root deja de depender de listas y `case` cerrados.
- **Materialización con ownership.** Instala, actualiza y retira recursos por owner sin tocar archivos ajenos.
- **Journal tipado.** Añade eventos a un stream, valida su schema, evita duplicados y reconstruye proyecciones.
- **Context providers.** Resuelve proveedores por `mode`, scope e iniciativa. No impone qué documentos forman el contexto.
- **Verification runner.** Ejecuta checks deterministas, herramientas externas y attestations. El modo define reglas, fuerza y significado del resultado.

El runtime MLLC posee todo concepto de negocio o proceso: iniciativa, etapa, resultado, revisión, camino vigente, decisión del Data Scientist, rule MLLC, experimento y solución. El modo software conserva feature, user story, branch, task, Work Unit, parity contract y changelog.

## Namespaces y ownership

Los nombres físicos quedan abiertos para packaging, pero la implementación debe preservar estos namespaces lógicos:

| Concern | Owner lógico MLLC | Regla de aislamiento |
| --- | --- | --- |
| Commands | `mllc.command/*` | Ningún command MLLC ocupa un id `spec-kitti.*` ni delega a scripts `specify`, `plan`, `tasks` o `implement`. |
| Estado interno | `mllc.state/<initiative_id>/*` | La iniciativa se resuelve por id propio, nunca por rama Git ni por feature software activa. |
| Artefactos | `mllc.artifact/<initiative_id>/*` | Cada escritura declara schema, revisión y owner MLLC. |
| Constitución | `mllc.constitution/*` | La constitución efectiva MLLC se resuelve separada de la constitución software. |
| Contratos de etapa | `mllc.stage-contract/<stage>/<version>` | Los contratos son recursos versionados del modo, no templates `spec.md` o `plan.md`. |
| Golden rules | `mllc.rule/*` y `mllc.rule-pack/*` | Catálogo, manifest, selección y findings son independientes del catálogo software. |
| Contexto | `mllc.context/<provider>` | Toda consulta incluye modo, iniciativa y scope. Cambiar un provider MLLC no cambia Discovery software. |
| Historia | `mllc.event/<schema_version>` | El stream usa eventos MLLC y no se compila a `CHANGELOG.md`. |
| Skills | `mllc.skill/*` | Los bindings declaran etapa, entradas, outputs y decisiones reservadas. No dependen de Work Units. |

La ruta `.mllc/` sería una materialización posible, no una decisión de este ticket. También podría existir un directorio padre común con subárboles estrictamente owned. Issue 15 elegirá la forma física. La condición ya decidida es que los manifests, schemas y destinos hagan observable la independencia.

## Modelo canónico MLLC

Los objetos siguientes son contratos lógicos. JSON, Markdown legible y assets técnicos pueden coexistir, pero cada revisión debe tener un manifest estructurado como autoridad.

### Iniciativa

`Initiative` tiene un `initiative_id` estable e independiente de Git, una revisión inmutable, procedencia del PRD y un snapshot tipado de hechos, candidatos, desconocidos y contradicciones. Sigue la decisión de [destilar el PRD en una iniciativa evolutiva](https://github.com/itti-data/pr-ai-mllc/issues/3). Una nueva precisión crea otra revisión, no reescribe la procedencia.

### Contrato y resultado de etapa

`StageContract` tiene `contract_id`, `stage`, versión, propósito, prerrequisitos, inputs, sobre de resultado, decisiones materiales, condiciones de cierre y rule packs aplicables. Expresa el metamodelo acordado en [¿Qué contrato común debe cumplir cada etapa MLLC?](https://github.com/itti-data/pr-ai-mllc/issues/6) sin imponer archivos idénticos.

`StageResult` tiene `result_id`, revisión, `contract_ref`, estado, evidencia, interpretación, decisión de cierre, referencias exactas a inputs y artefactos. Cada resultado material es inmutable. Como máximo una revisión queda vigente por etapa. Las disposiciones `aceptado`, `vigente`, `deprecado`, `requiere_revision` y `descartado` viven como eventos posteriores, no como mutaciones silenciosas.

### Journey y dependencias

`Journey` es una proyección reconstruible. Resume iniciativa activa, revisión vigente por etapa, bloqueantes, warnings, próximo punto de decisión y alternativas recuperables. No duplica el detalle de los resultados.

Cada resultado registra `depends_on` con ids, revisiones y fingerprints de sus inputs. Cuando cambia un input vigente, el motor de dependencias emite `review_required` para los resultados downstream alcanzados. No los borra ni los declara inválidos sin evidencia. Esta semántica implementa [el camino acumulativo](https://github.com/itti-data/pr-ai-mllc/issues/4).

### Rules y findings

`RuleDefinition` conserva id, versión, scope, aplicabilidad, fuerza, mecanismo de verificación y evidencia requerida. `RuleFinding` registra rule exacta, target, ejecución, evidencia, resultado y disposición humana cuando corresponde. La fuerza y el checkpoint siguen [la autoridad constitucional MLLC](https://github.com/itti-data/pr-ai-mllc/issues/2) y [la gobernanza de golden rules](https://github.com/itti-data/pr-ai-mllc/issues/7).

El catálogo actual aporta parser, versionado, bundles y dependencias. Debe extraerse su motor y añadir `mode`, scope de etapa, schema de finding y manifest MLLC propio. El materializador actual reemplaza el destino aunque un archivo ajeno ya use el nombre ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/rules/materialize.py#L117-L177)); el kernel debe convertir ese caso en conflicto de ownership.

### Experimentos y solución

`Experiment` identifica una hipótesis pedida por el Data Scientist. `Run` identifica una ejecución reproducible y `Trial` una configuración dentro de una búsqueda. Sus relaciones no se colapsan en tasks. `EvaluatedSolution` referencia el resultado representativo, dataset evaluador, protocolo y métricas. `FinalSelection` registra la decisión del Data Scientist o uno de los cierres sin solución. Estos contratos materializan [el contrato de cierre](https://github.com/itti-data/pr-ai-mllc/issues/12) y [la iteración de Modeling](https://github.com/itti-data/pr-ai-mllc/issues/13).

## Journal y proyecciones

El motor mecánico del ledger actual puede reutilizarse después de separar su schema de changelog. El journal neutral recibe un sobre como este:

```yaml
schema: mllc.event/v1
mode: mllc
initiative_id: <stable-id>
aggregate_type: stage_result
aggregate_id: <stable-id>
event_type: stage_result.accepted
payload_schema: mllc.stage-result-accepted/v1
actor: <human-or-agent>
occurred_at: <timestamp>
idempotency_key: <key>
evidence_refs: []
payload: {}
```

Los payloads permitidos viven en un registro de schemas MLLC. El journal no exige `feature_id`, `command` ni commit. Compiladores deterministas producen `Journey`, índices de resultados, estado de rules y ranking métrico. Las decisiones siguen en eventos explícitos y resultados inmutables. Borrar una proyección y reconstruirla debe producir el mismo contenido.

Los streams software y MLLC pueden compartir la implementación de append y locking. No comparten archivo lógico, schema, vocabulario, políticas de retención ni compilador. El compilador actual a `CHANGELOG.md` queda en el modo software.

## Contexto y recuperación de sesión

El protocolo `Engine` se generaliza a `ContextProvider`. Cada request declara `mode=mllc`, `initiative_id`, etapa, objetivo y presupuesto. Los providers devuelven referencias tipadas, no un volcado del historial. El bundle mínimo contiene:

1. constitución efectiva MLLC;
2. snapshot vigente de la iniciativa;
3. contrato de la etapa objetivo;
4. resultados upstream vigentes y marcas de revisión;
5. decisiones rechazadas relevantes;
6. rule packs aplicables y findings abiertos;
7. punteros a evidencia técnica.

El orden evita que una idea descartada vuelva a aparecer como recomendación. El estado del provider y sus índices pertenecen al namespace MLLC. El config global y los outputs actuales de context engine viven bajo rutas de Discovery software, por lo que no se reutilizan como estado MLLC ([fuente](https://github.com/itti-data/pr-coe-genai-spec-kitti/blob/c90907e33db7019ea3f1a5786bdeaf8d2b976bca/src/spec_kitti_cli/context_engine/cli_commands.py#L477-L1072)).

Al retomar una sesión, el router reconstruye `Journey`, presenta estado, limitaciones y próximo checkpoint, y espera el objetivo inmediato. No vuelve a ejecutar una fase cerrada ni crea un plan global.

## Ejecución de una etapa

El runtime ofrece un router y accesos directos. Ambos llaman al mismo `StageRunner`:

1. Resolver iniciativa, constitución, contrato y revisión vigente.
2. Orientar con `Journey` y acordar el objetivo inmediato.
3. Crear un `ActivityIntent` pequeño y efímero. Solo se persiste si contiene una decisión, dependencia o promesa necesaria para continuidad.
4. Seleccionar el binding de skill por capacidad y contrato, no por nombre de archivo.
5. Ejecutar herramientas y scripts deterministas entre checkpoints.
6. Presentar evidencia, interpretación y limitaciones.
7. Solicitar intervención solo para una decisión material, una rule bloqueante, un cambio importante o el cierre de etapa.
8. Persistir resultado y eventos, reconstruir proyecciones y recomendar el siguiente paso.

Esto aplica la experiencia acordada en [¿Cómo trabaja el Data Scientist una etapa con asistencia del agente?](https://github.com/itti-data/pr-ai-mllc/issues/5). No existe un artefacto `plan.md` obligatorio. La planificación es proporcional y just-in-time.

Los scripts pueden validar schemas, asignar ids, persistir eventos atómicos, calcular fingerprints, comprobar grano, reconstruir proyecciones y ejecutar checks. No eligen población, target, features, métrica, modelo ni disposición. Esas decisiones pertenecen a los contratos MLLC y al Data Scientist.

## Mapeo de contratos a implementación

| Contrato o concern | Reutilizar | Extraer o generalizar | Añadir en MLLC |
| --- | --- | --- | --- |
| Constitución y autoridad | Resolución por capas como concepto | Resolver neutral por mode y scope | Schemas base/local MLLC, enmiendas y excepciones |
| Intake de PRD | Skills autocontenidas | Registro y binding de skills | Parser de iniciativa, entrevista material y revisiones |
| Estado acumulativo | Append, dedupe y compilación determinista del ledger | Journal tipado y motor de dependencias | Eventos MLLC, manifests de resultados y `Journey` |
| Experiencia de sesión | Commands y subapps modulares | Registro de commands y context providers | Router, accesos directos y `StageRunner` |
| Contrato de etapa | Templates versionados como mecanismo | Registro de schemas y recursos | `StageContract` y bindings por capacidad |
| Golden rules | Catálogo, versiones, bundles y verifier | Scope por mode, manifests owned y findings tipados | Catálogo y packs MLLC por etapa |
| Entender datos y problema | Context engines y herramientas externas | Request de contexto por scope | Contrato, skill y resultados de understanding |
| Observación y evaluación | Scripts deterministas | Runner y validación de artifacts | Variante de contrato y artifacts de universo/evaluación |
| Señales y features | Skills y verification runner | Binding de herramientas y artifacts | Backlog, catálogo, manifests y probes de features |
| Dataset | Scripts y verificación | Schemas, fingerprints y lineage | Revisión, receta, materializaciones y gates de integridad |
| Modeling | Ejecución de herramientas | Persistencia de assets y eventos | Experimentos, runs, trials, ranking y cierres |

La tabla no convierte los skills actuales del workspace en dependencias del kernel. Son implementaciones iniciales de bindings MLLC. El contrato permite sustituirlas sin cambiar el core ni reinterpretar resultados previos.

## Invariantes contra fuga del modo software

1. Una iniciativa MLLC nunca deriva su identidad de la rama Git, `SPECIFY_FEATURE` o un directorio `specs/NNN-*`.
2. Ningún comando MLLC invoca `specify`, `plan`, `tasks`, `tasks-shape` o `implement`.
3. `spec.md`, `plan.md`, `tasks.md`, Work Units, user stories y parity contracts no son prerrequisitos ni artifacts canónicos MLLC.
4. La constitución efectiva MLLC se resuelve por mode y proyecto. Una constitución software no entra por fallback.
5. Rules, manifests, findings y políticas MLLC tienen owner y stream propios.
6. Los eventos MLLC no usan `feature_id`, no se sellan contra commits y no alimentan `CHANGELOG.md`.
7. Los context providers siempre reciben `mode` e `initiative_id`; un estado activo global no decide el contexto MLLC.
8. El cierre técnico de un script no acepta una etapa. Solo un evento explícito registra la decisión del Data Scientist.
9. Instalar o actualizar un modo no reemplaza recursos owned por otro modo.
10. Las proyecciones pueden reconstruirse desde eventos y manifests sin consultar estado software.

Estas invariantes son checks de arquitectura para la futura spec. Una implementación que falle cualquiera de ellas no satisface la convivencia de issue 16.

## Alternativas descartadas

### Renombrar el workflow software

Copiar `specify → plan → tasks → implement` y cambiar títulos parece barato, pero mantiene branch, feature spec, plan global, tasks y Work Units como identidades. Se descarta porque contradice la planificación just-in-time y los contratos de etapa.

### Resolver MLLC solo con prompts y skills

Un pack de commands y skills aislado reduce cambios de core, pero deja ownership, schemas, invalidación, continuidad y reconstrucción de estado a convenciones textuales. Se descarta porque dos ejecuciones podrían interpretar de forma distinta qué revisión está vigente.

### Compartir schemas y estado con el modo software

Añadir eventos MLLC al changelog, rules al manifest global o outputs al context engine de Discovery ahorra archivos. También mezcla vocabularios, ciclo de vida y políticas. Se descarta. Compartir una implementación interna no autoriza compartir su instancia lógica.

### Hacer genérico todo Spec-Kitti antes de empezar

Extraer cada helper, template y comando retrasaría el modo MLLC y arrastraría componentes como Sonar, Jira y Work Units que no necesita. Se descarta. El kernel empieza con los cinco contratos requeridos y crece solo cuando dos modos comparten una necesidad comprobada.

### Construir un stack MLLC sin reutilización

Evita acoplamiento inicial, pero duplica registro, materialización, verificación, context providers y persistencia append-only. Se descarta mientras las extracciones mantengan intacto el comportamiento software. Si una extracción exige cambiar semántica legacy, MLLC implementa temporalmente su adaptador y deja la unificación para otra decisión.

## Consecuencias y prerrequisitos

La arquitectura añade trabajo previo: definir manifests owned, registrar schemas, extraer el journal mecánico, hacer explícito `mode` en contexto y rules, y reemplazar registros estáticos por providers. Ese costo compra una frontera comprobable. También permite probar el runtime MLLC sin ejecutar el workflow software.

La migración debe ser compatible con instalaciones existentes. Los recursos software actuales se importan a un manifest con owner software sin renombrarlos ni reinterpretar su historial. Hasta que un mecanismo tenga contrato neutral y pruebas de compatibilidad, el runtime MLLC usa un adaptador propio. Las divergencias entre source, wheel y assets detectadas en el [inventario](spec-kitti-extension-surfaces-c90907e.md#diferencias-entre-documentación-código-y-distribución) deben corregirse o quedar cubiertas por pruebas antes de depender de ese mecanismo.

La futura spec debe incluir pruebas de contrato para ownership, reconstrucción determinista, resolución de contexto por mode, invalidación downstream y ausencia de dependencias sobre ramas o artifacts software.

## Handoff a packaging

Este ticket decide que existe un kernel neutral con contratos estrechos y un runtime MLLC dueño de su semántica. No decide:

- si kernel, software y MLLC son paquetes separados o extras de una distribución;
- en qué repositorios viven ni quién publica cada uno;
- compatibilidad de versiones y cadencia de releases;
- nombres públicos definitivos del CLI y los slash commands;
- rutas físicas de estado y artifacts;
- instalación, selección, update, migración y uninstall;
- estrategia de transición para assets ya instalados.

Esas preguntas pasan a [¿Cómo se distribuyen juntos pero separados Spec-Kitti software y MLLC?](https://github.com/itti-data/pr-ai-mllc/issues/15). Cualquier opción de packaging es válida solo si conserva los namespaces, owners, schemas e invariantes definidos aquí.