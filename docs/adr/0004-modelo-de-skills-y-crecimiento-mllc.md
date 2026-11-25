# ADR-0004: Rol de las skills, framework y crecimiento de MLLC

- Estado: aceptada
- Fecha: 2026-09-17
- Decisión de origen: [issue #20](https://github.com/itti-data/pr-ai-mllc/issues/20)
- Mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)
- Precisa: [issue #6](https://github.com/itti-data/pr-ai-mllc/issues/6) (metacontrato y framework de bindings)
- Enmendada por: [ADR-0005](0005-etapa-de-deployment-mllc.md) (la pipeline de V1 deja de ser fija en seis; se ejercita el mecanismo 4)

## Contexto

El spec (#1) nombraba el framework de capacidades + bindings y un catálogo extensible de skills, pero subexpresaba dos entendimientos: que **el trabajo interno de cada etapa lo ejecutan skills**, y que MLLC está pensado para **crecer incorporando skills para casos de uso y dominios distintos a los actuales**. Faltaba enunciar el rol ejecutor de la skill, la frontera framework/skill y una taxonomía de crecimiento. Esta decisión precisa #6 sin reabrirlo.

## Decisión

### Rol del framework y de las skills

- El **framework no es un skill**. Mantiene y controla los contratos (constitución efectiva, contratos de etapa, golden rules), que son generales y definen la semántica de todo. Orquesta el bucle de etapa, aplica autoridad y checkpoints, posee el estado y el journey e impone su inmutabilidad, recupera contexto, cablea la resolución de golden rules, propaga el cambio de contexto y **provisiona las skills**.
- Toda etapa produce su **trabajo científico a través de una skill nuclear** bindeada; el framework nunca hace ciencia por su cuenta. Las **skills de soporte** aportan capacidades transversales (p. ej. la mecánica de consulta Athena, notebooks, inspección de Feature Store) que una skill nuclear o el Data Scientist invocan, sin asumir la autoridad de una etapa.
- El framework, con la dirección del Data Scientist, **invoca la skill dentro de un contexto ingenierizado**: compone constitución + golden rules efectivas + contrato de etapa + resultados vigentes relevantes y se lo entrega a la skill para alinearla. La skill **se moldea al contrato general**, pone el músculo dentro de ese frame y no elige su propia alineación ni conoce rutas, formatos internos ni lógica de propagación.

### Capacidad, skill y binding

- Un **contrato de etapa declara capacidades**: slots abstractos (p. ej. "investigar fuentes", "construir features as-of", "ejecutar experimentos"), no skills.
- Una **skill es un binding concreto** que satisface una o más capacidades. Una capacidad puede tener varias skills candidatas; el binding efectivo lo fija la configuración del proyecto por defecto y el Data Scientist puede overridearlo. Sustituir el binding **no cambia el contrato**.
- Los contratos definen el **resultado esperado de la etapa** (comportamiento observable y sobre de resultado), no un esquema estricto campo por campo. El detalle literal pertenece a la implementación.

### Taxonomía de crecimiento

MLLC crece por cuatro mecanismos, con distinto costo y autorización:

1. **Skill nueva bindeada a una capacidad existente** — mismo contrato y variante, nuevo método, herramienta o dominio. Camino primario y barato; no toca contratos ni núcleo. Aquí caen la mayoría de los casos de uso nuevos.
2. **Variante nueva de una etapa** — nuevo tipo de problema (además de supervisado, no supervisado, ranking y causal). Extiende el contrato con un pack de variante sin competir con el núcleo universal.
3. **Capacidad nueva declarada por un contrato** — una etapa necesita un slot que no declaraba. Toca el contrato de esa etapa, no el núcleo ni la constitución, y habilita bindear skills a ella.
4. **Etapa nueva** — un punto de decisión nuevo en la pipeline. Es el más caro y raro. Al momento de esta decisión se lo consideró fuera del alcance de crecimiento de V1, con una pipeline de seis puntos fija; [ADR-0005](0005-etapa-de-deployment-mllc.md) enmienda ese supuesto y agrega deployment como 7ª etapa opcional dentro de V1, ejercitando este mecanismo.

Regla de decisión: nueva forma de hacer trabajo existente → skill; nuevo tipo de problema → variante; falta un slot → capacidad; nuevo punto de decisión → etapa. Los caminos primarios de V1 son skill-binding y variante.

### Gobernanza del catálogo

- Catálogo inicial **acotado**: las skills nucleares actuales del Data Scientist (una por etapa) más las de soporte imprescindibles.
- Crecimiento por **opt-in explícito**, registrado y versionado; **sin catálogo global** ni devolución automática de aprendizaje entre proyectos.
- Una skill nueva honra el **sobre de resultado** del metacontrato y **no redefine la semántica de la etapa** ni trae sus propios umbrales como si fueran constitucionales; los contratos y las golden rules siguen siendo la autoridad.

### Provisión y binding al harness

- Las skills viven en **carpetas locales del proyecto**, no en una instalación global. **El framework las provisiona**: las materializa en la ubicación nativa de cada harness vía el adaptador (Kiro `skill://`/steering, Cursor rule `.mdc`, Copilot `SKILL.md`), contemplando las diferencias entre harnesses. **No se le pide al usuario instalar ni crear** las skills que MLLC usa, ni instalarlas globalmente.
- El harness, a través del adaptador de MLLC, media entre el framework y el usuario. El contexto ingenierizado viaja por el mecanismo de contexto nativo del harness. El adaptador es unidireccional y con fallback, conforme a [ADR-0002](0002-mllc-producto-autonomo.md) y [ADR-0003](0003-modelo-de-entrega-mllc.md).

## Consecuencias

- Queda explícito que las skills son las ejecutoras del trabajo interno y el framework el dueño de contratos, contexto, estado y provisión.
- El crecimiento a casos de uso nuevos tiene una taxonomía y una regla de decisión, con skill-binding y variante como caminos primarios sin tocar el núcleo.
- El usuario no carga con instalar ni autorar skills: el framework las provisiona localmente por proyecto y por harness.
- `CONTEXT.md` incorpora el vocabulario (framework MLLC, capacidad de etapa, binding de skill, variante de etapa, contexto ingenierizado, provisión de skills) y el spec #1 enuncia el rol de las skills y el crecimiento.

## Elementos todavía abiertos

- El formato canónico exacto de una skill y de una capacidad, y el esquema literal de los contratos, quedan al diseño ejecutable.
- La mecánica de provisión por harness (rutas nativas, empaquetado) se detalla en cada adaptador (ADR-0003).
