# Export e integridad

Cargá este archivo en §4 (formato) y §5 (gate). El export decide en qué forma sobrevive la matriz;
el gate decide si la matriz es correcta antes de dejarla salir.

---

## Decisión de formato

Interrogá el formato ligándolo a los tipos reales de la matriz y a cómo la levanta el modelado:

| Formato | Preserva dtypes | Cuándo |
|---|---|---|
| **Parquet** (recomendado) | sí — categóricos string, double, int se leen tal cual | default; particionable por `fecha_corte`, columnar (el modelado lee solo las columnas que usa), comprime bien |
| **CSV.gz** | no — todo vuelve string, hay que re-castear al leer | solo si un consumidor lo exige (ingesta legada, inspección manual) |

Por qué importa acá y no es un detalle: la matriz tiene columnas categóricas string
(`trx_ultimo_service_id_*`, `trx_top_service_id_*`), montos double y targets int. En CSV, un
`service_id` como `'0454'` o un target `1` vuelven string y el modelo los trata mal salvo que
re-castees a mano — un `.astype()` olvidado es un bug silencioso. Parquet elimina esa clase de bug.

Convención: un artefacto por split bajo `<ubicación>/exports/`. Con el runner por snapshot
(assembly.md), cada split es un **directorio** de `part_<fecha>.parquet` que se levanta de una:

```python
import pandas as pd
train = pd.read_parquet("<ubicación>/exports/train/")   # concatena todos los part_*.parquet
val   = pd.read_parquet("<ubicación>/exports/val/")
```

Si el consumidor necesita un solo archivo, consolidá al final; pero el dataset particionado es más
barato de regenerar (re-corrés solo el snapshot que falló) y de leer por fold.

---

## El gate de integridad — skeletons

Cada chequeo corre contra el **output real** (la matriz exportada o el resultado de la receta), no en
abstracto. Un chequeo sin veredicto es un chequeo que no corrió.

**Sin duplicados de grano** — 0 filas repetidas `(entidad, fecha_corte)`:

```python
dup = df.duplicated(subset=["entidad", "fecha_corte"]).sum()
assert dup == 0, f"{dup} duplicados de grano"
```

**Conteo preservado** — el join no perdió ni multiplicó filas. Contá el universo (spine solo) y la
matriz para el mismo split y compará:

```python
# n_universo: COUNT(*) del el SQL del universo del split ; n_matriz: filas exportadas
assert len(df) == n_universo, f"matriz={len(df)} vs universo={n_universo}"
```

Si sube, un bloque de feature devuelve más de una fila por grano (bug del bloque). Si baja, se coló
un `INNER JOIN` en la receta.

**Target preservado** — las sumas de cada columna de target igualan las del universo (el join no tocó
el label):

```python
target_cols = [c for c in df.columns if c.startswith("target")]
sumas_matriz = df[target_cols].sum()
# comparar contra las mismas sumas corridas sobre el SQL del universo del split
```

**Sin overlap temporal** — ningún `fecha_corte` de val aparece en train:

```python
assert set(val["fecha_corte"]).isdisjoint(set(train["fecha_corte"]))
```

**Auditoría de NaN** — los NaN son solo los esperados (features sin dato as-of para esa entidad), no
columnas rotas. Mirá el % de NaN por columna y contrastalo con la cobertura que traen los bloques como evidencia (o,
si no la traen, con la que mediste en la corrida de muestra): una feature con 50% de cobertura debe
tener ~50% NaN; una con 100% de cobertura y 40% NaN es una columna rota, no un dato faltante legítimo.

```python
nan_pct = df.isna().mean().sort_values(ascending=False)
print(nan_pct.head(30))   # contrastar con la cobertura esperada de los bloques
```

**Esquema idéntico (parity de columnas)** — train, val y scoring tienen las mismas columnas de
feature en el mismo orden. Scoring no tiene target; el resto debe coincidir exacto:

```python
feat_train = [c for c in train.columns if not c.startswith("target")]
feat_score = [c for c in scoring.columns if not c.startswith("target")]
assert feat_train == feat_score, "las features de scoring no matchean train — train/serving skew"
```

Este último es el chequeo que protege deployment: si las columnas de scoring no son idénticas a las
de train, el modelo recibe en producción algo distinto a lo que vio entrenando, y falla en silencio.
