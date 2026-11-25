# Archivo histórico: paquete de issues MLLC

> **ARCHIVADO — no usar como contexto, backlog ni fuente de decisiones vigentes.** La fuente de verdad es el [issue mapa #1](https://github.com/itti-data/pr-ai-mllc/issues/1) y sus issues D01–D14 en `itti-data/pr-ai-mllc`. Este archivo preserva únicamente la redacción previa a la publicación para trazabilidad histórica; su estado, labels, bloqueos y contenido pueden estar desactualizados.
>
> Correspondencia: D01 [#2](https://github.com/itti-data/pr-ai-mllc/issues/2), D02 [#3](https://github.com/itti-data/pr-ai-mllc/issues/3), D03 [#4](https://github.com/itti-data/pr-ai-mllc/issues/4), D04 [#5](https://github.com/itti-data/pr-ai-mllc/issues/5), D05 [#6](https://github.com/itti-data/pr-ai-mllc/issues/6), D06 [#7](https://github.com/itti-data/pr-ai-mllc/issues/7), D07 [#8](https://github.com/itti-data/pr-ai-mllc/issues/8), D08 [#9](https://github.com/itti-data/pr-ai-mllc/issues/9), D09 [#10](https://github.com/itti-data/pr-ai-mllc/issues/10), D10 [#11](https://github.com/itti-data/pr-ai-mllc/issues/11), D11 [#12](https://github.com/itti-data/pr-ai-mllc/issues/12), D12 [#13](https://github.com/itti-data/pr-ai-mllc/issues/13), D13 [#14](https://github.com/itti-data/pr-ai-mllc/issues/14) y D14 [#15](https://github.com/itti-data/pr-ai-mllc/issues/15).

## Issue mapa

### Título

`[Map] Adaptar Spec-Kitti a un modo de trabajo MLLC asistido`

### Labels

`map`, `ready-for-human`

### Body

## Destino

Contar con un conjunto coherente de decisiones listo para convertirse en una spec de una extensión MLLC reutilizable de Spec-Kitti. La extensión debe acompañar a un Data Scientist desde un PRD hasta un modelo validado mediante una pipeline lineal por dependencias, ejecutada etapa por etapa bajo control del Data Scientist.

El agente realiza el trabajo pesado, presenta evidencia e interpretación, conserva el registro acumulativo y recomienda el siguiente paso. El Data Scientist decide cuándo aceptar, revisar, descartar o retomar un resultado.

## Prioridades

1. Reducir el tiempo hasta obtener evidencia útil.
2. Evitar interrupciones que no correspondan a decisiones reales del Data Scientist.
3. Evitar artefactos sin valor para el análisis o la continuidad del trabajo.
4. Reducir la cantidad de comandos solo cuando no perjudique la comodidad de uso.

## Decisiones ya fijadas

- El modo MLLC es distinto del flujo de desarrollo de software de Spec-Kitti, aunque ambos podrían compartir distribución o repositorio en el futuro.
- La adaptación llega hasta un modelo validado; implementación, deployment y operación quedan fuera.
- No se preservan obligatoriamente los nombres, layouts ni handoffs de los skills actuales.
- El PRD es una entrada; de él se destila una iniciativa de modelado mínima y evolutiva.
- La constitución gobierna el proceso completo; los contratos gobiernan etapas y las golden rules aportan prácticas evolutivas.
- Cada resultado de etapa combina evidencia, interpretación, decisión y artefactos técnicos cuando correspondan.
- La historia es acumulativa: probar otra alternativa no elimina avances anteriores.
- V1 mantiene un resultado vigente por etapa. Admite candidatos e historia, pero no branching multidimensional a través de toda la pipeline.
- Las golden rules no bloquean automáticamente una decisión sin autoridad explícita del Data Scientist.
- Se ofrecerán un router orientativo y accesos directos por capacidad.
- El packaging y la topología de repositorios se deciden después del comportamiento.

## Fuera de alcance

- Automatizar el ciclo completo en una sola corrida.
- Construir DAGs, serving, monitoring productivo o deployment.
- Diseñar un scheduler autónomo de etapas.
- Soportar en V1 árboles genéricos de ramas que se propaguen por múltiples etapas.
- Elegir fork, paquete hermano o distribución conjunta antes de resolver los contratos funcionales.

## Mapa de decisiones

```mermaid
flowchart TD
  MAP[Modo MLLC listo para spec]

  D01[D01 Constitución y autoridad]
  D02[D02 PRD a iniciativa evolutiva]
  D03[D03 Estado acumulativo y revisiones]
  D04[D04 Experiencia de sesión y navegación]
  D05[D05 Metamodelo de contrato de etapa]
  D06[D06 Gobernanza de golden rules]
  D07[D07 Contrato: entender datos y problema]
  D08[D08 Contrato: observación y evaluación]
  D09[D09 Contrato: señales y features]
  D10[D10 Contrato: dataset]
  D11[D11 Contrato de modelo validado]
  D12[D12 Contrato: experimentación y validación]
  D13[D13 Arquitectura de integración con Spec-Kitti]
  D14[D14 Packaging y topología de repositorios]

  MAP --> D01
  MAP --> D02
  D01 --> D03
  D02 --> D03
  D01 --> D04
  D02 --> D04
  D03 --> D05
  D04 --> D05
  D01 --> D06
  D05 --> D06
  D02 --> D07
  D05 --> D07
  D06 --> D07
  D07 --> D08
  D08 --> D09
  D09 --> D10
  D10 --> D11
  D06 --> D11
  D10 --> D12
  D11 --> D12
  D03 --> D13
  D04 --> D13
  D06 --> D13
  D07 --> D13
  D08 --> D13
  D09 --> D13
  D10 --> D13
  D12 --> D13
  D13 --> D14
```

## Frontera actual

### Desbloqueados

- [ ] D01 — Definir la constitución MLLC y su modelo de autoridad.
- [ ] D02 — Definir y probar cómo un PRD se destila en una iniciativa evolutiva.

### Justo detrás de la frontera

- [ ] D03 — Requiere D01 y D02.
- [ ] D04 — Requiere D01 y D02.

### Bajo niebla

- [ ] D05–D14. Sus preguntas están identificadas, pero resolverlas antes de D01–D04 impondría contratos prematuros.

## Criterio de llegada

El mapa está listo para convertirse en spec cuando:

- todos los tickets D01–D14 registran una decisión y su razonamiento;
- los contratos forman una pipeline coherente desde PRD hasta modelo validado;
- el modelo de estado permite volver atrás sin pérdida y señala resultados que requieren revisión;
- constitution, contratos y golden rules tienen autoridades no solapadas;
- el diseño preserva el control del Data Scientist;
- la arquitectura de integración y el packaging se eligen a partir del comportamiento acordado, no al revés.

---

## D01 — Constitución y autoridad

### Título

`[Needs Grilling] ¿Qué gobierna la constitución MLLC?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

Nada.

### Body

## Pregunta

¿Qué principios estables deben acompañar todo el ciclo MLLC y cómo se reparte la autoridad entre Data Scientist, agente, contratos de etapa y golden rules?

## Punto de partida

La constitución no debe contener prácticas estadísticas ni checklists de una etapa. Debe gobernar la colaboración y continuidad del proceso. El núcleo candidato es:

- el Data Scientist conserva la autoridad sobre decisiones analíticas;
- el agente distingue evidencia, interpretación y recomendación;
- incertidumbres, supuestos y limitaciones permanecen explícitos;
- las decisiones se pueden rastrear hasta su evidencia;
- el trabajo es acumulativo y no se elimina silenciosamente;
- cambiar una decisión previa obliga a revisar resultados dependientes;
- una herramienta que termina correctamente no completa por sí sola una etapa.

## Debe decidir

- principios incluidos y exclusiones explícitas;
- precedencia entre constitution, contrato de etapa, golden rule y decisión del Data Scientist;
- qué significa aceptar una etapa;
- cuándo el agente debe detenerse y cuándo solo debe recomendar;
- cómo se registra una excepción autorizada por el Data Scientist.

## Termina cuando

Existe una carta breve, estable y libre de prácticas específicas de EDA, estadística, features o modeling, con autoridad y precedencia inequívocas.

---

## D02 — PRD a iniciativa evolutiva

### Título

`[Build HITL Prototype] ¿Cómo se destila un PRD en una iniciativa de modelado evolutiva?`

### Labels

`decision`, `build-hitl-prototype`, `ready-for-agent`

### Blocked by

Nada.

### Body

## Pregunta

¿Cuál es el contrato mínimo que permite empezar a producir evidencia útil sin inventar target, horizonte, población o solución técnica que el PRD todavía no define?

## Hipótesis a probar

Un prototipo de entrevista debe extraer del PRD:

- problema y oportunidad;
- decisión o experiencia que el resultado habilitará;
- entidad o población candidata;
- resultado predictivo o recomendación buscada;
- métrica de negocio;
- restricciones conocidas;
- hipótesis, contradicciones y pendientes.

Target, horizonte, validación y features pueden completarse en etapas posteriores. Una solución rule-based puede comenzar como baseline y competir con alternativas sin que el intake decida su destino.

## Prototipo mínimo

Probar el flujo con al menos tres entradas:

1. un PRD detallado pero contradictorio, usando `examples/prd_next_best_product.md`;
2. un PRD incompleto;
3. un pedido técnicamente detallado pero débil en objetivo de negocio.

## Debe decidir

- template mínimo de iniciativa;
- preguntas obligatorias y preguntas diferibles;
- representación de desconocidos y contradicciones;
- qué campos completa cada etapa posterior;
- cuándo el intake puede declarar que existe una iniciativa utilizable.

## Termina cuando

El prototipo permite comparar alternativas de contrato y registra feedback real del usuario sobre claridad, fricción y utilidad.

---

## D03 — Estado acumulativo y revisiones

### Título

`[Needs Grilling] ¿Cómo se conserva un camino acumulativo sin branching multidimensional?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D01 y D02.

### Body

## Pregunta

¿Cómo se representan candidatos, decisiones, revisiones y dependencias para volver atrás sin perder avances, manteniendo un único camino vigente en V1?

## Modelo candidato

Cada resultado tiene una revisión identificable y puede estar:

- `en exploración`;
- `aceptado`;
- `vigente`;
- `deprecado`;
- `requiere revisión`;
- `descartado`.

Una etapa conserva varios candidatos e historia, pero solo un resultado vigente. Cada resultado downstream referencia las revisiones upstream que utilizó. Cambiar una revisión upstream no borra resultados: los marca para revisión cuando corresponda.

## Debe decidir

- identidad y versionado de resultados;
- transición de estados y autoridad para ejecutarla;
- representación de `derived_from` o equivalente;
- reglas de invalidación downstream;
- cómo retomar un resultado deprecado;
- qué historial es append-only y qué vistas reflejan el estado vigente;
- límite exacto entre alternativas dentro de una etapa y branching fuera de V1.

## Termina cuando

Se puede narrar y representar el caso: aceptar A, avanzar dos etapas, volver atrás, probar B, comparar, retomar A y saber qué resultados siguen siendo confiables.

---

## D04 — Experiencia de sesión y navegación

### Título

`[Build HITL Prototype] ¿Cómo trabaja el Data Scientist una etapa con asistencia del agente?`

### Labels

`decision`, `build-hitl-prototype`, `ready-for-agent`

### Blocked by

D01 y D02.

### Body

## Pregunta

¿Qué interacción minimiza el tiempo hasta evidencia útil sin quitar al Data Scientist el control de análisis y decisiones?

## Patrón candidato

```text
orientar → acordar objetivo inmediato → ejecutar trabajo pesado
→ interpretar con el usuario → registrar resultado y decisión
→ recomendar siguiente actividad
```

Debe existir un router que muestre estado y recomiende el siguiente paso, junto con accesos directos por capacidad para usuarios expertos.

## Debe probar

- inicio desde PRD;
- continuación de una etapa interrumpida;
- acceso directo a una etapa;
- decisión de volver atrás;
- warning de golden rule;
- recomendación del agente rechazada por el Data Scientist.

## Debe decidir

- qué contexto se muestra al entrar;
- qué preguntas se agrupan y cuáles justifican una interrupción;
- cómo se acepta, pospone o rechaza una recomendación;
- cómo se presenta evidencia frente a interpretación;
- cómo se cierra una sesión sin fingir que la etapa está completa.

## Termina cuando

Un prototipo conversacional demuestra que el usuario puede orientarse, obtener evidencia, decidir y continuar sin una fase `plan` separada.

---

## D05 — Metamodelo de contrato de etapa

### Título

`[Needs Grilling] ¿Qué contrato común debe cumplir cada etapa MLLC?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D03 y D04.

### Body

## Pregunta

¿Qué estructura común permite que cada etapa especialice el proceso sin convertirse en otra constitución ni acoplarse a un skill concreto?

## Debe decidir

- propósito y pregunta central;
- prerrequisitos obligatorios frente a contexto deseable;
- información que consume y revisiones de las que depende;
- evidencia, interpretación, decisión y artefactos que produce;
- decisiones reservadas al Data Scientist;
- condiciones para aceptar o dejar abierta una etapa;
- aplicación de golden rules;
- posibles recomendaciones hacia adelante o hacia atrás;
- información que actualiza en la iniciativa y en el índice central.

## Termina cuando

Existe un schema conceptual que puede expresar las cinco etapas sin forzarlas a generar los mismos archivos ni ejecutar el mismo tipo de trabajo.

---

## D06 — Gobernanza de golden rules

### Título

`[Needs Grilling] ¿Cómo guían las golden rules sin quitar control al Data Scientist?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D01 y D05.

### Body

## Pregunta

¿Cómo se versionan, aplican y resuelven reglas evolutivas de Data Science, estadística y ML sin convertir recomendaciones discutibles en bloqueos automáticos?

## Severidades candidatas

- `guidance`: sugerencia educativa;
- `warning`: requiere atención o justificación;
- `decision-gated`: solo bloquea la aceptación si el Data Scientist o la política de la iniciativa le otorgó previamente esa autoridad.

No hay `blocking invariant` automático por defecto. Una imposibilidad técnica o falta de prerrequisito no es una golden rule.

## Debe decidir

- scope por etapa, tecnología, tipo de problema y riesgo;
- severidades y autoridad para elevarlas;
- evidencia necesaria para declarar pass, warning o no evaluable;
- mecanismo de excepción y justificación;
- versionado y efecto de actualizar reglas sobre resultados históricos;
- qué puede verificarse de forma determinista y qué requiere attestation o discusión.

## Termina cuando

Las rules pueden mejorar la práctica sin secuestrar una decisión del Data Scientist ni fabricar un verde cuando falta evidencia.

---

## D07 — Contrato de entender datos y problema

### Título

`[Needs Grilling] ¿Qué debe resolver la etapa de entender datos y problema?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D02, D05 y D06.

### Body

## Pregunta

¿Cuál es la frontera entre el intake del PRD y la primera etapa que investiga el problema, fuentes disponibles, factibilidad y ambigüedades?

## Debe decidir

- preguntas que pertenecen al framing frente a EDA;
- evidencia mínima de disponibilidad y calidad de fuentes;
- cómo tratar una solución propuesta prematuramente en el PRD;
- condiciones para recomendar avanzar, reformular o detener la iniciativa;
- campos de la iniciativa que esta etapa puede precisar;
- resultado esperado y decisiones del Data Scientist.

## Termina cuando

El handoff hacia observación y evaluación contiene suficiente evidencia para definir población, target y estrategia de evaluación sin afirmar que ya están decididos.

---

## D08 — Contrato de observación y evaluación

### Título

`[Needs Grilling] ¿Qué debe fijar la etapa de observación y evaluación?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D07.

### Body

## Pregunta

¿Qué decisiones convierten la iniciativa en observaciones evaluables sin filtrar información futura ni confundir métricas de negocio con métricas del modelo?

## Debe decidir

- entidad, población y grano;
- target o resultado observable;
- cortes, horizonte y disponibilidad de información cuando apliquen;
- estrategia de validación y splits;
- baseline de evaluación, no necesariamente un modelo ML;
- métricas y criterios aún diferibles;
- evidencia y aceptación necesarias para alimentar señales/features.

## Termina cuando

Existe un contrato reproducible de qué se predice o recomienda, para quién, cuándo y cómo se evaluará, con desconocidos explícitos.

---

## D09 — Contrato de señales y features

### Título

`[Needs Grilling] ¿Cómo se diseñan, prueban y aceptan señales o features?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D08.

### Body

## Pregunta

¿Cómo conviven ideación, reutilización de Feature Store, exploración del lake, evaluación empírica y decisión del Data Scientist en una sola capacidad coherente?

## Debe decidir

- ciclo de hipótesis, probe, aceptación, descarte y revisión;
- evidencia para cobertura, disponibilidad, estabilidad y leakage;
- contrato temporal cuando aplique;
- relación entre candidatos y catálogo vigente;
- artefactos técnicos reutilizables;
- actualización de la iniciativa y handoff al dataset;
- golden rules específicas sin incorporarlas al contrato estable.

## Termina cuando

Una feature aceptada tiene semántica, evidencia y cálculo reproducible; una descartada conserva la razón y puede retomarse.

---

## D10 — Contrato de dataset

### Título

`[Needs Grilling] ¿Cuándo un dataset está listo para experimentar?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D09.

### Body

## Pregunta

¿Qué debe ensamblar, comprobar y explicar esta etapa antes de que el Data Scientist acepte una matriz para experimentación?

## Debe decidir

- receta común y reproducible;
- paridad entre splits y futuros usos previstos dentro del alcance;
- controles de grano, target, overlap, missingness y esquema;
- sampling y transformaciones que pertenecen al dataset frente al experimento;
- evidencia de calidad e interpretación;
- estado de exports frente a receta autoritativa;
- efectos de cambiar universo o features.

## Termina cuando

El Data Scientist puede aceptar explícitamente una revisión de dataset y conocer sus limitaciones, sin que la mera exportación de un archivo complete la etapa.

---

## D11 — Contrato de modelo validado

### Título

`[Needs Grilling] ¿Qué significa modelo validado al final del modo MLLC?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D06 y D10.

### Body

## Pregunta

¿Cuál es el criterio terminal suficientemente firme para orientar a los agentes, pero flexible para aceptar una heurística o baseline cuando es la mejor solución disponible?

## Núcleo candidato

- contrato de evaluación aceptado;
- datos y cálculo reproducibles;
- comparación fuera de muestra contra alternativas relevantes;
- análisis de estabilidad, segmentos, errores y riesgos aplicables;
- limitaciones y supuestos registrados;
- aceptación explícita del Data Scientist.

No exige readiness operacional, deployment, serving ni monitoreo productivo. Explicabilidad y fairness se aplican según riesgo, contexto y golden rules, no necesariamente como condiciones universales.

## Debe decidir

- mínimos universales frente a criterios por iniciativa;
- significado de “mejor” cuando simplicidad, desempeño y costo compiten;
- cuándo un baseline puede declararse resultado final;
- qué evidencia hace falta para declarar no validado o inconcluso;
- autoridad y registro de excepciones.

## Termina cuando

Dos agentes distintos pueden reconocer el mismo punto terminal sin reducirlo a una métrica aislada.

---

## D12 — Contrato de experimentación y validación

### Título

`[Needs Grilling] ¿Cómo itera Modeling hasta producir o rechazar un modelo validado?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D10 y D11.

### Body

## Pregunta

¿Cómo se organizan baseline, experimentos, comparación, análisis de errores y decisión sin imponer complejidad ni confundir el experimento líder con un modelo validado?

## Debe decidir

- spec mínimo previo al baseline;
- identidad y reproducibilidad de experimentos;
- relación entre heurísticas, reglas y modelos ML;
- criterios para proponer, detener o ampliar experimentos;
- comparación y elección de resultado vigente;
- incorporación de análisis de errores, segmentos y robustez;
- cierre validado, no validado o inconcluso;
- retorno a dataset, features, evaluación o framing.

## Termina cuando

La etapa puede conducir iteraciones acumulativas hasta el contrato D11, preservando alternativas y razones de descarte.

---

## D13 — Arquitectura de integración con Spec-Kitti

### Título

`[Needs Research] ¿Qué primitivas de Spec-Kitti debe reutilizar o extender el modo MLLC?`

### Labels

`decision`, `needs-research`, `ready-for-agent`

### Blocked by

D03, D04, D06, D07, D08, D09, D10 y D12.

### Body

## Pregunta

¿Cómo se materializa el comportamiento acordado usando o extendiendo constitution, commands, skills, rules, context engine, changelog y artefactos de Spec-Kitti sin heredar accidentalmente su flujo software `specify → plan → tasks → implement`?

## Investigación requerida

- mapear cada contrato acordado a primitivas actuales;
- identificar qué se reutiliza sin cambios;
- identificar qué necesita extensión;
- detectar supuestos software que no aplican a MLLC;
- comparar perfil/plugin, capa compartida y paquete hermano;
- evaluar cómo mantener el plan just-in-time dentro de cada etapa;
- evaluar compatibilidad de golden rules por etapa y estado acumulativo.

## Debe decidir

- seams y responsabilidades entre core compartido y modo MLLC;
- artefactos canónicos y mecanismos de instalación;
- integración con ledger, rules y context;
- límites para evitar acoplar decisiones de dominio a nombres de skills actuales.

## Termina cuando

Existe una arquitectura recomendada con alternativas descartadas y consecuencias, basada en los contratos funcionales ya resueltos.

---

## D14 — Packaging y topología de repositorios

### Título

`[Needs Grilling] ¿Cómo se distribuyen juntos pero separados Spec-Kitti software y MLLC?`

### Labels

`decision`, `needs-grilling`, `ready-for-human`

### Blocked by

D13.

### Body

## Pregunta

¿El modo MLLC debe vivir como perfil/plugin, paquete hermano, distribución conjunta o fork, y qué topología de repositorios permite evolución independiente bajo un paraguas común?

## Opciones mínimas a comparar

- extensión dentro del repositorio de Spec-Kitti;
- paquete hermano sobre un core compartido;
- distribución paraguas que instala ambos modos;
- fork especializado con sincronización explícita de upstream.

## Debe decidir

- ownership y ritmo de releases;
- dependencia y compatibilidad con el core;
- experiencia de instalación y selección de modo;
- estrategia de actualización;
- riesgo de divergencia y costo de mantenimiento;
- posibilidad de coexistencia en un mismo repositorio de usuario.

## Termina cuando

La topología elegida implementa la separación funcional acordada y su costo de evolución es explícito. Un fork no se elige por conveniencia inicial sin comparar las demás opciones.
