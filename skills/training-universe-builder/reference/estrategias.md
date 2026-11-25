# Estrategias de validación temporal — skeletons SQL

Cargá este archivo después de elegir la rama en el §3 de [SKILL.md](../SKILL.md). Cada skeleton
asume: tabla fuente `<schema>.<tabla_evento>` con el evento target, y una tabla o query de
elegibilidad `<schema>.<tabla_poblacion>` con el grano de la entidad y su fecha de alta/actividad.

Todas las fechas van parametrizadas con Jinja (`{{ variable }}`) — nunca hardcodeadas. Todas
usan `fecha_corte` y `horizonte_dias` como nombres de parámetro estándar.

---

## Snapshotting — el patrón base

Todo skeleton de abajo compone dos CTEs sobre este patrón:

```sql
WITH elegibles AS (
	SELECT <id_entidad>
	FROM <schema>.<tabla_poblacion>
	WHERE fecha_alta <= DATE('{{ fecha_corte }}')
	  -- + cualquier otro filtro de elegibilidad que valga IGUAL en train/val/predicción
),
target AS (
	SELECT
		<id_entidad>,
		MAX(CASE WHEN <condicion_evento> THEN 1 ELSE 0 END) AS target  -- binario; ajustar agregación si es continuo/conteo
	FROM <schema>.<tabla_evento>
	WHERE fecha_evento > DATE('{{ fecha_corte }}')
	  AND fecha_evento <= DATE_ADD('day', {{ horizonte_dias }}, DATE('{{ fecha_corte }}'))
	GROUP BY <id_entidad>
)
SELECT
	e.<id_entidad>,
	DATE('{{ fecha_corte }}') AS fecha_corte,
	COALESCE(t.target, 0) AS target
FROM elegibles e
LEFT JOIN target t ON t.<id_entidad> = e.<id_entidad>
```

`fecha_alta` (o el filtro de elegibilidad completo) debe medirse **con datos ≤ fecha_corte** —
si la tabla de población no tiene una columna "as of", filtrala en la fuente por fecha, no
tomes el estado actual.

---

## Holdout temporal simple

Un corte train (viejo) + un corte val (nuevo), sin overlap de horizonte.

```sql
-- universo_entrenamiento.sql: fecha_corte = {{ fecha_corte_train }}
-- universo_validacion.sql:    fecha_corte = {{ fecha_corte_val }}
```

Restricción: `{{ fecha_corte_train }} + {{ horizonte_dias }} <= {{ fecha_corte_val }}`. Ejecutá
el patrón base dos veces (dos archivos o un `UNION ALL` con columna `split`), una por cada
fecha_corte.

---

## Expanding window

Cada fold agrega el fold anterior al train; val es siempre la ventana inmediatamente siguiente.
El train **crece**, nunca se descarta historia.

```sql
-- fold 1: train = [{{ fecha_corte_0 }}]                         → val = [{{ fecha_corte_1 }}]
-- fold 2: train = [{{ fecha_corte_0 }}, {{ fecha_corte_1 }}]     → val = [{{ fecha_corte_2 }}]
-- fold N: train = [{{ fecha_corte_0 }} .. {{ fecha_corte_N-1 }}] → val = [{{ fecha_corte_N }}]
```

Implementación: una lista de `fecha_corte` en Python/notebook, un loop que llama
`query_from_file()` por cada fecha_corte con el patrón base, y `pd.concat` etiquetando cada
resultado con su `fold` antes de escribir `universo_entrenamiento.sql` — no repitas el SQL N
veces a mano, generá la lista de fechas y parametrizá.

---

## Sliding window

Train = ventana fija de `W` snapshots que se desliza hacia adelante; val es la ventana
inmediatamente después. A diferencia de expanding, el train **no** acumula — snapshots viejos
salen de la ventana.

```sql
-- fold k: train = [fecha_corte_k .. fecha_corte_k+W-1] → val = [fecha_corte_k+W]
```

Elegí `W` (ancho de ventana) explícitamente con el usuario — no lo fijes en 1 "por default"; un
`W` chico reacciona más rápido a drift, uno grande reduce varianza del modelo.

---

## Backtesting / walk-forward

Generaliza expanding o sliding a **múltiples** folds train→val corridos hacia adelante en el
tiempo, para reportar una distribución de métricas de validación en vez de un solo número.

```python
# pseudo-loop en notebook, no query única
fechas_corte = [...]  # lista ordenada, granularidad decidida en §2
resultados = []
for fecha_val in fechas_corte[W:]:
	train_dates = <expanding: fechas_corte[:idx(fecha_val)]> | <sliding: fechas_corte[idx(fecha_val)-W:idx(fecha_val)]>
	df_train = pd.concat([query_from_file("universo_fold.sql", fecha_corte=f, horizonte_dias=H) for f in train_dates])
	df_val = query_from_file("universo_fold.sql", fecha_corte=fecha_val, horizonte_dias=H)
	resultados.append({"fecha_val": fecha_val, **entrenar_y_evaluar(df_train, df_val)})
```

Reportá el veredicto de integridad (§5 de SKILL.md) sobre **cada** fold, no solo el último —
un fold-leak suele aparecer solo en folds intermedios.

---

## Universo de predicción (scoring)

Un solo snapshot, sin CTE `target`, con `fecha_corte = {{ fecha_corte_scoring }}` (típicamente
"hoy" o la fecha de corrida del pipeline). Repetí exactamente el mismo CTE `elegibles` que usó
train/val — cualquier diferencia de filtro entre entrenamiento y scoring es un universo inválido.
