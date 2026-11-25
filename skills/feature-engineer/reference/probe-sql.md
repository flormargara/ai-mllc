# Probe SQL templates

Cargá este archivo cuando estés midiendo viabilidad de un candidato: historial disponible, cobertura,
cardinalidad o distribución. Reemplazá `<fuente>` (un archivo, una vista o `schema.tabla`), `<col>` y
`<col_fecha>`.

Estos son los templates que le **pasás a data-explorer para que los corra**: en QUICK los de una sola
fuente, en INVESTIGATION el de cobertura as-of (une el universo con la fuente). Vos elegís qué medir y
leés el resultado *como feature engineer*; la ejecución y la configuración son de data-explorer.

Están escritos en el dialecto de DuckDB, el motor por defecto. Con otro motor, data-explorer los
traduce (funciones de percentil y aritmética de fechas cambian entre motores).

El probe mide viabilidad rápido sobre un período representativo (el más reciente). La cobertura
**definitiva** se re-mide en harvest contra los snapshots del universo; acá solo decidís si el
candidato vale la pena y si es viable *as-of `fecha_corte`*.

---

## 0. Historial — ¿la fuente soporta as-of?

Primero de todo: sin historial no hay feature as-of (ver el veredicto de leakage en el SKILL).
Chequealo antes de medir cobertura.

```sql
SELECT
	COUNT(*)                       AS filas,
	COUNT(DISTINCT <col_fecha>)    AS n_fechas,
	MIN(<col_fecha>)               AS desde,
	MAX(<col_fecha>)               AS hasta
FROM <fuente>
```

| Señal | Lectura |
|---|---|
| No hay columna de fecha, o `n_fechas` = 1 | Solo estado actual: feature as-of inviable salvo atributo inmutable. Marcá el riesgo |
| Rango `[desde, hasta]` no cubre los `fecha_corte` del universo | La feature no existe as-of para esos snapshots → cobertura parcial o descarte |
| Historial que cubre los snapshots | OK para as-of — seguí con cobertura |

Una fecha de carga o de actualización no es una fecha de evento: confirmá qué significa `<col_fecha>`
antes de usarla para el as-of.

---

## Cobertura y cardinalidad

```sql
SELECT
	COUNT(*)                                        AS total,
	COUNT(<col>)                                    AS no_null,
	ROUND(100.0 * COUNT(<col>) / COUNT(*), 2)       AS cobertura_pct,
	COUNT(DISTINCT <col>)                           AS cardinalidad
FROM <fuente>
WHERE <col_fecha> > (SELECT MAX(<col_fecha>) FROM <fuente>) - INTERVAL 90 DAY
```

| Señal | Lectura |
|---|---|
| Cobertura < 50% | Feature arriesgada — documentar |
| Cardinalidad = 1 | Constante — descartar |
| Cardinalidad ≈ total | Posible ID — leakage check |

---

## Distribución — numérica

```sql
SELECT
	quantile_cont(CAST(<col> AS DOUBLE), [0.05, 0.25, 0.5, 0.75, 0.95]) AS p5_p25_p50_p75_p95,
	AVG(CAST(<col> AS DOUBLE))                                          AS media
FROM <fuente>
WHERE <col_fecha> > (SELECT MAX(<col_fecha>) FROM <fuente>) - INTERVAL 90 DAY
  AND <col> IS NOT NULL
```

---

## Distribución — categórica

```sql
SELECT
	<col>,
	COUNT(*)                                                  AS n,
	ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)       AS pct
FROM <fuente>
WHERE <col_fecha> > (SELECT MAX(<col_fecha>) FROM <fuente>) - INTERVAL 90 DAY
GROUP BY <col>
ORDER BY n DESC
LIMIT 10
```

---

## Opcional — cobertura as-of contra un snapshot (INVESTIGATION)

Si querés anticipar la cobertura real antes de harvest, medila contra un `fecha_corte` de muestra
del universo (no contra el período más reciente): cuántas entidades tienen al menos un evento en
la ventana `(fecha_corte - W, fecha_corte]`. Es un join entre el universo y la fuente: va en
INVESTIGATION.

```sql
SELECT
	ROUND(100.0 * COUNT(DISTINCT CASE WHEN p.<id_entidad> IS NOT NULL THEN u.<id_entidad> END)
	      / COUNT(DISTINCT u.<id_entidad>), 2) AS cobertura_asof_pct
FROM (SELECT <id_entidad>, DATE '<fecha_corte_muestra>' AS fecha_corte FROM <universo>) u
LEFT JOIN <fuente> p
       ON p.<id_entidad> = u.<id_entidad>
      AND p.<col_fecha> <= u.fecha_corte
      AND p.<col_fecha>  > u.fecha_corte - INTERVAL <W> DAY
```
