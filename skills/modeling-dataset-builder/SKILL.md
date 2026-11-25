---
name: modeling-dataset-builder
description: >
  Assemble a universe and feature blocks into the modeling matrix and export it ready to train and
  validate. Use when the user wants to join the universe with feature blocks into a training dataset,
  sample or downsample the training set, export a train/val (or scoring) matrix, or keep the
  extraction as one reproducible recipe that inference reuses. Works with any feature block that meets
  the block contract, whichever skill produced it.
---

# Modeling Dataset Builder

Copiloto del armado del dataset: toma un universo y unos bloques de features que ya existen y los
ensambla en la **matriz** de modelado, la exporta, y deja la lógica de ensamblado como una **receta**
reproducible. El output es un artefacto de pipeline, no un dataset descartable.

El loop es: **leer → ensamblar → samplear → correr a escala → exportar → gate**.

Concepto central: una **receta** es la unión parametrizada del **spine** del universo
(`<entidad>, fecha_corte` + target) con cada bloque de features, as-of `fecha_corte`, que produce la
**matriz** `X + target`. Train, validación y scoring son **la misma receta** con distinto spine —
nunca tres lógicas paralelas. Esa igualdad es **parity**: la lógica exacta que construyó las filas de
entrenamiento reconstruye las filas de scoring en inferencia, así que la extracción se hereda en vez
de reimplementarse (y no hay train/serving skew). Cada paso gira alrededor de este concepto — volvé a
él cuando algo no cierre.

**Ubicación de lo que escribís.** Todo lo que produce esta skill va en la ubicación de artefactos del
contexto, que llamamos `<ubicación>`; los temporales van en `<ubicación>/scratch/`. Los exports van en
`<ubicación>/exports/<split>/`. Pasá esa misma ubicación a las skills que invoques. No elijas una ruta
propia ni preguntes dónde guardar.

Los pasos donde hay una decisión de diseño (§2 sampling, §4 formato) son un **interrogatorio**, no un
formulario: preguntá una pieza a la vez, en orden, y confirmá cada respuesta antes de seguir. Nunca
completes una pieza con un supuesto "razonable" tuyo; si el usuario responde vago, traducilo a una
propuesta concreta y devolvésela para confirmar.

Toda consulta que no sea el loop del script (conteos, sumas de target, cobertura) pasa por
**data-explorer**: pedile QUICK para una comprobación cerrada, con la pregunta, el SQL y el
alcance read-only.

---

## 0. Punto de partida — tomá universo y bloques del contexto

La matriz no tiene sentido sin el grano, el target y los bloques que ya existen. Tomá del contexto
(las referencias de las etapas previas: cada una trae `location`, `description` y, si hay, `role`):

1. **Universo** — los SQL de universo (train, validación, predicción), su grano
   (`<entidad>, fecha_corte`), su target, la lista de snapshots y la estrategia de validación. Identificá
   cada archivo por su descripción y rol en la referencia, no por su nombre.
2. **Fuente de verdad del target** — si el target es multi-label o tiene un catálogo (un mapa de ids a
   columnas), ese mapa manda sobre el SQL. Localizalo: el §1 des-hardcodea contra él.
3. **Bloques de features** — cada bloque que el contexto referencia. Entra cualquier bloque que cumpla
   el contrato de abajo, sin importar qué skill lo produjo ni cuántas columnas traiga.
4. **Escala real** — el conteo de filas por split (de la evidencia del universo, o con un `COUNT`).
   Decide si §3 necesita el loop por snapshot y dimensiona el costo.

Lo que el contexto no trae, pedíselo a MLLC (el resultado completo de la etapa que lo produjo) o al
Data Scientist; no lo busques en el proyecto.

### Contrato de bloque

Un bloque es ensamblable por su forma, no por su nombre: **parte del universo y preserva sus filas,
devuelve la entidad, la fecha de corte y sus features, no duplica claves y respeta el as-of.** Antes de
aceptar un bloque, verificalo contra esas cuatro propiedades leyendo su SQL y, si hace falta,
corriéndolo sobre un snapshot:

| Propiedad | Se verifica |
|---|---|
| Parte del universo | arranca del spine (`{{ universo }}` o el CTE `universo`), no de una tabla propia |
| Preserva filas y no duplica claves | una fila por `(entidad, fecha_corte)`; `count(bloque) == count(universo)` |
| Devuelve la clave y sus features | `entidad`, `fecha_corte` y columnas de feature con nombre propio, sin colisiones entre bloques |
| Respeta el as-of | nada posterior a `fecha_corte` entra al cálculo |

