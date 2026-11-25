# ADR-0011: Catálogo de skills de referencia propiedad de MLLC

- Estado: aceptada
- Fecha: 2026-10-13
- Decisión de origen: sesión de grill sobre adaptación de skills y administración de configuración
- Reemplaza parcialmente: [ADR-0007](0007-mecanismo-de-binding-de-skills-mllc.md) (la clasificación "copia sincronizada" deja de aplicar a las skills nucleares hoja del catálogo de referencia)

## Contexto

ADR-0007 trató las skills nucleares del catálogo como copias sincronizadas del catálogo personal del Data Scientist: verbatim o con a lo sumo generalizaciones aditivas, para que re-sincronizar fuera barato. En la práctica eso dejó dentro de las skills la orquestación del mundo anterior a MLLC: el ciclo `model_dev` de `model-dev-scaffold`, handoffs explícitos a la skill siguiente, el `AGENTS.md` del proyecto como autoridad, búsqueda por glob de los artefactos de etapas previas bajo `attachments/`, rutas de salida propias y criterios de cierre propios (`UNIVERSE_LOG.md` como fuente de verdad, "the skill is done when…"). La capa externa (contexto ingenierizado + protocolo de operaciones) gana por orden de autoridad, pero el agente recibe dos guiones de orquestación que compiten. Además, todavía no hay skills generadas por usuarios: las únicas skills que MLLC bindea son las del catálogo de referencia.

## Decisión

- **MLLC reemplaza a `model-dev-scaffold`** como dueño del flujo entre etapas y del layout de artefactos. El scaffold sale del dominio: no hay `model_dev/`, `attachments/`, `AGENTS.md` de proyecto ni templates de SUMMARY/LOG del scaffold como contrato. Un proyecto con scaffold previo no es un caso soportado.
- **Las skills nucleares hoja del catálogo de referencia pasan a ser adoptadas** (MLLC-owned): `training-universe-builder`, `athena-feature-engineer`, `modeling-dataset-builder`, `ml-modeling-lab` y `sagemaker-mlops-pipeline`, igual que `frame-initiative`. Se reescriben libremente para el flujo MLLC; se acepta que no hay sync con el catálogo personal del Data Scientist.
- **`athena-lake-explorer` sigue siendo copia sincronizada verbatim.** Es nuclear de `understand`, pero también es asistente fundacional de muchas otras skills y se usa fuera de MLLC; conviene que siga siendo independiente.
- **Las skills de soporte viajan con el catálogo.** Toda skill que un binding de referencia nombra se provisiona desde el repo junto con las nucleares; un binding nunca nombra una skill que MLLC no provisiona.
- **MLLC nunca modifica skills del usuario.** Adaptar skills es trabajo de los mantenedores sobre el catálogo de referencia, fuera del flujo. Una skill que el Data Scientist genera o necesita se bindea tal como está; ADR-0007 sigue vigente en que el framework no reshapea skills en runtime.

## Consecuencias

- Las skills adoptadas dejan de describir el ciclo, de nombrar la skill siguiente y de buscar artefactos previos: lo previo les llega por el contexto ingenierizado. Esto exige que ese contexto transporte lo que hoy encuentran por glob.
- La regla verbatim/aditiva de ADR-0007 queda acotada a `athena-lake-explorer` y a las skills de soporte que se clasifiquen como copias sincronizadas.
- `CONTEXT.md` deja de describir el scaffold como etapa y área responsable.
