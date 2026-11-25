# ADR-0003: Modelo de entrega y entorno de ejecución de MLLC

- Estado: aceptada
- Fecha: 2026-09-17
- Decisión de origen: [issue #19](https://github.com/itti-data/pr-ai-mllc/issues/19)
- Mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)
- Enmienda parcial de: [ADR-0002](0002-mllc-producto-autonomo.md) (elementos abiertos: nombres de comandos y rutas)
- Enmendada por: [ADR-0005](0005-etapa-de-deployment-mllc.md) (set de etapas 6→7; agrega el token `/mllc-deploy`)
- Enmendada por: [ADR-0010](0010-token-de-soporte-mllc-issue.md) (agrega el token de soporte `/mllc-issue`, que no es una etapa)
- Enmendada por: [ADR-0008](0008-paridad-funcional-cursor-v1-mllc.md) (primitivo nativo de Cursor: de `.cursor/commands` + rules `.mdc` a Agent Skills `.cursor/skills/` + rules; y la estrategia de prueba "diferido para los tres" pasa a resolverse harness por harness, con Cursor elevado a paridad conductual en V1)

## Contexto

La spec de MLLC (#1) fijaba comportamiento observable y propiedad, pero dejaba **implícito** el modelo de entrega y el entorno de ejecución, y declaraba explícitamente que no fijaba nombres de comandos ni rutas. Un lector podía interpretar MLLC como un CLI conversacional autónomo o una librería, en lugar de lo que es: una superficie de comandos, skills y contexto que un agente de codificación LLM opera dentro de un harness de agentes, bajo la dirección del Data Scientist.

"Quién es el agente y dónde se ejecuta" no es solo un nombre físico: es un supuesto fundacional de la forma del producto. Además, dividir el trabajo en vertical slices con límites y dependencias claras exige nombres literales de la superficie que MLLC posee, no un vacío que "se resuelve luego".

Una investigación de las primitivas de extensión de cuatro harnesses estableció el hecho central: **ningún mecanismo tiene un nombre nativo idéntico en los cuatro**. Cursor usa `.cursor/commands/*.md` y rules `.mdc`; Kiro (IDE y CLI comparten el mismo harness) usa `.kiro/steering`, `.kiro/agents` y recursos `skill://`; Copilot usa prompt files `.github/prompts` (en deprecación) que migran a Agent Skills (`SKILL.md`, estándar abierto, también bajo `.agents/skills/`). Lo único portable de forma idéntica son los artefactos de archivo que el producto posee y los tokens de comando `/…`. Spec-Kitti, como prior art, ya resolvió este problema multi-asistente con la misma separación.

## Decisión

### Naturaleza y entorno de ejecución

MLLC se entrega como una **superficie de entrega** —router, comandos de etapa, skills y contratos, context engine y layout de estado— que un **agente de codificación LLM** invoca dentro de un **harness de agentes**, dirigido por el Data Scientist humano. El "agente" del producto es ese agente del harness; MLLC no es un CLI autónomo ni una librería.

### Agnosticismo del harness

MLLC es **agnóstico del harness**. Su set compatible en la primera versión es **Cursor, Kiro IDE, Kiro CLI y Copilot**, con **Kiro como harness de referencia** para desarrollo y pruebas. Ninguna capacidad propietaria de un harness entra al núcleo del producto.

### Modelo de dos capas

1. **Núcleo canónico propiedad de MLLC (nombres literales, idénticos en todos los harnesses):**
   - layout de estado y journey bajo la raíz `.mllc/` (ledger append-only y resultados de etapa);
   - plantillas y contratos de etapa en un formato canónico;
   - tokens de comando de la superficie lógica: router `/mllc` y entradas por etapa `/mllc-intake`, `/mllc-understand`, `/mllc-observe`, `/mllc-features`, `/mllc-dataset`, `/mllc-model`, `/mllc-deploy` (esta última agregada por [ADR-0005](0005-etapa-de-deployment-mllc.md); es la 7ª etapa, opcional).
2. **Adaptador por harness (mapeo, no nombre literal):** componente propiedad de MLLC que renderiza el núcleo al primitivo nativo de cada harness —Cursor (`.cursor/commands` + rules `.mdc`), Kiro (`.kiro/steering` + `.kiro/agents` + `skill://`), Copilot (`.github/skills` o `.agents/skills` con `SKILL.md`)— exponiendo el mismo `/token` aunque el archivo que lo define difiera. El adaptador es unidireccional, con fallback, sin dependencia inversa (ADR-0002).

La spec nombra literalmente el núcleo y el contrato del adaptador como comportamiento observable; las rutas nativas por harness y el formato físico de cada recurso viven en cada adaptador y se validan en el diseño ejecutable.

### Enmienda al principio de "no nombres"

Esta decisión **levanta**, para la superficie lógica, el principio previo de la spec y de los elementos abiertos de ADR-0002 según el cual no se fijaban nombres de comandos ni rutas. Los nombres de la superficie de entrega quedan **decididos**; los nombres nativos por harness y el nombre público del producto siguen abiertos (este último por ADR-0002).

### Estrategia de prueba

- **Seam conductual primario:** recorrido de caja negra de PRD a cierre de Modeling ejercitado en **Kiro** como harness de referencia, con Spec-Kitti ausente, cubriendo las tres variantes de cierre.
- **Smokes de activación por adaptador:** para Cursor, Kiro CLI y Copilot, una verificación **rápida** de que el adaptador materializa la superficie y los `/mllc-*` quedan invocables. La portabilidad a esos tres es esfuerzo diferido; para la primera versión, el comportamiento validado en Kiro es suficiente para aceptar.

## Consecuencias

- El trabajo se divide en vertical slices con límites claros: un slice para el núcleo y la superficie lógica, y un slice por adaptador de harness, cada uno dependiente del núcleo.
- La portabilidad real vive en los adaptadores; el núcleo permanece agnóstico y ningún harness gobierna el roadmap.
- La decisión es coherente con la autonomía de ADR-0002: adopción unidireccional, con fallback y sin dependencia inversa.
- El spec #1 incorpora el modelo de entrega, los nombres literales de la superficie y la estrategia de prueba en Kiro; `CONTEXT.md` incorpora el vocabulario (agente, harness de agentes, asistente compatible, adaptador de harness, superficie de entrega).

## Elementos todavía abiertos

- El formato físico exacto y las rutas nativas de cada adaptador, y el empaquetado e instalación por harness.
- Los conectores y la observabilidad que se incorporen (ADR-0002).
- El nombre público definitivo del producto, que sigue provisional conforme a ADR-0002.