Un bloque que no cumple no se tuerce en la receta con un join especial: se devuelve a quien lo
produce, con la propiedad que falla. Qué bloques y features entran lo confirma el Data Scientist (es
una decisión material): proponé la lista y esperá su confirmación.

Si la evidencia dice que las features se validaron **solo con muestra** (caso común), es un pendiente
que cierra §3, no un bloqueo para arrancar.

### Completion criterion

Podés nombrar, con su `location` real y sin preguntar por rutas: el grano y la columna `fecha_corte`,
los SQL de universo por split, la fuente de verdad de las columnas de target, los bloques confirmados
(cada uno verificado contra el contrato) y el conteo de filas por split. Si falta el universo o no hay
bloques que cumplan el contrato, no hay matriz que armar todavía: pedí a MLLC o al Data Scientist lo
que falta, sin adivinar.

## 1. Ensamblar — la receta parametrizada

Producís **una** receta que une el spine del universo con cada bloque por el grano, as-of
`fecha_corte`, y emite `<entidad>, fecha_corte, <target...>, <features...>`. El spine es un parámetro
(`{{ universo }}`): train, val y scoring corren la misma receta cambiando solo qué SQL de universo la
alimenta. Cargá [reference/assembly.md](reference/assembly.md) para el contrato de join, el
des-hardcodeo y la poda por fecha antes de escribir SQL.

Tres cosas que la receta hace bien de entrada:

- **Des-hardcodear contra la fuente de verdad.** Las columnas de target se generan desde el mapa
  (§0.2), no se tipean a mano en varios lugares; las fechas de snapshot y los bordes de fecha se
  derivan del universo, no son literales repetidos. Ver reference.
- **Un bloque, un CTE, unidos por el grano.** La receta une los bloques por `(entidad, fecha_corte)` sin
  explotar filas ni perder el conteo del universo.
- **Acotar el historial por `fecha_corte`.** Correr la receta por snapshot escanea historial completo N
  veces si no se acota — la receta lleva el borde superior atado a `fecha_corte`. Ver reference.

Antes de consultar a escala, corré el script con `--dry-run`: renderiza y valida (solo lectura) la query de
cada snapshot sin consultar nada (ver §3 para el comando).

### Completion criterion

La receta une spine + todos los bloques confirmados por el grano, las columnas de target salen del
mapa (no tipeadas a mano), el `--dry-run` la renderiza para todos los snapshots, y **una** corrida de
un solo snapshot devuelve exactamente las filas de ese snapshot del universo (mismo conteo, sin
duplicados de grano).

## 2. Sampling — interrogá, no improvises

Cuántas filas van a la matriz es una decisión de diseño con trampas propias en el caso temporal,
multi-label y desbalanceado. Cargá [reference/sampling.md](reference/sampling.md) para la taxonomía y
las trampas antes de proponer nada. Interrogá, en orden:

1. **¿Mantenemos todas las filas o downsampleamos?** — ligalo a la escala real (§0.4) y a lo que
   aguanta el modelado, no a un default. "Todas" es una respuesta válida y frecuente.
2. **Si downsampleás, ¿con qué criterio?** — traé la propuesta concreta desde la taxonomía (por
   snapshot, por segmento, sobre filas puras-negativas), advirtiendo la trampa multi-label si aplica.
3. **Seed y reproducibilidad** — todo sampling lleva seed fija y queda en la receta, para que la
   matriz se regenere idéntica.

Validación y scoring **nunca** se downsamplean — el sampling es solo del train. Confirmalo.

### Completion criterion

La estrategia está confirmada por el usuario (aunque sea "mantener todo"), con seed fija si hay
sampling, escrita en la receta y en el contrato del dataset (§5). Val/scoring quedan sin samplear.

## 3. Correr a escala — el loop por snapshot

Una fuente grande puede no resolver todos los snapshots de un train en una sola consulta: corré **una
query por `fecha_corte`** y concatená. `scripts/export_matrix.py` hace este loop genérico y usa el
cliente de **data-explorer** provisionado junto a esta skill (si está en otra carpeta,
`--data-explorer-dir` o `DATA_EXPLORER_DIR`), con su misma configuración. Antes de la primera corrida
cumplí el preflight de data-explorer (`query_cli.py --show-context`). `SKILL_DIR` es la carpeta instalada de esta skill:

