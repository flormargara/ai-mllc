# ADR-0007: Mecanismo de binding de skills — provisión verbatim y adaptación por capa externa

- Estado: aceptada
- Fecha: 2026-09-30
- Decisión de origen: sesión de grill + ADR sobre el mecanismo de binding ([issue #53](https://github.com/itti-data/pr-ai-mllc/issues/53)); repiensa [issue #49](https://github.com/itti-data/pr-ai-mllc/issues/49) / PR #52
- Precisa: [ADR-0004](0004-modelo-de-skills-y-crecimiento-mllc.md) (resuelve su ítem abierto "el formato canónico exacto de una skill" y "la mecánica de provisión por harness")
- Mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)
- Relacionada: [issue #54](https://github.com/itti-data/pr-ai-mllc/issues/54) (follow-up: el adapter inyecta la ubicación de artefactos en el contexto ingenierizado)

## Contexto

ADR-0004 fijó que las skills son las ejecutoras del trabajo de cada etapa y que **el framework las provisiona** en la ubicación nativa del harness, pero dejó explícitamente abierto *el formato canónico de una skill* y *la mecánica de provisión*. PR #52 (issue #49, cerrado) llenó ese hueco con un mecanismo concreto: **"binding by copy" más edición de la copia** — copiar el `SKILL.md` de la fuente del Data Scientist a `adapters/kiro/skills/<name>/` y reshapearlo (plegar el result envelope, terminar en una solicitud tipada, nombrar el rol nuclear/soporte, borrar todo conocimiento de `.mllc/`). Lo documentó en un steering de product surface (`mllc-skill-adaptation.md`) con cuatro "moves" de edición.

Tras el merge se reabrió una preocupación de diseño. La skill fuente (`~/.agents/skills/*`) es el catálogo real y compartido del Data Scientist: la usan humanos y otras skills para trabajo ajeno a MLLC. **Editar la copia la forkea de esa fuente**: cada mejora futura del original hay que portarla a mano a la copia, o la copia driftea en silencio. El costo es peor en una skill *fundacional* como `athena-lake-explorer`, de la que otras skills (universe, features, dataset) dependen como soporte: editarla propaga el fork a cada dependiente.

La revisión partió de un hecho del runtime. En el harness conversacional (Kiro CLI/IDE) **no hay un sandbox de código alrededor de la skill**: el agente lee el `SKILL.md` provisionado, carga siempre la skill `mllc-operations` (el protocolo de operaciones) y recibe el contexto ingenierizado de `compose-context`. Esas tres cosas ya existen y ya envuelven a cualquier skill. "Editar la copia" compite entonces con una capa externa que ya está puesta. La pregunta no es *qué arquitectura nueva hace falta*, sino **qué contenido debe vivir en la skill y qué contenido ya lo cubre la capa externa**.

## Decisión

### El binding provisiona la skill; no la forkea

Bindear una skill a una capacidad es **provisionarla**, no reshapearla. Todo lo MLLC-específico —el result envelope, la solicitud tipada, el rol nuclear/soporte, cualquier conocimiento de `.mllc/`, la ubicación de artefactos— vive en la **capa externa**: el contexto ingenierizado que compone el framework más la skill `mllc-operations` que el agente siempre carga. El cuerpo de la skill no restata nada de eso. Sustituir una skill por otra que satisface la misma capacidad no cambia el contrato ni el sobre de resultado, exactamente como en ADR-0004.

### Copia sincronizada vs. skill adoptada; la fundacional siempre verbatim

Una skill del catálogo es de uno de dos tipos, y la elección es un tradeoff consciente entre costo de sincronización y libertad de edición:

- **Copia sincronizada** — la copia espeja una fuente viva (el catálogo global del Data Scientist). Se mantiene con el diff más chico posible para que re-sincronizar con la fuente sea barato. Una skill **fundacional o de soporte compartida** —otras skills se paran sobre ella, como `athena-lake-explorer`— se provisiona **verbatim**, cero ediciones: su blast-radius de edición es cada dependiente. Una skill **hoja** admite a lo sumo **generalizaciones mínimas y aditivas** —"usá lo que el caller o el contexto te dé; si no te dieron nada, seguí con tu default de siempre"—, nunca un reemplazo sustractivo que rompa el uso standalone de la skill fuera de MLLC. Una edición así suele ser también una mejora de reutilización de la propia skill —parametrizarla en vez de hardcodear un layout—, así que **se reporta upstream** al catálogo fuente en vez de divergir callada en la copia. Una copia sincronizada **nunca se forkea**, y una skill fundacional nunca sale de este modo.
- **Skill adoptada (MLLC-owned)** — una skill **hoja** que el Data Scientist decide adoptar como propia del proyecto. Puede modificarse a mano cuanto haga falta para alinearla con el framework; el costo aceptado es que **no hay sync con un upstream**: el Data Scientist la mantiene. Una skill nuclear sin fuente externa (p. ej. `frame-initiative`, que no existe en el catálogo del Data Scientist) nace adoptada. Adoptar es **autorar** una skill (ADR-0004, mecanismo 1), no forkear una copia sincronizada.

La regla verbatim/aditiva protege de forkear una copia sincronizada sin querer y de tocar una skill fundacional; no prohíbe adoptar deliberadamente una skill hoja. En ambos tipos, la lógica MLLC-específica sigue viviendo en la capa externa: adoptar una skill hoja alinea *su propio trabajo* al framework, no reimplanta el envelope ni el estado dentro de ella.

### El criterio de completitud lo resuelve el orden de autoridad

El riesgo de no editar la skill es que su criterio de cierre propio ("listo cuando escribí el reporte" / "respondé en el chat") compita con el del framework ("no cerrado hasta registrar el resultado y que el Data Scientist decida"). Lo resuelve el **orden de autoridad**: la skill `mllc-operations` y el contrato de etapa que el agente carga outrankean la auto-concepción de la skill, así que el cierre del framework gana sin tocar la skill. No se reescribe el "Completion" de ninguna skill por este motivo. Una línea aditiva de deferral queda como excepción por-skill justificada sólo si aparece una skill con un criterio de cierre tan imperativo que en la práctica compita.

### La modificación de skills es ad-hoc, fuera del framework

El framework **no reshapea skills en runtime**. Crear o adaptar una skill es trabajo ad-hoc, a mano, hecho por fuera del producto. Por eso no existe un artefacto de product surface que instruya "cómo reshapear una skill": una guía así es proceso de desarrollo, no producto, y chocaba con la frontera product/process. El steering `mllc-skill-adaptation.md` se elimina, y la metacontract deja de afirmar que las skills del catálogo "fueron reshapeadas hasta honrar el envelope".

### La ubicación de artefactos viaja en la capa externa

Una skill verbatim que produce artefactos (p. ej. `athena-lake-explorer` en modo INVESTIGATION) exige una ubicación explícita y, correctamente, se niega a inventarla. Esa ubicación es responsabilidad del framework (metacontrato: "dónde vive el artefacto es decisión del framework"), así que viaja en el **contexto ingenierizado**, no en la skill. El **adapter la inyecta** —como ya inyecta `authority_refs` y `binding`—, nativa del harness, dejando al core agnóstico del layout; una skill nuclear la recibe del contexto y se la pasa a una skill de soporte cuando la invoca. La implementación de esta inyección es el follow-up [issue #54](https://github.com/itti-data/pr-ai-mllc/issues/54).

## Consecuencias

- Las skills del catálogo quedan lo más cerca posible de su fuente: `athena-lake-explorer` idéntica, `athena-feature-engineer` con ediciones mínimas aditivas más los fixes de staleness que ya traía. El drift respecto de la fuente se minimiza y lo que diverge queda documentado y marcado para upstream.
- Se elimina `adapters/kiro/steering/mllc-skill-adaptation.md` y se corrige la sección "skill catalog" de `mllc-metacontract.md` (deja de hablar de reshape y de apuntar al doc borrado).
- `CONTEXT.md` precisa el vocabulario: *Binding de skill* y *Provisión de skills* reflejan la provisión verbatim y la adaptación por capa externa; *Contexto ingenierizado* suma la ubicación de artefactos; *Skill de soporte* nota el caso fundacional.
- Queda abierto el follow-up #54 (inyección de la ubicación de artefactos por el adapter), consecuencia requerida de esta decisión.

### Nota de desarrollo: qué mirar al adaptar una skill a mano

Como la adaptación es ad-hoc, no hay checklist de producto. Cuando convenga acercar una skill hoja al contexto de MLLC, lo que conviene mirar es acotado: ¿la skill elige por su cuenta dónde escribir sus artefactos, en vez de tomar la ubicación de quien la invoca? ¿Lee el estado upstream globeando carpetas del proyecto en vez de aceptar lo que le pasa el contexto? ¿Afirma que su propio archivo (un log, un catálogo) "cerró" algo, en vez de dejar esa autoridad al resultado registrado? Cada una de esas se arregla con una generalización aditiva (prefer-supplied-else-default), reportable upstream, nunca con un reemplazo que rompa el uso standalone. Si en cambio una etapa necesita una skill nuclear propia (p. ej. una skill específica de `understand` en vez de usar `athena-lake-explorer` como nuclear), eso es el mecanismo 1 de ADR-0004 —skill nueva a una capacidad existente—, no una edición de la copia.

## Elementos todavía abiertos

- La forma concreta y los tests de la inyección de la ubicación de artefactos por el adapter (issue #54).
- El mismo mecanismo verbatim/aditivo deberá revisarse si un harness futuro, no conversacional, ejecutara la skill como un callable en proceso en vez de que el agente la encarne; esa posibilidad no se diseña acá.
