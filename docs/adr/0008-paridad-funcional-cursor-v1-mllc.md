# ADR-0008: Cursor elevado a paridad funcional en V1

- Estado: aceptada
- Fecha: 2026-10-05
- Decisión de origen: [issue #65](https://github.com/itti-data/pr-ai-mllc/issues/65)
- Mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)
- Enmienda parcial de: [ADR-0003](0003-modelo-de-entrega-mllc.md) (estrategia de prueba y primitivo nativo de Cursor)
- Relacionada con: [ADR-0004](0004-modelo-de-skills-y-crecimiento-mllc.md) y [ADR-0007](0007-mecanismo-de-binding-de-skills-mllc.md) (modelo de skills y provisioning); [ADR-0005](0005-etapa-de-deployment-mllc.md) (7ª etapa, deploy)

## Contexto

ADR-0003 fijó Kiro como harness de referencia y **difirió la portabilidad conductual plena** de los otros tres harnesses: para V1, el comportamiento se acepta contra Kiro y los adaptadores de Cursor, Kiro CLI y Copilot solo **materializan la superficie y verifican activación**. Bajo esa postura, el adaptador de Cursor entregado (#35, PR #64) renderiza la superficie como **commands + rules** y **no provisiona las nuclear skills**; su `mllc-agent` incluye el hedge de "si la skill no está provisionada acá, decilo y no fabriques el trabajo científico".

Dos hechos movieron la decisión:

- **El modelo de extensión de Cursor cambió.** Los *commands* están saliendo de la documentación y Cursor trae un paso oficial `/migrate-to-skills` que convierte commands y *dynamic rules* (`alwaysApply:false` sin globs) en **Agent Skills** (`SKILL.md`), preservando la invocación explícita `/<nombre>`. Las rules con `alwaysApply:true` o con globs **no** migran. Agent Skills es el mismo estándar abierto que ya consume el adaptador de Copilot, y Cursor lo lee desde `.cursor/skills/` (además de `.agents/skills`, `.claude/skills`, `.codex/skills`). El rendering commands + rules del adaptador apunta a un primitivo que queda desalineado del modelo vigente.
- **Cursor va a ser un harness productivo.** Dejarlo como adaptador de activación a medio hornear hace que el agente anuncie "skill no provisionada" en mitad del ciclo. La paridad conductual con Kiro —no solo la activación de la superficie— se vuelve un requisito de V1 para Cursor.

## Decisión

### 1. Primitivo nativo de Cursor

La superficie lógica se materializa en los primitivos vigentes de Cursor:

- **Agent Skills** (`.cursor/skills/<nombre>/SKILL.md`, invocables `/<nombre>`): el router `/mllc`, los tokens de etapa, el stage metacontract y el protocolo de operations.
- **Rules** `.mdc` siempre-presentes (`alwaysApply:true`): la persona `mllc-agent` y la constitución efectiva (base + local).

`mllc-metacontract` y `mllc-operations` se provisionan como **skills de soporte que el agente carga por su descripción**, no como tokens de usuario. La superficie lógica de usuario sigue siendo exactamente el router `/mllc` más los tokens de etapa; este ADR no la cambia.

### 2. Cursor elevado a paridad funcional en V1

El adaptador de Cursor deja de ser solo de activación: **provisiona el mismo conjunto de nuclear skills que Kiro y expone el mismo conjunto de etapas**, incluida la 7ª etapa **deploy** (`/mllc-deploy`, nuclear `sagemaker-mlops-pipeline`, ADR-0005). El set de etapas de Cursor pasa de 6 a 7. El hedge de "skill no provisionada" se retira del `mllc-agent` de Cursor.

El principio que acota el alcance: **Cursor renderiza y provisiona exactamente lo que Kiro, ni más ni menos.** Las support skills que Kiro no shippea (`feature-store-explorer`, `s3-persistence-explorer`, `feature-builder`, `jupyter-notebook`) tampoco se shippean en Cursor; el agente responderá "no provisionada" para un support en ambos harnesses, lo que preserva la paridad conductual.

### 3. Fuente canónica compartida de nuclear skills

Las **nuclear skills** son cuerpos **harness-agnósticos** (el mismo contenido en cualquier harness). Se promueven de `adapters/kiro/skills/` a una **fuente única compartida** en el repo, renderizada por igual por los provisioners de Kiro y de Cursor. La relocación es pura: la salida provisionada de Kiro queda idéntica. Las **surface skills** (texto que nombra el primitivo nativo de cada harness) permanecen por adaptador. El path físico exacto de la fuente compartida se decide en el diseño ejecutable.

### 4. Estrategia de prueba resuelta por harness

La postura de ADR-0003 ("portabilidad diferida para los tres; V1 aceptado contra Kiro") pasa a **resolverse harness por harness**. Cursor sube a **paridad conductual en V1**; Copilot y Kiro CLI permanecen diferidos. La aceptación conductual end-to-end de Cursor —el journey de PRD a cierre de Modeling, en sus tres variantes de cierre— se completa por **atestación humana** en una instancia real de Cursor, reusando el patrón de cierre por atestación de MLLC para lo que vive fuera del poder del agente. El adaptador entrega, verificables automáticamente, la materialización de la superficie, el provisioning de las skills y el smoke de activación.

## Consecuencias

- Nace una fuente de skills compartida en el repo; el provisioner de Cursor gana la capacidad de provisionar nuclear skills, que hasta ahora solo tenía Kiro.
- El smoke de activación de Cursor pasa a asertar la superficie como skills más las dos rules siempre-presentes, y la presencia de las nuclear skills provisionadas.
- **Asimetría deliberada entre adaptadores:** Cursor y Copilot divergen en madurez (Cursor a paridad; Copilot diferido). Se registra aquí para que no se "corrija" por confusión; elevar Copilot sería una decisión propia y posterior.
- No cambia el núcleo determinista ni la superficie lógica (router + tokens de etapa). Es un cambio de rendering, de provisioning y de dónde viven las nuclear skills.

## Elementos todavía abiertos

- Las support skills (`feature-store-explorer`, `s3-persistence-explorer`, `feature-builder`, `jupyter-notebook`) no las provisiona ningún harness todavía; es un gap transversal fuera del alcance de este ADR.
- La elevación de Copilot —y de Kiro CLI— a paridad conductual, si el producto decide avanzarlos.
- El path físico de la fuente compartida de nuclear skills y los detalles del renderer de Cursor, que viven en el diseño ejecutable.
