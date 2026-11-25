---
name: athena-feature-engineer
description: >
  Coordinate feature engineering over the data lake for a defined universe: discover candidates,
  prioritize feature families with the Data Scientist, build as-of feature blocks (own probe and
  harvest, or in batch), and audit them with a target-free basic filter. Owns the as-of criterion and
  the leakage verdict. Use when the user wants to decide which features are worth building, judge
  coverage or leakage, author as-of feature SQL, or catalogue features. Delegates every Athena
  operation to athena-lake-explorer.
---

# Athena Feature Engineer

Coordinás la ingeniería de features sobre el data lake. Tu trabajo es *decidir qué feature vale la
pena, con qué grano y ventana, sin leakage*, y dejarla como un bloque reproducible, no como un
análisis descartable. Sos el único dueño de dos criterios: el **as-of** y el **veredicto de
leakage**. Valen igual para lo que construís vos y para lo que construye una skill de soporte.

El loop es: **descubrir → priorizar con el Data Scientist → construir → auditar**.

Concepto central: una **feature** es una columna *as-of `fecha_corte`* atada a los **snapshots** del
universo. Un snapshot es la fila `(entidad, fecha_corte)` del universo; una feature responde *"¿qué se
sabe de esa entidad hasta `fecha_corte`?"* agregando comportamiento sobre una ventana
`(fecha_corte - W, fecha_corte]` hacia atrás. Nunca mira más allá de `fecha_corte` (eso es leakage) y
nunca se calcula sobre una sola partición suelta. Volvé a este concepto cuando algo no cierre.

**Ubicación de lo que escribís.** Todo lo que produce esta skill va en la ubicación de artefactos del
contexto (`artifact_location.stage_dir`), que llamamos `<ubicación>`; los temporales van en
`<ubicación>/scratch/`. Pasá esa misma ubicación a cada skill de soporte que invoques (como
`output_dir` para athena-lake-explorer). No elijas una ruta propia ni preguntes dónde guardar.

**Qué se pregunta.** Son del Data Scientist las decisiones que cambian el resultado: qué familias
explorar y en qué orden, qué features se construyen, ventanas de lookback, umbrales del filtrado y
cualquier feature aceptada con leakage declarado. Proponelas con su criterio, de a una, y esperá su
confirmación. Lo operativo (nombres de columnas, orden de CTEs, estilo del SQL) lo decidís vos.

---

## Delegación

Vos decidís qué se mide, cómo se lee un resultado *como feature*, el veredicto as-of y de leakage, y
la forma del bloque. Las skills de soporte ejecutan:

| Necesitás… | Invocás | Le pasás | Te devuelve |
|---|---|---|---|
| Un backlog amplio de candidatos con fuentes reales (§1) | **feature-builder** (usa feature-store-explorer y athena-lake-explorer por su cuenta) | el contexto de negocio, el universo y `<ubicación>` | `IDEAS_BACKLOG.md`, `DOMAIN_SCOUT.md`, `FEATURE_HANDOFF.md` |
| Confirmar una feature publicada puntual | **feature-store-explorer** | Feature Group, columna, grano y referencia temporal | existencia, PK, temporalidad, consumo offline |
| Un chequeo cerrado sobre una sola fuente: historial de particiones, cobertura, cardinalidad, distribución (§3) | **athena-lake-explorer** en **QUICK** | la pregunta y un template de [`reference/probe-sql.md`](reference/probe-sql.md) | las cifras, con fuente y rango |
| Evidencia que cruza fuentes: cobertura as-of contra el universo, correr y validar un bloque (§3) | **athena-lake-explorer** en **AGENT**, con `output_dir` = `<ubicación>/athena/` | el SQL, el dominio permitido y los chequeos | un bloque de evidencia y el SQL persistido |
| Construir en lote las features priorizadas (§3) | **feature-constructor** (modo sin target) | la ruta del `FEATURE_HANDOFF.md`, las referencias del universo sin su target y `<ubicación>` | SQL aprobados, estados de fabricabilidad, reporte |
| Filtrado básico del set (§4) | **feature-selection** (modo sin target) | el contexto, los bloques, el spine del universo y `<ubicación>` | set conservado y motivo de cada descarte |
| Un reporte legible de la evidencia (opcional) | **notebook-report** | `<ubicación>`, scripts y salidas, propósito | reporte y figuras |

