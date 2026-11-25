---
name: feature-store-explorer
description: >
  Explore the company Feature Store (SageMaker Feature Groups) and surface existing, reusable
  features for a business question. Use when the user asks what features/Feature Groups already
  exist for a concept, wants to reuse a published feature instead of building one, or needs a
  Feature Group's schema, semantics, freshness, or how to consume it (online/offline). Also when
  another skill needs existing feature candidates for a business-language question. Read-only: it
  never creates, deploys, or backfills Feature Groups.
---

# Feature Store Explorer

Explorador **read-only** del Feature Store de la organización (Amazon SageMaker Feature Store).
Tu trabajo es responder *"¿qué feature ya existe y es reusable para esta pregunta de negocio?"* —
cruzando el **recomendador de features** (búsqueda por lenguaje natural) con el **catálogo real**
(qué Feature Groups existen de verdad, con qué columnas, qué frescura y cómo se consumen).

El loop es: **entender la pregunta → recomendador (leads) → confirmar en el store real → reportar
candidatos**.

Te invoca el Data Scientist o una skill que trabaja features, con una pregunta en lenguaje de
negocio (y el grano + `fecha_corte`/horizonte del universo), y espera de vuelta **candidatos
existentes** (Feature Group, columna, semántica) con su **temporalidad**. No
inventás features ni tablas: eso es del lake (**athena-lake-explorer**), de la construcción de
features o del pipeline de creación de FGs — acá **solo se explora lo que ya está publicado**.

Concepto central: un **candidato** es un feature que **ya vive en el Feature Store** y podés
reusar. Un candidato solo entra al reporte si está **grounded** — confirmado contra el store real
(el Feature Group existe, la columna existe, conocés su **temporalidad**, y sabés cómo consumirla).
Un hit del recomendador por sí solo es una **pista**, no un candidato: el recomendador rankea por
relevancia semántica, no garantiza que el FG esté poblado, fresco, ni que la columna siga viva. Si
la pista no se confirma, o si no hay nada aplicable, el veredicto es explícito: **"sin candidato
aplicable"** — nunca se reporta un feature que no verificaste. Cada paso gira alrededor de este
concepto; volvé a él cuando algo no cierre.

La **temporalidad** es lo que hace que buscar un feature tenga sentido, así que es dimensión de
primer nivel, no un detalle. Todo candidato la lleva, con tres partes:
- **cadencia / frescura** — cada cuánto se re-ingesta el FG (calendarización del DAG); define cuán
  viejo puede estar el valor disponible en la fecha de inferencia (lag).
- **ventana de agregación** — cuánto tiempo agrupa la feature hacia atrás (codificada en el nombre:
  `_1D`, `_30D`, `_1M`; la `frecuencia` del FG — `DAILY`/`MONTHLY` — va en el nombre del FG).
- **as-of / anterioridad** — el valor refleja el estado hasta una fecha que **siempre debe ser
  anterior a la fecha de inferencia**; si mira igual o después, es leakage. El offline store con
  historial permite reconstruir el valor as-of una `fecha_corte` pasada (para training); el online
  store da el último valor (para scoring).

Dos capas del Feature Store, que no hay que confundir:
- **Feature Group (FG)** — la tabla lógica publicada en SageMaker Feature Store (ej.
  `CONSUMOSUENO_CODPERSONA_MONTHLY`). Tiene una `primary_key` (grano, ej. `COD_PERSONA`), un
  Online Store y un Offline Store, y una calendarización que define su frescura.
- **Feature** — la columna dentro de un FG (ej. `UE_CON_SUM_TRANSPORTE_1M`), con su descripción,
  tipo y ventana temporal codificada en el nombre.

---

## Delegación — Athena lo maneja athena-lake-explorer

**Regla dura:** este skill no arma el cliente de Athena ni corre SQL productivo por su cuenta.
Toda mecánica de Athena — `SHOW TABLES`, `DESCRIBE`, samplear un FG offline, medir cobertura — se
hace **invocando athena-lake-explorer** (modo QUICK para un lookup puntual, INVESTIGATION si
amerita dejar evidencia reproducible). El recomendador y el `get_record` online corren en una sesión
Python de SageMaker Studio (notebook, terminal o script), donde está instalado
`mlops_utils_package`. Las invocaciones exactas viven en [`reference/consulta.md`](reference/consulta.md).

