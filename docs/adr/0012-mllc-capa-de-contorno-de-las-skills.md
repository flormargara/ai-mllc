# ADR-0012: MLLC como capa de contorno — las skills conducen su metodología

- Estado: aceptada
- Fecha: 2026-10-13
- Decisión de origen: sesión de grill sobre adaptación de skills y administración de configuración
- Precisa: [ADR-0007](0007-mecanismo-de-binding-de-skills-mllc.md), [ADR-0011](0011-catalogo-de-skills-de-referencia-propiedad-de-mllc.md)

## Contexto

Al sacar la orquestación de las skills adoptadas (ADR-0011) aparece la tentación opuesta: que MLLC absorba también la metodología de cada skill — convertir sus chequeos de integridad en golden rules, exigirle un formato de reporte, cortarle las preguntas al Data Scientist. Eso le quitaría al Data Scientist la agilidad de pensar con sus propias skills, y todavía no hay skills de usuario, pero las habrá. Al mismo tiempo, una skill que deja de buscar artefactos previos por glob necesita que MLLC le dé esa información de forma consistente.

## Decisión

- **MLLC es contorno, no metodología.** Decide el flujo entre etapas, dónde viven los artefactos, qué se registra y quién cierra. Lo que la skill hace dentro de su etapa —sus pasos, sus chequeos, sus umbrales, sus preguntas— es de la skill.
- **Los chequeos de una skill son suyos.** MLLC no los convierte en golden rules ni le impone cómo reportarlos; a lo sumo registra lo que la skill reportó. Las golden rules son un extra que agrega el catálogo del proyecto, no un reemplazo de los chequeos de la skill.
- **Las skills siguen preguntando.** El interrogatorio para definir decisiones materiales (target, horizonte, sampling, métrica, criterio de "suficiente") es parte de la metodología y se conserva. Lo que una skill nunca pregunta ni decide es dónde escribir: eso lo da el framework.
- **Lo previo se pide a MLLC, no se busca.** El contexto ingenierizado incluye las referencias a artefactos de todos los resultados del camino vigente, y el agente puede pedirle a MLLC el resto del contexto de etapas previas que su tarea necesite. Una skill nunca recorre el filesystem para encontrar el trabajo de otra etapa.
- **Toda salida queda registrada.** Los outputs de una etapa —reportes, plots, SQL, código, exports— son valiosos para el Data Scientist y se registran como referencias del resultado, para que se sepa dónde está la información. Vale también para skills de usuario que no conocen MLLC: el registro lo hace la capa externa al grabar el resultado. Lo que no se conserva son los logs de decisiones propios de una skill: decisiones y veredictos viven en el resultado y en la decisión del Data Scientist.

## Consecuencias

- `compose-context` debe transportar `artifact_refs` del camino vigente (hoy los descarta), y debe existir una lectura a demanda acotada del contenido de un resultado previo (hoy solo `inspect`, que devuelve todo).
- El protocolo de operaciones debe pedir explícitamente registrar las salidas como referencias (hoy `record-result` acepta `--artifact-refs` pero el protocolo no lo menciona).
- Las skills adoptadas pierden sus logs de decisiones (`UNIVERSE_LOG.md`, `DATA_PREP_LOG.md`, `skill-learning-log.md`) y conservan sus artefactos de trabajo, sus gates por paso y sus interrogatorios.