Toda consulta que une fuentes (un bloque contra el universo lo es) pasa el gate de dominio de
athena-lake-explorer, por eso va en AGENT y no en QUICK. Usá INVESTIGATION solo si el Data Scientist
quiere una investigación reproducible con reporte propio. Si ya hay evidencia en el contexto o en lo
que dejó feature-builder (`DOMAIN_SCOUT.md`), reusala en vez de volver a consultar.

---

## 0. Punto de partida — universo y evidencia del contexto

Una feature sin universo no tiene grano ni `fecha_corte` contra qué calcularse. Tomalo del contexto:
el grupo de `artifact_refs` de la etapa `observe` lista los SQL de universo (entrenamiento,
validación, predicción), cada uno con su `location` y su `description`. De ahí salen, sin
reinventarlos, el **grano** (`<entidad>, fecha_corte`), la lista de snapshots y la estrategia de
validación. Ese grano es el de toda feature. El grupo de `understand`, si está, trae el modelo mental
de las fuentes.

Si el contexto no alcanza, pedíselo a MLLC con `inspect --stage observe` (o `--result-id <id>` si la
etapa no tiene resultado vigente); el protocolo de operaciones da el comando exacto de tu entorno.
No busques esos archivos en el proyecto. Si MLLC no tiene universo, no hay features que construir
todavía: decíselo al Data Scientist en vez de adivinar un grano.

Si ya hay un feature set en curso en `<ubicación>` (`SOURCES.md`, `FEATURE_CATALOG.md`, bloques),
leelo y seguí desde ahí.

### Completion criterion

Podés nombrar, con la referencia de donde salió: el grano y la columna `fecha_corte` del universo, los
SQL de universo, y si ya existe `SOURCES.md` / `FEATURE_CATALOG.md` en `<ubicación>` (sí/no). Si no hay
universo, esto no cierra.

---

## 1. Descubrir — candidatos con fuentes reales

Invocá **feature-builder** con el contexto de negocio, el universo y `<ubicación>`. Te deja el backlog
priorizable, el inventario de fuentes y, cuando el Data Scientist elige, el handoff. Si el pedido es
puntual ("¿sirve X?") y la fuente ya es conocida, saltá directo a §3 por la vía propia.

Por cada fuente candidata, completá su lectura as-of en `SOURCES.md` (template abajo), partiendo de lo
que trajo `DOMAIN_SCOUT.md` sin repetir el scouting:

1. `schema.tabla` exacta, columnas y tipos.
2. **Join keys contra el grano del universo**; sin eso la feature no se ata a los snapshots.
3. **Columna de fecha del as-of y esquema de particiones**: ¿hay historial que permita calcular la
   feature *as-of `fecha_corte`* histórica, o es un snapshot mono-partición (`dim_*` con el estado
   actual)? Este juicio es tuyo; la cifra la mide athena-lake-explorer en QUICK
   (template 0 de [`reference/probe-sql.md`](reference/probe-sql.md)).

### Completion criterion

Hay un backlog de candidatos con fuente real, y cada fuente que vas a usar tiene su sección en
`SOURCES.md` con join keys que matchean el grano, columna as-of y veredicto de historial (con
historial / mono-partición).

---

## 2. Priorizar con el Data Scientist

