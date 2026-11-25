---
name: training-universe-builder
description: >
  Design and build the queries that delimit a model's training, validation and
  prediction universe, starting from what the data exploration already found. Use
  when the Data Scientist needs to define a target and its universe, pick a cutoff
  date or snapshot, choose a temporal validation strategy (temporal holdout,
  sliding window, expanding window, backtesting / walk-forward), or write the
  training-versus-scoring universe queries. Interrogates target, grain, event,
  horizon, snapshots and strategy one piece at a time, produces versionable SQL,
  and runs five temporal-integrity checks against the real query results.
---

# Training Universe Builder

Copiloto para pasar de lo que la exploración de datos ya encontró a las queries que delimitan
universo de entrenamiento, validación y predicción. El output es SQL versionable, no un análisis
descartable.

El loop es: **target → snapshot → estrategia → build → integridad → presentar evidencia**.

Concepto central: un **snapshot** es la fila (entidad, fecha_corte) que fija qué información
existe ("as of" fecha_corte) y sobre qué horizonte se observa el target. Un universo es un
conjunto de snapshots. Cada paso de este skill gira alrededor de ese concepto — volvé a él
cuando algo no cierre.

Los pasos 1 y 2 son un **interrogatorio**, no un formulario que el usuario llena solo: el
usuario rara vez trae el target ya definido con las 4 partes. Preguntá una pieza a la vez, en el
orden listado, y confirmá cada respuesta antes de pasar a la siguiente — nunca completes una
pieza faltante con un supuesto "razonable" tuyo. Si el usuario responde vago ("que use el
servicio seguido"), traducilo a una propuesta concreta y devolvésela para confirmar, no la
adoptes directo. Cuando la evidencia previa (§0) ya contesta una pieza, no la preguntes en
blanco — mostrala como propuesta ("lo explorado usa `cod_persona` como grano, ¿asumo el mismo
acá?") y confirmá igual.

Las decisiones de esta skill que cambian el resultado científico (target, grano, evento,
horizonte, snapshots, estrategia de validación) son del Data Scientist: las proponés y las
confirmás con él. Lo operativo (nombres de columnas, orden de CTEs, estilo del SQL) lo decidís
vos sin preguntar. Nunca preguntes dónde guardar algo: la ubicación te la da el contexto (§4).

---

## 0. Punto de partida — tomá lo previo del contexto

Lo que la etapa de exploración (`understand`) encontró llega en el contexto de la etapa: el
grupo de `artifact_refs` con `stage` `understand` lista sus artefactos, cada uno con su
`location` y su `description`. Leé los que la descripción indique relevantes (fuentes
candidatas, convenciones, elegibilidad, rangos de fechas) antes de preguntar nada.

Si el contexto no alcanza — falta el grupo `understand`, o necesitás el contenido completo de
ese resultado — pedíselo a MLLC con `inspect --stage understand` (el protocolo de operaciones
da el comando exacto de tu entorno). Si ese stage no tiene resultado vigente, la respuesta lo
dice y lista los resultados disponibles: pedí el que corresponda con `inspect --result-id <id>`.
No busques esos archivos por tu cuenta en el sistema de archivos.

Lo que encuentres contiene, por lo general, las respuestas candidatas para §1 y §2 (fuente de
verdad transaccional, filtros de elegibilidad, grano, granularidad por defecto): proponelas al
usuario para confirmar, no arranques de cero.

Si MLLC no tiene evidencia de `understand`, no hay exploración todavía. Decíselo al usuario y
proponé hacer ese scouting primero con **athena-lake-explorer**; no arranques el interrogatorio
de §1 sobre una tabla que nadie exploró.

### Completion criterion

Podés nombrar, sin preguntarle al usuario: la tabla fuente del evento, el filtro de
elegibilidad/reversa ya validado en la exploración (si aplica), y el rango de fechas con datos
completos. Si falta alguno de los tres y no está en lo que MLLC te dio, es un hallazgo pendiente
de la exploración, no una pregunta de universo — volvé al scouting.

## 1. Target — evento + horizonte + grano

Preguntá, en orden, hasta armar la frase: *"[entidad] hace/tiene [evento] en los [horizonte]
días/meses después del corte."*

1. **¿Qué querés predecir, en una oración, sin tecnicismos?** — dejá que el usuario lo diga en
   sus palabras primero (ej. "que el cliente pague un servicio nuevo").
2. **Grano — ¿qué es una fila del universo?** (persona, cuenta, empresa...). Si la exploración ya
   usa un grano (ej. `cod_persona`), proponelo y confirmá, no lo reinventes.
3. **Evento — ¿qué condición de lo explorado marca que "pasó"?** Traducila a columna/filtro
   concreto (ej. `flag_reversado=false AND monto > 0`) y mostrásela al usuario para que confirme
   que es eso y no otra cosa (ej. ¿cuenta un solo pago o "recurrente"?).
4. **Horizonte — ¿en qué ventana después del corte se mide el evento?** (30/60/90 días, un mes
   calendario...). Sin esta respuesta no hay snapshot — no avances sin ella.
5. **Tipo — ¿el target es binario, continuo o un conteo?** Determina la agregación del SELECT
   del target; si el usuario no lo sabe, derivalo de la pregunta 1 y confirmá.

### Completion criterion

Las 5 respuestas obtenidas y la frase final leída de vuelta al usuario con un OK explícito —
no infieras ninguna de las 4 partes (grano, evento, horizonte, tipo) sin haberla preguntado.
La frase confirmada es la fuente de verdad del resto del skill: va como comentario de cabecera
de los SQL (§4) y como primer elemento de lo que presentás al final (§6).

## 2. Snapshot — fecha(s) de corte

Un snapshot fija dos cosas: **features** = solo datos con fecha ≤ fecha_corte; **target** =
evento observado en `(fecha_corte, fecha_corte + horizonte]`. Cualquier columna que mire más
allá de fecha_corte para las features es leakage.

Preguntá, en orden:

1. **Granularidad — ¿mensual, semanal o diaria?** Ligalo a qué tan rápido cambia la
   población/evento (si lo explorado ya agrupó por mes, proponé mensual y confirmá).
2. **¿Un solo corte alcanza, o necesitás varios?** — la respuesta decide si vas a holdout simple
   o a una estrategia multi-snapshot (§3); no lo decidas vos solo, es una decisión de negocio
   (¿importa medir estabilidad en el tiempo o alcanza un número?).
3. **Rango disponible** — calculalo de la evidencia previa (no lo preguntes, es dato), y
   proponéselo al usuario para confirmar: fecha más antigua y más reciente con horizonte
   completo, es decir `fecha_corte + horizonte ≤ último dato completo`.

### Completion criterion

Granularidad y cantidad de snapshots confirmadas por el usuario, más la lista de fecha_corte
candidatas acotada al rango con horizonte completo (no fechas donde el target se saldría de los
datos completos).

## 3. Estrategia de validación temporal — elegí una rama

Presentá las ramas con su criterio, recomendá una con el motivo y dejá que el usuario elija:

| Estrategia | Cuándo | Detalle |
|---|---|---|
| **Holdout temporal simple** | 1 confirmación rápida, poco histórico | 1 corte train (más viejo) + 1 corte val (más nuevo), sin overlap de horizonte |
| **Expanding window** | mucho histórico, negocio estable, querés maximizar data de train | cada fold agrega el fold anterior al train; val siempre es la ventana siguiente |
| **Sliding window** | negocio con drift/estacionalidad fuerte, no querés que datos viejos pesen igual que los nuevos | train = ventana fija que se desliza hacia adelante; val inmediatamente después |
| **Backtesting / walk-forward** | necesitás medir estabilidad de performance a través del tiempo, no un solo número | múltiples folds train→val corriendo hacia adelante; reportás distribución de métricas |

Cargá [reference/estrategias.md](reference/estrategias.md) para el skeleton SQL de la rama
elegida antes de escribir queries — no improvises la lógica de folds sin el skeleton.

### Completion criterion

Estrategia elegida por el usuario + folds (o el único train/val) enumerados con sus fecha_corte
concretas.

## 4. Build — queries del universo

Infra Athena (setup notebook, CLI, schema cache): reutilizá
[reference/infrastructure.md de athena-lake-explorer](../athena-lake-explorer/reference/infrastructure.md)
— no la dupliques. Si delegás consultas a **athena-lake-explorer**, pasale tal cual la
ubicación de la etapa que trae el contexto.

Escribí los archivos bajo la ubicación de la etapa que el contexto entrega
(`artifact_location.stage_dir`); los archivos temporales y las pruebas intermedias van a
`scratch/` dentro de esa ubicación.

| Archivo | Contenido |
|---|---|
| `universo_entrenamiento.sql` | grano + fecha_corte + target, para todos los folds de train (columna `fold` si hay más de uno) |
| `universo_validacion.sql` | igual, para folds de validación |
| `universo_prediccion.sql` | mismo grano/elegibilidad, sin target, `fecha_corte = {{ fecha_corte_scoring }}` |

Cada SQL abre con un comentario que lleva la frase del target confirmada en §1 y la estrategia
de §3, para que se entienda solo.

Convención de columnas mínimas: `<id_entidad>, fecha_corte, target` (train/val) o
`<id_entidad>, fecha_corte` (predicción). `fecha_corte` siempre como parámetro Jinja
`{{ fecha_corte }}` (o `{{ fecha_corte_scoring }}` en predicción) — nunca hardcodeada.

### Completion criterion

Los 3 archivos existen, corren via `query_from_file()`, y cada fila resultante tiene
exactamente un snapshot por entidad (o por entidad×fold si hay backtesting) — sin duplicados.

## 5. Integridad temporal

Chequeo obligatorio, uno por uno, contra el resultado real de las queries (no en abstracto):

| Chequeo | Cómo verificarlo |
|---|---|
| Orden temporal | `MAX(fecha_corte)` de train < `MIN(fecha_corte)` de validación (holdout/sliding/expanding) |
| Sin overlap de horizonte | `fecha_corte_train + horizonte ≤ fecha_corte_val` — si no, el label de train mira datos posteriores al corte que usaste para armar val |
| Elegibilidad consistente | el filtro de población es idéntico en train/val/predicción, salvo la condición de target (que predicción no tiene) |
| Horizonte completo | ningún snapshot de train/val tiene `fecha_corte + horizonte` después del último dato completo |
| Backtesting sin fold-leak | ningún fold de validación reaparece como train de un fold posterior con el mismo horizonte todavía activo |

Si algún chequeo falla, el universo no está listo — corregí fechas o filtros y repetí el
chequeo. No lo presentes como "pendiente": cada chequeo llega a §6 con su veredicto y el número
que lo sustenta.

## 6. Presentar evidencia e interpretación

Terminás presentando al Data Scientist, no cerrando nada: registrar el resultado y decidir son
de MLLC y suyos.

Presentá:

- La frase del target confirmada (§1) y la granularidad y snapshots (§2).
- La estrategia elegida y los folds con sus fecha_corte (§3).
- Cada SQL producido, con una línea de descripción, listos para registrarse como referencias del
  resultado (ubicación, descripción, skill `training-universe-builder`).
- El veredicto de cada uno de los cinco chequeos de §5, con el valor medido, y cualquier
  excepción con su justificación.
- Tu interpretación: qué tan sólido es el universo, qué riesgos de leakage o de cobertura
  quedan, qué supuestos siguen sin confirmar.

Si la evidencia gana con un reporte legible (tablas de conteos por fold, distribución del
target por corte), podés pedírselo a **notebook-report** pasándole la ubicación de la etapa;
es opcional.

---

## Guardrail transversal

No armes la query de predicción "genérica" copiando el filtro de train y sacándole a mano el
`AND target IS NOT NULL` — repetí la condición de elegibilidad completa y verificá que exista en
el batch de scoring real (¿esa tabla/columna está disponible en producción al momento de
inferencia?). Un universo de predicción que no matchea la elegibilidad de train invalida el
resto del pipeline.
