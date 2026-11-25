# Assembly — el contrato de la receta

Cargá este archivo cuando vayas a escribir la receta (§1) o correrla a escala (§3). Cubre el join
spine + bloques, el des-hardcodeo contra la fuente de verdad, la poda de particiones, y el loop por
snapshot. La receta y el generador que la emite van en la ubicación de artefactos del contexto.

Infra Athena (setup de notebook, `query` / `query_from_file`, schema cache, CLI): reutilizá
[reference/infrastructure.md de athena-lake-explorer](../../athena-lake-explorer/reference/infrastructure.md) —
no la dupliques.

---

## El join: spine + bloques por el grano

El **spine** es el SQL de universo del split (train, validación o predicción): una fila por
`(entidad, fecha_corte)`, ya con el target (o sin él, en scoring). Cada bloque de features cumple el
contrato de bloque (SKILL §0): arranca de ese mismo spine (recibe `{{ universo }}`) y devuelve
`(entidad, fecha_corte, <features...>)`. La receta los une por el grano:

```sql
WITH universo AS (
    {{ universo }}                       -- spine: train / val / scoring, el mismo SQL param
),
feat_payments AS (
    -- el cuerpo del bloque de pagos, referenciando el mismo CTE `universo` de arriba
    ...
)
-- ... un CTE por bloque de feature aprobado
SELECT
    u.entidad,
    u.fecha_corte,
    u.<target...>,                        -- viene del spine
    fp.<features...>                      -- viene de cada bloque
FROM universo u
LEFT JOIN feat_payments fp
    ON fp.entidad = u.entidad AND fp.fecha_corte = u.fecha_corte
-- LEFT JOIN <otro_bloque> ... por el mismo grano
```

Reglas del join:

- **`LEFT JOIN` desde el spine**, nunca `INNER` — el universo manda la población; una feature sin
  dato as-of deja `NULL` (convención de no-imputación), no borra la fila.
- **El conteo se preserva.** Después del join, `count(matriz) == count(universo)` por split. Si sube,
  algún bloque tiene más de una fila por grano (bug del bloque, no de la receta); si baja, colaste un
  `INNER JOIN`.
- **El grano es sagrado.** Todos los bloques comparten exactamente `(entidad, fecha_corte)`. Si un
  bloque usa otra clave, devolvelo a quien lo produce con la propiedad del contrato que falla; no lo
  tuerzas con un join raro acá.

---

## Des-hardcodear contra la fuente de verdad

El olor típico al entrar acá: las columnas de target tipeadas a mano en varios lugares (el pivot del
universo, el `NOT IN` de "otros", el SELECT final). Eso se rompe apenas cambia un id. La fuente de
verdad es el mapa de targets (por ejemplo un CSV de ids de servicio); generá el SQL desde él.

Patrón (un generador chico en Python que emite la receta, corrido una vez y versionado):

```python
import csv
from pathlib import Path

ids = [r["service_id"] for r in csv.DictReader(open("<mapa_de_targets>.csv"))]

# pivot de target, una línea por id — nada tipeado a mano
pivot = ",\n".join(
    f"    MAX(CASE WHEN t.service_id = '{i}' THEN 1 ELSE 0 END) AS target_id_{i}"
    for i in ids
)
otros = "', '".join(ids)
pivot += (
    f",\n    MAX(CASE WHEN t.service_id IS NOT NULL "
    f"AND t.service_id NOT IN ('{otros}') THEN 1 ELSE 0 END) AS target_otros"
)
```

Lo mismo con las fechas: la lista de snapshots y los bordes de partición se derivan del universo, no
se repiten como literales. Si el universo ya define el array de `fecha_corte`, leelo de ahí; el runner
(abajo) los parsea del propio SQL.

Regla: **un id/fecha vive en un solo lugar**. Si tenés que cambiarlo en dos archivos, está mal
factorizado.

---

## Poda de particiones — costo del loop por snapshot

Correr la receta por snapshot (§3) escanea el historial de pagos una vez por `fecha_corte`. Si el
`WHERE` de partición no tiene borde superior, cada corrida escanea **todo** el historial — con 27
snapshots son 27 escaneos completos.

Atá el borde superior a `fecha_corte`: una feature as-of nunca mira más allá del corte, así que no
hace falta escanear particiones posteriores.

```sql
-- en el CTE de pagos de cada bloque / receta:
WHERE partition_date >= '<piloto>'              -- borde inferior: inicio del historial
  AND partition_date <= DATE '{{ fecha_corte }}' -- borde superior: nunca after del corte (as-of)
  AND status = 'CONFIRMED'
```

El borde inferior puede acotarse más si la feature más larga usa una ventana fija (ej. 90d): no hace
falta escanear años de historial para un `count_90d`. Pero features de "historial completo" (últimos
N pagos, top-N servicios) sí necesitan todo el historial as-of — ahí el borde inferior es el inicio
del piloto. Decidilo por bloque, no global.

---

## El loop por snapshot — `scripts/export_matrix.py`

Athena falla con `resource exhausted` si le pedís todos los snapshots de un train grande de una. El
runner corre **una query por `fecha_corte`**, inyectando la fecha como param Jinja, y concatena.

```bash
# SKILL_DIR: la carpeta instalada de esta skill.

# parsea las fechas del array UNNEST del propio SQL del universo:
python "$SKILL_DIR/scripts/export_matrix.py" \
    --recipe <receta_train>.sql \
    --dates-from <universo_train>.sql \
    --out <ubicación>/exports/train \
    --format parquet

# o pasá las fechas a mano (val/scoring):
python "$SKILL_DIR/scripts/export_matrix.py" \
    --recipe <receta_val>.sql \
    --dates 2026-06-01,2026-06-08,2026-06-15,2026-06-22 \
    --out <ubicación>/exports/val \
    --format parquet

# ver las queries sin consultar Athena ni escribir (renderiza y valida solo lectura):
python "$SKILL_DIR/scripts/export_matrix.py" --recipe <receta_train>.sql \
    --dates-from <universo_train>.sql --dry-run
```

El runner escribe un archivo por snapshot (`part_<fecha>.parquet`) bajo `--out/` — un dataset
particionado que el modelado levanta con `pd.read_parquet("<ubicación>/exports/train/")` de una. Ver
el `--help` del script para todos los flags (`--param`, `--project-name`, `--format csv`,
`--skip-existing`).

**Cliente Athena.** El script carga el cliente de **athena-lake-explorer**, la skill hermana en la
carpeta de skills provisionada. Si vive en otra carpeta, indicala con `--athena-skill-dir` o con la
variable `ATHENA_LAKE_EXPLORER_DIR`. Si no la encuentra, termina con un error que lo dice.

**La receta lleva `{{ fecha_corte }}` como param del spine**, igual que el universo de predicción ya
lo tiene para scoring. El runner es agnóstico al proyecto: recibe cualquier receta con ese param.
