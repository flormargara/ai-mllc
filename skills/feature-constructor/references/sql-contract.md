# Contrato de SQL de features

Leé esta referencia completa antes de escribir queries candidatas o consolidadas. Contiene el
contrato durable; la metadata concreta siempre se confirma mediante **data-explorer**.

## Forma de una query aprobable

Un archivo representa exactamente una feature y una sola sentencia read-only. Debe poder
ejecutarse de manera independiente con el universo suministrado.

```sql
-- Feature: <feature_name>
-- Handoff: <ruta>#<seccion>
-- Grano: <entity_key>, <reference_date>
-- Fuentes: <catalog.schema.table>
-- Período evaluado: <start> .. <end>
-- Temporalidad: solo días anteriores a reference_date
-- Parámetros: <lista o ninguno>

WITH universe AS (
    SELECT
        <entity_key>,
        <reference_date>
        -- solo en modo supervisado: , <target>
    FROM <universe_source>
    WHERE <reference_date> BETWEEN DATE '<start>' AND DATE '<end>'
),
feature_values AS (
    <lógica exacta del handoff>
)
SELECT
    u.<entity_key>,
    u.<reference_date>,
    f.<feature_name>
FROM universe u
LEFT JOIN feature_values f
    ON <join completo al grano>;
```

Si el grano no tiene referencia temporal, omitila en claves y joins; la regla de día vencido sigue
aplicando cuando la fuente usa datos fechados respecto de una referencia operativa.

## Invariantes

1. El universo gobierna el grano y queda a la izquierda de todos los joins.
2. La query devuelve exactamente una fila por clave del universo.
3. El target nunca está en el `SELECT` final. En modo sin target el CTE `universe` tampoco lo lee;
   en modo supervisado puede leerlo para el dataset del reporte.
4. Toda fuente temporal usa `CAST(source_time AS DATE) < u.reference_date`. Esto incluye como máximo
   el cierre del día anterior; nunca uses eventos del propio día de referencia.
5. La ventana inferior también se expresa respecto de cada fila del universo. Por ejemplo, una
   ventana de 90 días usa `source_date >= u.reference_date - INTERVAL 90 DAY` junto con el límite
   superior estricto. Los ejemplos usan el dialecto de DuckDB, el motor por defecto de data-explorer;
   con otro motor, la aritmética de fechas cambia.
6. Los rangos de fechas se acotan deliberadamente sin cambiar la semántica por fila.
7. Filtros, eventos válidos, joins, aliases y transformaciones provienen del handoff.
8. Fechas de ejecución, `CURRENT_DATE` y `NOW()` no sustituyen la referencia del universo.
9. Una división usa `numerator / NULLIF(denominator, 0)` y la auditoría cuenta por separado los
   denominadores cero.
10. No imputes, normalices, winsorices ni uses `COALESCE` salvo que la definición funcional lo
    exija. Un cast mecánico no debe alterar el significado.

## Agregaciones de eventos

Preagregá por cada fila del grano o usá un join cuya agregación termine en ese grano. Cuando varias
ventanas aparezcan en una sola definición, el join puede acotarse a la ventana mayor y cada agregado
aplica su condición específica.

```sql
feature_values AS (
    SELECT
        u.<entity_key>,
        u.<reference_date>,
        <aggregate_expression> AS <feature_name>
    FROM universe u
    LEFT JOIN <source> s
      ON s.<source_key> = u.<entity_key>
     AND CAST(s.<event_time> AS DATE) < u.<reference_date>
     AND CAST(s.<event_time> AS DATE) >= u.<reference_date> - INTERVAL <window_days> DAY
     AND <valid_event_filters>
    GROUP BY u.<entity_key>, u.<reference_date>
)
```

## Reutilización literal de una feature existente

Fuente, feature, clave, temporalidad, tipos, historial y ejecución se confirman mediante
**data-explorer**.

Reutilización literal significa seleccionar la columna ya calculada tal como está publicada. No vuelvas
a calcular su ventana, no agregues la feature y no transformes su valor. Se permiten:

- cast de PK para compatibilizar el join;
- cast de columnas temporales;
- alias explícito `feature_original AS feature_handoff`;
- selección de la versión publicada más reciente disponible a día vencido.

El patrón exacto de versionado depende del schema confirmado. Si existe historial, construí los
candidatos por snapshot y elegí la última versión cuyo día sea anterior a la referencia:

```sql
feature_candidates AS (
    SELECT
        u.<entity_key>,
        u.<reference_date>,
        fs.<published_feature> AS <feature_name>,
        ROW_NUMBER() OVER (
            PARTITION BY u.<entity_key>, u.<reference_date>
            ORDER BY fs.<event_time> DESC, fs.<ingestion_time> DESC
        ) AS version_rank
    FROM universe u
    LEFT JOIN <existing_feature_source> fs
      ON <confirmed_pk_mapping>
     AND CAST(fs.<event_time> AS DATE) < u.<reference_date>
),
feature_values AS (
    SELECT <entity_key>, <reference_date>, <feature_name>
    FROM feature_candidates
    WHERE version_rank = 1
)
```

No inventes `event_time`, `ingestion_time`, flags de borrado ni precedencia: inspeccionalas. Si la
fuente de la feature existente no permite reconstruir el valor anterior al corte, la feature no es fabricable para
ese universo histórico.

## Validación individual

Pedí a **data-explorer** que ejecute la candidata y una medición full-period que pruebe:

- `output_rows = universe_rows`;
- `duplicate_grain_rows = 0`;
- columna esperada presente;
- `null_count / universe_rows < 0.80`;
- rango temporal máximo estrictamente anterior a cada referencia;
- tipos y filtros consistentes con el handoff.

Corregí errores de SQL antes del veredicto. Si preservar grano o temporalidad requiere cambiar la
definición, registrá `NO FABRICABLE` en vez de rediseñarla.

## Query consolidada del reporte

`report_dataset.sql` es técnica: selecciona claves (y el target, solo en modo supervisado) desde el
universo, y une cada query
aprobada por el grano. No copia fórmulas. Puede envolver cada query como CTE quitando solamente su
terminador final.

```sql
WITH universe AS (...),
feature_a AS (<query aprobada A>),
feature_b AS (<query aprobada B>)
SELECT
    u.<grain_columns>,
    -- solo en modo supervisado: u.<target>,
    a.<feature_a>,
    b.<feature_b>
FROM universe u
LEFT JOIN feature_a a ON <grain join>
LEFT JOIN feature_b b ON <grain join>
```

La muestra para Python debe ser común y determinista sobre una representación estable de las claves.
El máximo default es 150.000 filas y se registra junto con tamaño total, seed y estrategia. Las
métricas de salud se calculan por separado sobre el universo completo, nunca sobre la muestra.
