# ADR-0006: Núcleo determinista y frontera de mutación de MLLC

- Estado: aceptada
- Fecha: 2026-09-28
- Decisión de origen: sesión de grilling sobre consistencia operativa (mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1))
- Precisa: [ADR-0003](0003-modelo-de-entrega-mllc.md) (núcleo canónico y adaptadores), [ADR-0004](0004-modelo-de-skills-y-crecimiento-mllc.md) (frontera framework/skill) y [ADR-0005](0005-etapa-de-deployment-mllc.md) (alcance de la unidad inmutable en Deployment)
- Relacionada: [issue #22](https://github.com/itti-data/pr-ai-mllc/issues/22) (estado acumulativo y propagación) y [issue #24](https://github.com/itti-data/pr-ai-mllc/issues/24) (golden rules)

## Contexto

MLLC ya asignaba al framework la propiedad del estado, el journey, los contratos y la propagación de revisión. Sin embargo, la spec y los tickets no determinaban cómo hacer cumplir esa propiedad. Una implementación podía satisfacerlos de forma superficial mediante prompts que indicaran a una skill cómo editar `.mllc/`.

Los prompts y las skills son apropiados para el trabajo científico, que exige interpretación y juicio. No alcanzan para garantizar inmutabilidad del registro, transiciones válidas, un único resultado vigente, propagación transitiva o aplicación consistente de reglas bloqueantes. Al mismo tiempo, convertir cada golden rule, artefacto y decisión humana en una verificación automática haría V1 más compleja sin evidencia de que esa complejidad sea necesaria.

La decisión debe fijar una frontera de confianza pequeña. Debe dar consistencia al estado sin transformar MLLC en un servidor, una base de datos distribuida o un sistema de autenticación.

## Decisión

### Autoridad exclusiva sobre el estado canónico

MLLC tendrá un **núcleo determinista local y cohesivo**. Solo el núcleo registra resultados, aplica decisiones, cambia vigencia, propaga revisiones y modifica el estado canónico. Skills, prompts y adaptadores producen trabajo científico o traducen invocaciones, pero solicitan las mutaciones mediante operaciones lógicas tipadas.

Esta frontera es normativa. El lenguaje, los nombres físicos de comandos o scripts y el empaquetado quedan al diseño ejecutable. Los wrappers y adaptadores son delgados y no duplican semántica del estado.

El núcleo no impide que una persona modifique archivos con herramientas externas. La interfaz soportada y los componentes propiedad de MLLC realizan toda mutación canónica a través de sus operaciones.

### Estado y vistas

El journal append-only bajo `.mllc/` es la fuente de verdad. Cada entrada y schema declara su versión. El núcleo deriva vistas compactas y reconstruibles para el camino vigente, bloqueos, dependencias y revisiones. Las skills reciben la vista efectiva relevante, no el journal completo.

El estado canónico guarda sobres estructurados con identidad, conclusión, evidencia resumida, supuestos, decisión atribuida al Data Scientist, evaluaciones de reglas, dependencias exactas y referencias a artefactos. Los artefactos científicos y pesados permanecen fuera de `.mllc/`.

Los registros livianos se diseñan para poder versionarse. Locks, cachés y vistas reconstruibles no forman parte del registro versionable. V1 admite un solo escritor activo; una escritura con estado base obsoleto se rechaza como conflicto.

### Alcance de la inmutabilidad

Una vez registrado, el sobre de un resultado y sus referencias no se modifican. Una corrección crea otra revisión. V1 referencia los artefactos por ubicación y no verifica que el contenido ubicado detrás de una referencia conserve el mismo contenido. El versionado o la preservación de esos artefactos pertenece al sistema que los almacena o al usuario.

Por tanto, la garantía de V1 es **inmutabilidad del registro**, no preservación ni verificación de todos los artefactos referenciados. Un cambio de contenido en la misma ruta no invalida automáticamente un resultado.

### Operaciones lógicas mínimas

El núcleo expone responsabilidades equivalentes a:

- `initialize`: crear o recuperar una iniciativa estable;
- `inspect`: producir la vista efectiva compacta;
- `record-result`: registrar una revisión de resultado;
- `decide`: registrar y aplicar una decisión de aceptación, devolución, descarte, selección o atestación;
- `record-rule-evaluation`: registrar una evaluación y aplicar la fuerza efectiva;
- `migrate`: ejecutar una migración explícita del estado.

Los nombres son ilustrativos. Cambiar vigencia, sustituir resultados y propagar `requiere revisión` son efectos internos de estas operaciones, no acciones que ejecuta una skill por separado.

Las mutaciones son atómicas e idempotentes. Una solicitud inválida, un conflicto o un estado incompatible no cambia el journal. Las condiciones recuperables producen una respuesta estructurada con causa y acciones posibles; no derriban la sesión.

### Golden rules extensibles

El núcleo no incorpora código específico para cada golden rule. Cada regla declara o selecciona el mecanismo más barato que preserve validez: check determinista, atestación con evidencia o discusión. Una skill, script o herramienta puede actuar como verificador y devolver un resultado estructurado con evidencia.

El núcleo valida ese resultado, obtiene la fuerza efectiva del catálogo, lo registra y aplica su efecto. Un fallo de verificación se registra como `evidencia insuficiente`. Solo impide aceptar cuando la regla efectiva es bloqueante; no congela el resto del trabajo.

### Decisiones atribuidas al Data Scientist

El protocolo exige confirmación explícita del Data Scientist, pero V1 confía en que la skill la represente fielmente. El núcleo registra y aplica la decisión atribuida. No autentica al actor ni exige un handshake independiente del harness.

### Compatibilidad y pruebas

Ante una versión incompatible, el núcleo no escribe y requiere una migración explícita. La migración valida el resultado y conserva respaldo suficiente para recuperarse de un fallo.

El recorrido de caja negra en Kiro sigue siendo el seam principal del producto. Se complementa con pruebas directas del núcleo para schemas, transiciones, idempotencia, atomicidad, propagación transitiva, reglas bloqueantes, conflictos de escritor, reconstrucción de vistas y migraciones. Al menos una prueba intenta saltar una transición desde una skill o fixture y comprueba que el núcleo la rechaza sin modificar estado.

## Consecuencias

- El walking skeleton incluye desde el inicio un núcleo mínimo real. No comienza con edición directa de `.mllc/` para reemplazarla después.
- El ticket de estado profundiza journal, vistas, operaciones y propagación; golden rules reutiliza el mismo estado en lugar de crear otro mecanismo.
- Las skills conservan libertad para ejecutar ciencia y agregar reglas sin modificar el núcleo.
- Los adaptadores por harness traducen la interfaz lógica a sus primitivos nativos, pero no implementan transiciones.
- La consistencia de V1 se concentra en el registro y sus transiciones. No intenta demostrar integridad de cada artefacto ni identidad real del actor.

## Fuera de alcance de V1

- Hashes o fingerprints obligatorios de artefactos referenciados.
- Copia de datasets, modelos, notebooks o reportes dentro de `.mllc/`.
- Autenticación o firma de decisiones humanas.
- Base de datos, servidor, event bus o concurrencia distribuida.
- Código determinista específico para cada golden rule.
- Inclusión del journal completo en el contexto habitual del agente.

## Elementos todavía abiertos

- Lenguaje y estructura interna del núcleo.
- Nombres físicos y transporte de los wrappers por harness.
- Formato literal de schemas y registros, respetando las operaciones y garantías decididas aquí.