```bash
python "$SKILL_DIR/scripts/export_matrix.py" --recipe <receta.sql> --dates-from <universo.sql> \
    --param <k=v> --dry-run                      # solo renderiza y valida; no consulta ni escribe
python "$SKILL_DIR/scripts/export_matrix.py" --recipe <receta.sql> --dates-from <universo.sql> \
    --param <k=v> --out <ubicación>/exports/<split>
```

Ver [reference/assembly.md](reference/assembly.md) para fechas a mano, `--skip-existing` y el resto de
los flags. A escala real:

- **Reconfirmá cobertura y distribuciones == muestra.** Si las features se validaron con muestra, este
  es el momento de correrlas contra las filas reales y verificar que la cobertura y las distribuciones
  no se disparan (NaN inesperados, cardinalidades raras). Cierra ese pendiente — no lo dejes para el
  modelado.
- **Costo consciente.** Cada snapshot escanea historial as-of; con la poda de §1 el escaneo se acota.
  Reportá GB escaneados si el runner los expone.

### Completion criterion

Todos los snapshots de cada split corrieron y se concatenaron, y la cobertura/distribución a escala
real coincide con la validación de muestra (sin explosión de NaN ni cardinalidades inesperadas). Si algo
se dispara, es un hallazgo sobre los bloques, no un dato para tapar.

## 4. Exportar — el contrato del dataset

Cargá [reference/integrity-and-export.md](reference/integrity-and-export.md) para la decisión de
formato y sus tradeoffs. Interrogá el formato (typed vs texto) ligándolo a los tipos reales de la
matriz — ids categóricos string, montos double, targets int — y a cómo la levanta el modelado. Exportá
un artefacto por split (train/val) + la matriz de scoring si está en alcance (decidido con el usuario),
preservando los dtypes, en `<ubicación>/exports/<split>/`.

### Completion criterion

Train y val (+ scoring si aplica) exportados con los dtypes preservados bajo `<ubicación>/exports/`, y
el snippet para levantarlos anotado en el contrato del dataset (§5).

## 5. Gate de integridad y contrato

Chequeo obligatorio contra el output real, uno por uno (detalle y skeletons en
[reference/integrity-and-export.md](reference/integrity-and-export.md)):

| Chequeo | Qué verifica |
|---|---|
| Sin duplicados de grano | 0 filas duplicadas `(entidad, fecha_corte)` por split |
| Conteo preservado | `count(matriz) == count(universo)` por split — el join no perdió ni multiplicó filas |
| Target preservado | las sumas de cada columna de target == las del universo (el join no alteró el label) |
| Sin overlap temporal | ningún `fecha_corte` de val aparece en train |
| Auditoría de NaN | los NaN son solo los esperados (features sin dato as-of), no columnas rotas |
| Esquema idéntico | mismas columnas y mismo orden en train, val y scoring — parity de columnas |

Si un chequeo falla, la matriz no está lista: corregí y repetí. Un chequeo sin veredicto es un chequeo
que no corrió.

Con el gate corrido, escribí `<ubicación>/DATASET_CONTRACT.md`: columnas y dtypes, filas por split,
ubicación de cada export y snippet para levantarlo, estrategia de sampling + seed, los veredictos del
gate, y la **nota de parity** — que la receta es la metodología de extracción que inferencia reutiliza,
no reimplementa. Es un artefacto de salida, no una bitácora: las decisiones las registra MLLC.

### Completion criterion

Los 6 chequeos corrieron contra el output real con veredicto explícito, los que fallaron se corrigieron
(no se documentaron como pendientes), y `DATASET_CONTRACT.md` describe el contrato completo, incluida
la nota de parity.

## 6. Entregar

Presentá al usuario, con tu interpretación: las ubicaciones de los exports por split, la receta, el
contrato del dataset y los veredictos del gate. Para cada archivo o carpeta de salida dá una
descripción de una línea, para que MLLC los registre como referencias. Registrar el resultado y decidir
qué sigue son de MLLC y del Data Scientist.

---

## Guardrail transversal

**Parity o nada.** La matriz de scoring se arma con la **misma** receta que train/val, cambiando solo
el spine (el universo de predicción) — nunca copiando la receta de train y sacándole el target a mano.
Una matriz de scoring con features calculadas distinto a las de train invalida el modelo en producción
en silencio. Ante la duda, volvé al concepto central.