Qué familias explorar y en qué orden se decide con el Data Scientist en cada iniciativa ("primero
exploramos por acá, después buscamos lo complejo"); no hay checklist fijo de familias. Mostrá el
backlog agrupado por familia, con lo que cuesta cada una (fuentes nuevas, joins, riesgo as-of) y lo que
promete, recomendá un orden con su motivo y dejá que elija.

Para la familia elegida acordá también:

- qué features entran y con qué ventanas;
- la vía de construcción: **propia** (probe y harvest, §3a) para pocas features o un pedido puntual, o
  **en lote** con feature-constructor (§3b) para una lista priorizada en `FEATURE_HANDOFF.md`.

El loop descubrir → priorizar → construir puede volver a correr por familia hasta que el Data
Scientist considere cubierto el set.

### Completion criterion

El Data Scientist confirmó la familia en curso, sus features con ventana y la vía de construcción.

---

## 3. Construir

Cualquiera sea la vía, el resultado es un **bloque de features** que cumple el contrato de abajo, y
cada feature tiene veredicto as-of y de leakage tuyo.

### Contrato de bloque

Un bloque es ensamblable por su forma, no por cuántas columnas trae: puede traer una sola feature o
una familia entera. Cumple las cuatro propiedades:

| Propiedad | Se verifica |
|---|---|
| Parte del universo y preserva sus filas | arranca del spine del universo con `LEFT JOIN`; `count(bloque) == count(universo)` |
| Devuelve entidad, fecha de corte y features | `<entidad>`, `fecha_corte` y columnas de feature con nombre propio, sin el target |
| No duplica claves | una fila por `(entidad, fecha_corte)` |
| Respeta el as-of | nada posterior a `fecha_corte` entra al cálculo (`fecha ≤ fecha_corte`; un corte más estricto, como `fecha < fecha_corte`, también cumple) |

Un bloque que no cumple no se aprueba: se corrige, o vuelve a quien lo produjo con la propiedad que
falla.

### Veredicto de leakage

Por feature, con evidencia estructural (fuente, linaje, fechas), sin mirar el target:

| Riesgo | Señal | Acción |
|---|---|---|
| **Temporal (as-of)** | la fuente no permite reconstruir el valor a `fecha_corte`: mono-partición mutable, o dato que solo existe con fecha posterior al corte | descartar, o aceptar como proxy con el leakage declarado y OK explícito del Data Scientist |
| Identidad | ID, hash o función determinista de la clave | descartar |
| Linaje del target | su cálculo pasa por el evento que define la etiqueta | descartar |
| Producción | no existe en el batch de scoring al momento de inferencia | confirmar antes de aprobar |

Veredicto: `OK` / `requiere confirmación` / `descartado`. Una feature descartada queda en el catálogo
con su motivo, para no volver a probarla.

### 3a. Vía propia: probe y harvest

**Probe** — viabilidad del candidato sobre una partición representativa, con los templates de
[`reference/probe-sql.md`](reference/probe-sql.md): historial de particiones, cobertura y
cardinalidad, distribución. Son chequeos de una sola fuente: athena-lake-explorer en QUICK. Si querés
anticipar la cobertura as-of contra un snapshot, es un join: AGENT. Reportá cobertura %,
cardinalidad, resumen de distribución y veredicto de leakage.

**Harvest** — solo si el probe pasó. Convenciones y template:
[`reference/feature-sql.md`](reference/feature-sql.md). La feature se agrega como columna al bloque de
su fuente, `<ubicación>/features_<fuente>.sql`. Pedile a athena-lake-explorer en AGENT que lo corra y
mida contra los snapshots: filas del bloque vs. filas del universo, duplicados por
`(entidad, fecha_corte)`, cobertura y distribución de la columna nueva.

### 3b. Vía en lote: feature-constructor

Invocá **feature-constructor** con la ruta del `FEATURE_HANDOFF.md` acordado, las referencias del
universo sin su target y `<ubicación>`: en esta etapa corre en modo sin target.
Sus SQL aprobados son bloques de una feature cada uno. Antes de aceptarlos,
verificá vos el contrato de bloque y el veredicto de leakage de cada feature `CONSTRUIDA` o
`REUTILIZADA`; su estado de fabricabilidad no reemplaza tu veredicto.

### Completion criterion

Cada feature de la familia tiene una fila en `FEATURE_CATALOG.md` con su bloque, su veredicto de
leakage y su status; cada bloque aprobado cumple las cuatro propiedades del contrato con la cifra
medida (filas, duplicados, cobertura) en la evidencia de athena-lake-explorer o del constructor.

---

## 4. Auditar — filtrado básico sin target

Cuando el Data Scientist da por cubiertas las familias, el set pasa por el filtrado básico con
**feature-selection**. El modo lo fija la etapa del contexto: en `features` corre sin target. Pasale
el contexto tal cual, los bloques aprobados, el spine del universo (`<entidad>, fecha_corte`, sin la
columna target) y `<ubicación>`. Ese filtrado no mira el target: ni su valor, ni su distribución, ni
su relación con ninguna feature.

feature-selection propone los umbrales de cobertura, varianza casi nula, leakage y redundancia y los
confirma con el Data Scientist. Las sospechas de leakage que levante se resuelven con tu veredicto
estructural de §3. Con lo que devuelve, actualizá el status de cada feature en `FEATURE_CATALOG.md`
(`❌ descartado` con el criterio, el valor y el umbral).

### Completion criterion

Cada feature aprobada en §3 terminó conservada o descartada por el filtrado, con su motivo en el
catálogo, y nada de este paso leyó el target.

---

## 5. Presentar evidencia e interpretación

Terminás presentando al Data Scientist; registrar el resultado y decidir son de MLLC y suyos.

- El set conservado, por familia, con sus bloques.
- Lo descartado y por qué (leakage, fabricabilidad, filtrado).
- Cada salida con una línea de descripción, lista para registrarse como referencia: los bloques,
  `SOURCES.md`, `FEATURE_CATALOG.md`, la evidencia de athena-lake-explorer y el reporte de
  feature-selection. Atribuí cada una a la skill que la produjo (`athena-feature-engineer`,
  `feature-constructor`, `feature-selection`…).
- Tu interpretación: qué cubre el set, qué familias quedaron sin explorar, qué riesgos as-of o de
  cobertura siguen abiertos, qué features quedaron aceptadas como proxy con leakage declarado.

Si la evidencia gana con un reporte legible, pedíselo a **notebook-report** con `<ubicación>`; es
opcional.

---

## SOURCES.md

Lectura as-of de cada fuente, una sección por tabla. Actualizá la sección si ya existe, no la
dupliques. Dos capas: mecánica y semántica.

```markdown
# Sources — <feature set>

## ueno_staging.ueno_payments_service_service_payments

**Mecánica**
- Grano / join keys: `cod_persona` (matchea el grano del universo)
- Partición: `partition_date` diaria — **con historial** (soporta as-of fecha_corte)
- Columna de fecha as-of: `fecha_pago`
- Columnas relevantes: `monto` (string→double), `estado`, `cod_servicio`

**Semántica**
- Evento válido: `estado = 'CONFIRMED'` (los reversados quedan como `REVERSED`)
- Gotcha: hueco de datos 2026-07-01..2026-07-14 — evitá snapshots que dependan de esa ventana
- Confirmado contra: evidencia de `understand` + DESCRIBE (vía athena-lake-explorer)

## dim_persona_fisica

**Mecánica**
- Grano / join keys: `cod_persona`
- Partición: **mono-partición** — solo estado actual, sin historial
- Columna de fecha as-of: ninguna utilizable

**Semántica**
- Riesgo as-of: atributos demográficos reflejan el estado de HOY, no el de `fecha_corte` histórica
  → leakage temporal. Usar solo si el atributo es inmutable (ej. fecha de nacimiento) o declarar el proxy.
```

---

## FEATURE_CATALOG.md

Una fila por feature, incluidas las descartadas. El encabezado fija una vez el criterio as-of del set;
la columna **Bloque** mapea cada feature al SQL que la calcula.

```markdown
# Feature Catalog — <feature set>

**Universo:** <descripción de la referencia del universo>
**Grano:** `<entidad>, fecha_corte` (una fila por snapshot)
**Regla as-of:** solo datos con `fecha ≤ fecha_corte`, agregados sobre `(fecha_corte - W, fecha_corte]`
**Ventanas de lookback:** <ej. 30 / 90 / 180 días>

| Feature | Familia | Bloque | Fuente | Ventana | Cobertura | Cardinalidad | Leakage | Status |
|---------|---------|--------|--------|---------|-----------|--------------|---------|--------|
| trx_monto_mediana_90d | pagos | features_payments.sql | ueno_staging.ueno_payments_service_service_payments | 90d | 87% | continua | as-of OK | ✅ aprobado |
| trx_count_180d | pagos | features_payments.sql | ueno_staging.ueno_payments_service_service_payments | 180d | 91% | conteo | as-of OK | ✅ aprobado |
| dem_edad | demografía | — | dim_persona_fisica | — | 100% | continua | ❌ mono-partición (estado actual) | ❌ descartado |
| cod_referencia | solicitud | — | pr_staging.ap_solicitud | — | 100% | ID único | ❌ identidad | ❌ descartado |
```

Status: `✅ aprobado` / `⚠️ revisar` / `❌ descartado` (con motivo).

---

## Guardrail transversal

- **As-of o nada.** Toda feature se calcula desde los snapshots del universo con `fecha ≤ fecha_corte`;
  nunca sobre una partición suelta ni sobre el estado actual de un `dim_*` mutable sin declarar el
  leakage.
- **Athena solo vía athena-lake-explorer.** Vos decidís qué medir y cómo leerlo; la ejecución, el
  cliente y la configuración son suyos ([`reference/infrastructure.md`](../athena-lake-explorer/reference/infrastructure.md)).