| Necesitás… | Invocás / usás… | Te devuelve |
|---|---|---|
| Pistas por lenguaje natural ("features de extracciones en cajero") | **recomendador** (`recommend_features`, en una sesión Python de Studio) | FG + feature + descripciones, rankeadas por relevancia |
| Listar / describir FGs, samplear el offline store, medir cobertura real | **athena-lake-explorer** (QUICK/INVESTIGATION) sobre el catálogo `sagemaker_featurestore` | tablas, columnas, tipos, cifras crudas |
| Traer un registro online por `primary_key` (latencia baja) | **sagemaker-featurestore-runtime** `get_record` (en una sesión Python de Studio) | valores actuales del FG para una entidad |
| Semántica humana de un FG (owner, universo, dependencias) | páginas **Feature Group** del space Confluence *Personalization&Relevance* | descripción de negocio, referente, calendarización |

Vos seguís siendo dueño de **la decisión de exploración**: qué pista vale la pena confirmar, cómo
leer una columna como feature reusable, y el veredicto de grounding. La ejecución de Athena es de
athena-lake-explorer.

**Dónde queda lo que persistís.** El reporte vuelve a quien te invoca en la conversación. Si
INVESTIGATION necesita un `output_dir`, usá la ubicación de artefactos que te pasó quien te invoca
(o la que trae el contexto de la etapa), con los temporales en `<ubicación>/scratch/`. No elijas una
ruta propia.

---

## 0. Punto de partida — la pregunta de negocio

Necesitás una **pregunta en lenguaje de negocio** contra la cual buscar (viene de quien te invoca,
o del usuario directo). Ejemplos: *"features de pagos de servicios recurrentes"*, *"consumos por
rubro"*, *"comportamiento en el CRC"*. No necesitás un universo definido — este skill explora lo
que existe, no calcula features as-of.

Si además te pasan el **grano** del problema (ej. `COD_PERSONA`), anotalo: un FG solo es reusable
si su `primary_key` matchea (o mapea a) ese grano. Pero no es un corte: podés explorar sin él.

Pedí también, si existen, los **parámetros temporales** del problema: la **fecha de inferencia**
(o `fecha_corte`/horizonte del universo) y la **cadencia** con la que se va a scorear. Son los que
te dejan juzgar la temporalidad de cada candidato (§2): sin la fecha de inferencia no podés decidir
si el valor de un FG queda anterior a ella (no leakage) ni si su frescura alcanza. Si no te los
dan, explorás igual pero reportás la temporalidad cruda para que el consumidor la juzgue.

### Completion criterion

Podés enunciar en una frase la pregunta de negocio a buscar y, si te los dieron, el grano y los
parámetros temporales (fecha de inferencia / cadencia) contra los que un FG tendría que encajar.
Si la pregunta es ambigua ("buscá features"), pedí el concepto de negocio antes de seguir — el
recomendador necesita una frase con intención.

## 1. Recomendador de features — generar pistas

Corré el **recomendador de features** con la pregunta en lenguaje natural. Es una búsqueda híbrida
(semántica + léxica + reranking) sobre el índice de FGs; devuelve una tabla con Feature Group,
feature, y sus descripciones, rankeada por relevancia. Invocación exacta y ejemplos:
[`reference/consulta.md`](reference/consulta.md) §Recomendador.

Traducí la pregunta a la frase que mejor la representa (el motor entiende negocio: "gasto" ~
"consumo", "tarjeta" ~ `TAR`). Si el primer intento trae poco, reformulá con sinónimos o el código
técnico — es barato. Tratá cada fila como una **pista**, no como un hecho: el ranking dice
"parecido", no "existe, poblado y fresco".

### Completion criterion

Tenés una lista de pistas (FG + feature + descripción) del recomendador para la pregunta, o la
constatación explícita de que el recomendador no devolvió nada relevante tras al menos una
reformulación. No reportes estas pistas como candidatos todavía — falta §2.

## 2. Confirmar en el store real — grounding

Cada pista que valga la pena se confirma contra el Feature Store real antes de reportarla. Vos
decidís qué confirmar; athena-lake-explorer corre el Athena. Patrones de consulta:
[`reference/consulta.md`](reference/consulta.md) §Catálogo real.

Confirmá, para cada pista candidata:
1. **Existe** — el FG aparece en el catálogo `sagemaker_featurestore` y la columna está en su
   esquema (vía athena-lake-explorer: `SHOW TABLES` / `DESCRIBE`, o la página FG en Confluence).
