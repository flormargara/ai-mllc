# Probe SQL templates

Cargá este archivo cuando estés midiendo viabilidad de un candidato: historial de particiones,
cobertura, cardinalidad o distribución. Reemplazá `<schema>`, `<tabla>`, `<col>`.

Estos son los templates que le **pasás a athena-lake-explorer para que los corra**: en QUICK los de
una sola fuente, en AGENT el de cobertura as-of (une el universo con la fuente). Vos elegís qué medir
y leés el resultado *como feature engineer*; la ejecución y la configuración son de
athena-lake-explorer (ver su [`reference/infrastructure.md`](../../athena-lake-explorer/reference/infrastructure.md)).

El probe mide viabilidad rápido sobre una partición representativa (la más reciente). La cobertura
**definitiva** se re-mide en harvest contra los snapshots del universo; acá solo decidís si el
candidato vale la pena y si es viable *as-of `fecha_corte`*.

---

## 0. Historial de particiones — ¿la fuente soporta as-of?

Primero de todo: sin historial no hay feature as-of (ver el veredicto de leakage en el SKILL).
Chequealo antes de medir cobertura.

```sql
SELECT
	COUNT(DISTINCT partition_date) AS n_particiones,
	MIN(partition_date)            AS desde,
	MAX(partition_date)            AS hasta
FROM <schema>.<tabla>
```

| Señal | Lectura |
|---|---|
| `n_particiones` = 1 | Mono-partición (`dim_*`): sólo estado actual → feature as-of inviable salvo atributo inmutable. Marcá el riesgo |
| Rango `[desde, hasta]` no cubre los `fecha_corte` del universo | La feature no existe as-of para esos snapshots → cobertura parcial o descarte |
| Historial que cubre los snapshots | OK para as-of — seguí con cobertura |

---

## Cobertura y cardinalidad

```sql
SELECT
	COUNT(*)                                        AS total,
	COUNT(<col>)                                    AS no_null,
	ROUND(100.0 * COUNT(<col>) / COUNT(*), 2)       AS cobertura_pct,
	COUNT(DISTINCT <col>)                           AS cardinalidad
FROM <schema>.<tabla>
WHERE partition_date = (SELECT MAX(partition_date) FROM <schema>.<tabla>)
```

| Señal | Lectura |
|---|---|
| Cobertura < 50% | Feature arriesgado — documentar |
| Cardinalidad = 1 | Constante — descartar |
| Cardinalidad ≈ total | Posible ID — leakage check |

---

## Distribución — numérica

```sql
SELECT
	APPROX_PERCENTILE(CAST(<col> AS DOUBLE), 0.05)  AS p5,
	APPROX_PERCENTILE(CAST(<col> AS DOUBLE), 0.25)  AS p25,
	APPROX_PERCENTILE(CAST(<col> AS DOUBLE), 0.50)  AS p50,
	APPROX_PERCENTILE(CAST(<col> AS DOUBLE), 0.75)  AS p75,
	APPROX_PERCENTILE(CAST(<col> AS DOUBLE), 0.95)  AS p95,
	AVG(CAST(<col> AS DOUBLE))                       AS media
FROM <schema>.<tabla>
WHERE partition_date = (SELECT MAX(partition_date) FROM <schema>.<tabla>)
  AND <col> IS NOT NULL
```

---

## Distribución — categórica

```sql
SELECT
	<col>,
	COUNT(*)                                                  AS n,
	ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)       AS pct
FROM <schema>.<tabla>
WHERE partition_date = (SELECT MAX(partition_date) FROM <schema>.<tabla>)
GROUP BY <col>
ORDER BY n DESC
LIMIT 10
```

---

## Opcional — cobertura as-of contra un snapshot (AGENT)

Si querés anticipar la cobertura real antes de harvest, medila contra un `fecha_corte` de muestra
del universo (no contra la partición más reciente): cuántas entidades tienen al menos un evento en
la ventana `(fecha_corte - W, fecha_corte]`. Es un join entre el universo y la fuente: va en AGENT.

```sql
SELECT
	ROUND(100.0 * COUNT(DISTINCT CASE WHEN p.cod_persona IS NOT NULL THEN u.cod_persona END)
	      / COUNT(DISTINCT u.cod_persona), 2) AS cobertura_asof_pct
FROM (SELECT cod_persona, DATE '<fecha_corte_muestra>' AS fecha_corte FROM <universo>) u
LEFT JOIN <schema>.<tabla> p
       ON p.cod_persona = u.cod_persona
      AND p.fecha_evento <= u.fecha_corte
      AND p.fecha_evento  > DATE_ADD('day', -<W>, u.fecha_corte)
```
