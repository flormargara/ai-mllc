# Feature SQL conventions

Cargá este archivo al escribir un bloque en harvest (bloque por fuente, join as-of, ventanas, Jinja).
Vos **autorás** este `.sql`; **athena-lake-explorer lo corre y lo mide** en AGENT, porque une el
universo con la fuente.

Regla base: una feature es una **columna** de un **bloque**, no un archivo propio. Cada bloque arranca
desde los snapshots del universo y devuelve `<id_entidad>, fecha_corte, <features...>` con join
*as-of `fecha_corte`*. Nunca una query sobre una sola partición. El contrato de bloque está en el
SKILL; este archivo es la forma de cumplirlo en la vía propia.

---

## Estructura del bloque `features_<fuente>.sql`

Un archivo por tabla origen. El **universo maneja el grano**: es la tabla que driva el LEFT JOIN,
así la cobertura se mide contra snapshots y una entidad que aparece en varios `fecha_corte` se
resuelve sola.

```sql
-- features_payments.sql
-- Feature set: pagos de servicios (as-of fecha_corte)
-- Grano:       cod_persona x fecha_corte  (snapshots del universo)
-- Fuente:      ueno_staging.ueno_payments_service_service_payments
-- As-of:       fecha_pago <= fecha_corte   (partición con historial)
-- Ventanas:    30 / 90 / 180 días hacia atrás
-- Features:    trx_count_90d, trx_monto_mediana_90d, trx_count_180d
-- Leakage:     as-of OK; evento válido estado='CONFIRMED'

WITH universo AS (
	{{ universo }}   -- spine de snapshots: (cod_persona, fecha_corte)
)
SELECT
	u.cod_persona,
	u.fecha_corte,
	COUNT(CASE WHEN p.fecha_pago >  DATE_ADD('day',  -90, u.fecha_corte) THEN 1 END)   AS trx_count_90d,
	COUNT(CASE WHEN p.fecha_pago >  DATE_ADD('day', -180, u.fecha_corte) THEN 1 END)   AS trx_count_180d,
	APPROX_PERCENTILE(
		CASE WHEN p.fecha_pago > DATE_ADD('day', -90, u.fecha_corte)
		     THEN CAST(p.monto AS DOUBLE) END, 0.5)                                     AS trx_monto_mediana_90d
FROM universo u
LEFT JOIN ueno_staging.ueno_payments_service_service_payments p
       ON p.cod_persona  = u.cod_persona
      AND p.estado       = 'CONFIRMED'
      AND p.fecha_pago  <= u.fecha_corte
      AND p.fecha_pago   > DATE_ADD('day', -180, u.fecha_corte)   -- lower bound = ventana más ancha
GROUP BY u.cod_persona, u.fecha_corte
```

Invariantes no negociables:
- `LEFT JOIN` desde `universo` → una fila por snapshot aunque la entidad no tenga eventos.
- `p.fecha <= u.fecha_corte` **siempre** → as-of. El lower bound del JOIN es la ventana más ancha;
  las ventanas más chicas se filtran adentro del agregado con `CASE WHEN`.
- Join keys = el grano del universo, explícitos.

### El spine `{{ universo }}`

El CTE `universo` es el conjunto de snapshots contra el que se calcula. Dos formas, según cómo quedó
el universo en las referencias del contexto:

- **Universo materializado** (tabla en staging): `SELECT cod_persona, fecha_corte FROM pr_staging.universo_<modelo>`.
- **Universo como SQL** (parametrizado con `{{ fecha_corte }}`): inyectá su cuerpo como el CTE,
  proyectando solo `<id_entidad>, fecha_corte` (el target no entra al bloque), o materializalo una
  vez. Un bloque de features corre igual para train / val / predicción cambiando solo el spine: la
  lógica as-of no cambia.

No hardcodees fechas en el bloque: el `fecha_corte` viene por fila desde el spine.

---

## Prefijos de nombre (`snake_case`, sufijo de ventana)

| Tipo | Prefijo | Ejemplo |
|---|---|---|
| Transaccional | `trx_` | `trx_monto_mediana_90d` |
| Aplicación / score | `app_` | `app_score_buro` |
| Demográfico | `dem_` | `dem_antiguedad_laboral_dias` |
| Calculado / ratio | `calc_` | `calc_ratio_deuda_ingreso` |

Sufijo de ventana (`_30d`, `_90d`, `_180d`) siempre que la feature agregue sobre lookback — hace
explícito el as-of en el nombre.

---

## Transforms frecuentes

- `CAST(... AS DOUBLE)` — numéricas guardadas como string
- `LOG(x + 1)` — colas largas (montos, frecuencias)
- `DATE_DIFF('day', fecha_evento, u.fecha_corte)` — antigüedad **relativa al corte**, nunca a `now()`
- `CASE WHEN p.fecha > DATE_ADD('day', -W, u.fecha_corte) THEN ... END` — restringir un agregado a la ventana
- `CASE WHEN ... THEN 1 ELSE 0 END` — one-hot de categoría

Cobertura baja → dejá el NaN documentado. Modelos del equipo (LightGBM, XGBoost) manejan NaN; no
uses `COALESCE(col, 0)` por defecto (convención de workspace: sin imputación por defecto). Un conteo
sí puede ser `0` legítimo (no hubo eventos), un monto/ratio ausente normalmente es NaN.

---

## Fuentes mono-partición (`dim_*` sin historial)

Si `SOURCES.md` marcó la fuente como mono-partición (solo estado actual), **no se puede** calcular as-of
`fecha_corte` histórica: el join `p.fecha <= u.fecha_corte` no aplica porque no hay `fecha`. Opciones:

- Atributo **inmutable** (fecha de nacimiento, país de origen): usable, el estado actual = el de
  cualquier corte. Documentalo en el header como `As-of: N/A (inmutable)`.
- Atributo **mutable** (segmento, ingreso, saldo): usarlo es leakage temporal → descartá en probe,
  o dejalo como proxy con el leakage declarado en `FEATURE_CATALOG.md` y OK explícito del Data Scientist.

Nunca metas un `dim_*` mutable en un bloque as-of sin marcar el riesgo.

---

## Validación contra los snapshots (la corre athena-lake-explorer)

Pedile a athena-lake-explorer en AGENT que corra el bloque y te devuelva, calculado en SQL, lo que
prueba el contrato. Validá **contra los snapshots**: la cobertura es sobre el universo, no sobre la
tabla fuente.

```sql
WITH bloque AS (
	<cuerpo del bloque>
)
SELECT
	COUNT(*)                                                       AS filas_bloque,
	COUNT(DISTINCT CONCAT(CAST(cod_persona AS VARCHAR), '|', CAST(fecha_corte AS VARCHAR)))
	                                                               AS claves_distintas,
	ROUND(100.0 * COUNT(trx_monto_mediana_90d) / COUNT(*), 2)      AS cobertura_pct,
	APPROX_PERCENTILE(trx_monto_mediana_90d, ARRAY[0.05, 0.5, 0.95]) AS p5_p50_p95
FROM bloque
```

Chequeo mínimo antes de aprobar: `filas_bloque` = filas del universo, `claves_distintas` =
`filas_bloque` (sin duplicados por `(id_entidad, fecha_corte)`), y cobertura razonable de la columna
nueva. Si una distribución gana con una figura, pedísela a notebook-report.