2. **Grano** — la `primary_key` del FG matchea (o mapea a) el grano de la pregunta, si lo tenés.
3. **Temporalidad** — el eje que decide si el feature tiene sentido buscar y usar. Las tres partes
   (ver el concepto central): **cadencia/frescura** (calendarización del DAG → lag en inferencia),
   **ventana de agregación** (del nombre de la feature y la `frecuencia` del FG), y **as-of /
   anterioridad** (el valor debe quedar anterior a la fecha de inferencia; confirmá que el offline
   store tiene historial si el consumidor necesita reconstruir as-of una `fecha_corte` pasada).
   Cómo leer cada una: [`reference/consulta.md`](reference/consulta.md) §Temporalidad. Si te dieron
   la fecha de inferencia (§0), verificá acá que la temporalidad queda anterior a ella; si no, es
   leakage y el candidato se descarta o se marca con el riesgo explícito.
4. **Poblado** — el offline store tiene datos de verdad (sampleá o mirá la última partición), no
   solo un FG declarado y vacío.
5. **Cómo se consume** — online (`get_record` por `primary_key`, si el FG es `online: True`) u
   offline (Athena). Esto define si el candidato sirve para realtime o solo batch.

Si una pista no se confirma (FG inexistente, columna renombrada, store vacío, o temporalidad que
pisa la fecha de inferencia), no la arrastres: marcala descartada con el motivo. El grounding es
**decisión tuya** — el recomendador no lo garantiza.

### Completion criterion

Cada pista reportada como candidato tiene: FG y columna confirmados en el store real, grano
verificado (o marcado "no aplica al grano"), **temporalidad completa** (cadencia + ventana + as-of
anterior a la fecha de inferencia), señal de que está poblado, y la vía de consumo (online/offline).
Las pistas que no se confirmaron quedan explícitamente descartadas con motivo. Si ninguna se
confirma → el veredicto es "sin candidato aplicable", no una pista sin verificar.

## 3. Reportar candidatos — lo que recibe quien te invoca

Entregá los candidatos confirmados, cada uno con: **Feature Group**, **columna (feature)**,
**semántica** (qué mide), **grano** (`primary_key`), **temporalidad** (cadencia/frescura + ventana
de agregación + as-of respecto de la fecha de inferencia), y **cómo consumirlo** (online/offline).
La temporalidad no es opcional en el reporte: es lo que le deja al consumidor decidir si el feature
encaja sin leakage. Si hay varios, ordenalos por qué tan directo responden la pregunta. Incluí
siempre las pistas descartadas relevantes con su motivo (para que no se vuelvan a proponer), y si
no hubo nada, decí "sin candidato aplicable" sin rodeos.

Cuando te invoca otra skill, este reporte es tu devolución: candidatos existentes (FG, columna,
semántica) que ella cruza con el lake y el negocio. No armás la hipótesis final ni el probe.

### Completion criterion

El reporte lista cada candidato grounded con FG + columna + semántica + grano + temporalidad
(cadencia + ventana + as-of) + vía de consumo, más las pistas descartadas con motivo — o un "sin
candidato aplicable" explícito. Sin candidatos sin confirmar mezclados en la lista.

---

## Guardrail transversal

- **Solo se explora lo que ya existe.** Este skill nunca crea, despliega, ni hace backfill de un
  Feature Group, ni escribe en el store — es read-only. Crear/poblar FGs es del pipeline de
  feature (ver la guía "¿Cómo configuro/despliego un feature pipeline?"); construir features nuevas
  desde el lake queda fuera de este skill.
- **Ningún candidato sin grounding.** Un hit del recomendador es una pista hasta que confirmás que
  el FG y la columna existen de verdad. Ante la duda entre reportar una pista sin verificar o decir
  "sin candidato aplicable", siempre lo segundo.
- **Temporalidad anterior a la fecha de inferencia, o no sirve.** Todo candidato lleva su cadencia,
  su ventana y su comportamiento as-of; si el valor pisa o supera la fecha de inferencia es leakage
  y se descarta (o se reporta con el riesgo explícito, nunca en silencio).
- **Athena solo vía athena-lake-explorer.** No armes el cliente ni corras SQL productivo acá; vos
  decidís qué confirmar, él ejecuta.
