---
name: feature-constructor
description: >
  Build and audit prioritized features from a closed FEATURE_HANDOFF.md. Use when the user wants to
  translate a feature handoff into executable read-only Athena SQL joined to a supplied universe,
  validate whether each feature is fabricable, reuse literal SageMaker Feature Store features, or
  produce a reproducible HTML health, redundancy, and distribution report. Target-free in the
  features stage; feature-target leakage and target-split views only with a supplied target. Delegates
  Feature Store grounding to feature-store-explorer and every Athena operation to
  athena-lake-explorer.
---

# Feature Constructor

Convertí un `FEATURE_HANDOFF.md` cerrado en queries read-only contra un universo y en evidencia
reproducible sobre las columnas resultantes. La lista del handoff es inmutable: construí sus
features priorizadas, sin idear, reemplazar, repriorizar ni puntuar alternativas.

Loop: **contratar → verificar → traducir → ejecutar → decidir fabricabilidad → auditar → entregar**.

**Ubicación de lo que escribís.** Todo lo que produce este skill va en la ubicación de artefactos del
contexto, que llamamos `<ubicación>`; los temporales van en `<ubicación>/scratch/`. Pasá esa misma
ubicación a las skills que invoques. No elijas una ruta propia ni preguntes dónde guardar.

## Modo

El modo lo fija la `stage` del contexto ingenierizado que recibís:

| Etapa del contexto | Modo | Mira el target |
|---|---|---|
| `features` | sin target | nunca |
| otra o sin contexto | supervisado si quien te invoca da target y tipo; si no, sin target | solo en el reporte |

**Sin target** significa que ni pedís ni recibís el target: no entra al universo de las queries, al
dataset del reporte ni al manifest, y no hay correlación feature-target, distribuciones por target
ni alertas de leakage contra el target. Quedan la fabricabilidad, la salud, la cobertura, las
distribuciones globales y la redundancia feature-feature. El leakage de la etapa lo juzga quien te
invoca con evidencia estructural. Al empezar decí en una línea qué modo corre.

## Ownership y delegaciones

| Trabajo | Responsable |
|---|---|
| Interpretar el handoff, autorar SQL, decidir fabricabilidad y producir el reporte | **feature-constructor** |
| Confirmar una feature publicada, su Feature Group, columna, PK y temporalidad | **feature-store-explorer** |
| Toda operación Athena: metadata, scouting, queries, muestras, métricas y ejecución final | **athena-lake-explorer** |

Regla dura: no uses clientes, CLI, cache ni scripts de Athena desde este skill. Activá
**athena-lake-explorer** y pedile QUICK para una comprobación cerrada o INVESTIGATION para trabajo
reproducible. Dale siempre pregunta, evidencia conocida, alcance, checks, condiciones de parada,
restricciones read-only y, para INVESTIGATION, un `output_dir` bajo `<ubicación>/athena/`.

Una feature declarada como reutilización se confirma primero con **feature-store-explorer** mediante
una búsqueda dirigida al Feature Group y columna del handoff. El acceso SQL a su offline store y
toda validación posterior siguen perteneciendo a **athena-lake-explorer**.

## 0. Contratar la ejecución

Exigí la ruta a `FEATURE_HANDOFF.md`: la entrega quien te invoca o la trae el contexto; no lo busques
en el proyecto. Solo sus secciones priorizadas pueden entrar al inventario. No aceptes listas
informales, `IDEAS_BACKLOG.md` ni candidatos descubiertos durante la ejecución.

Necesitás además estos parámetros operativos. Tomalos de las referencias que trae el contexto (el
universo vigente y, en modo supervisado, su target) o de la conversación; lo que falte, pedíselo
al Data Scientist o a MLLC, sin buscarlo en el proyecto:

- universo ejecutable: tabla o SQL;
- claves y grano esperado;
- solo en modo supervisado: columna target y tipo (`classification` o `regression`);
- columna de referencia temporal cuando aplique;
- período de evaluación.

Estos parámetros hacen ejecutable el trabajo, pero nunca agregan features. Confirmá cualquier valor
de ejemplo antes de usarlo.

Para cada sección del handoff registrá nombre, definición funcional, grano, fuentes, columnas,
joins, filtros, temporalidad, evidencia, tipo de origen (`lake` o `feature_store`) y pendientes. Un
pendiente explícito produce `HANDOFF INCOMPLETO` para esa feature; no intentes resolverlo y continuá
con las demás.

### Completion criterion

El inventario contiene exactamente las features priorizadas del handoff; cada una está marcada
`ready` o `HANDOFF INCOMPLETO`; y universo, grano, referencia, período y modo (con target y tipo si
es supervisado) están confirmados antes de consultar datos.

## 1. Verificar mecánica y fuentes

Para cada feature `ready`, pasá por el mechanical gate de **athena-lake-explorer**: objetos exactos,
columnas y tipos, grano, particiones, cutoff/rango, joins observados y viabilidad de una sola
sentencia read-only. Pedí solo la evidencia necesaria y reutilizá evidencia vigente del handoff.

Para una reutilización de Feature Store:

1. invocá **feature-store-explorer** con Feature Group, columna, grano y referencia del handoff;
2. exigí confirmación de existencia, PK, temporalidad, población y disponibilidad offline;
3. pedí a **athena-lake-explorer** que confirme la tabla offline y su mecánica;
4. conservá la columna publicada literalmente: solo se permiten casts de claves/fechas y alias
   trazables, nunca una transformación del valor.

Una ambigüedad semántica no se resuelve desde patrones de datos. Si contradice un handoff declarado
completo, marcá el blocker y pedí decisión; no sustituyas la feature.

### Completion criterion

Cada feature no bloqueada tiene fuentes, columnas, joins, grano, particiones y temporalidad
confirmados live. Cada reutilización agrega Feature Group, columna original, PK, tabla offline y
regla as-of verificadas. Toda imposibilidad mecánica queda documentada por feature.

## 2. Traducir a SQL

Antes de autorar la primera query, leé obligatoriamente
[`references/sql-contract.md`](references/sql-contract.md). Escribí un archivo independiente por
feature inicialmente bajo `<ubicación>/sql/candidates/`.

Cada SQL:

- parte del universo y preserva sus filas mediante `LEFT JOIN`;
- devuelve las claves del grano, la referencia temporal si aplica y una columna de feature;
- nunca proyecta el target en el `SELECT` final; en modo sin target el CTE del universo tampoco lo
  lee;
- usa únicamente datos de días anteriores: `source_date < reference_date`;
- aplica exactamente definición, filtros, ventana y nombres del handoff;
- es una sola sentencia Athena read-only y no crea ni materializa objetos.

Pedí a **athena-lake-explorer** que ejecute y valide cada candidato. Si la query falla por un defecto
corregible, arreglala y volvé a validarla antes del veredicto. No cambies la definición funcional
para conseguir una ejecución exitosa.

### Completion criterion

Cada feature `ready` tiene una query candidata ejecutada o evidencia concreta de que no puede
fabricarse; el resultado conserva el grano, no duplica claves, respeta día vencido y contiene la
columna esperada sin proyectar el target.

## 3. Decidir fabricabilidad

Calculá sobre todo el universo del período, vía **athena-lake-explorer**, al menos: filas del
universo y output, duplicados del grano, nulos, infinitos, denominadores cero, fuera de rango cuando
el handoff declare límites y cardinalidad. Persistí una fila por feature en
`<ubicación>/data/health_metrics.csv` con el contrato de
[`references/report-contract.md`](references/report-contract.md).

Estados finales:

- `CONSTRUIDA`: fuente lake, query ejecutable y fabricable;
- `REUTILIZADA`: columna literal del Feature Store, ejecutable y fabricable;
- `NO FABRICABLE`: ejecución imposible, cero filas, grano no preservable, duplicados no corregibles,
  temporalidad irrealizable, columna ausente o `null_rate >= 0.80`;
- `HANDOFF INCOMPLETO`: la sección tenía cualquier pendiente explícito.

Infinitos, denominadores cero, valores fuera de rango, varianza cero y asociaciones fuertes son
alertas; no cambian por sí solos el estado. Continuá feature por feature aunque una falle.

Mové las queries `CONSTRUIDA` y `REUTILIZADA` a `<ubicación>/sql/approved/`. Conservá intentos y
blockers de las demás bajo `sql/candidates/` para trazabilidad.

### Completion criterion

Toda feature del inventario tiene exactamente uno de los cuatro estados, razón verificable, métricas
cuando fue ejecutada y ruta SQL cuando corresponde. Ninguna query con `null_rate >= 0.80`, grano
inválido o ejecución fallida aparece en `sql/approved/`.

## 4. Construir el dataset de reporte

Generá `<ubicación>/sql/approved/report_dataset.sql` como query técnica separada. Debe partir del
mismo universo, seleccionar el target solo en modo supervisado y unir todas las features
`CONSTRUIDA` y `REUTILIZADA` por el grano, sin reimplementar sus fórmulas.

Pedí a **athena-lake-explorer** que valide y ejecute esa query. Las métricas de salud permanecen
calculadas sobre el universo completo; el dataset para gráficos usa una muestra común,
determinista y configurable, con máximo default de 150.000 filas. Persistilo como
`<ubicación>/data/report_dataset.parquet`, con claves (y target en modo supervisado). Registrá
tamaño total, tamaño muestral, período, estrategia y seed en el manifest.

### Completion criterion

El dataset consolidado tiene una fila por grano, cero duplicados, target solo si el modo es
supervisado, todas y solo las features
fabricables, un máximo muestral explícito y provenance suficiente para repetir la extracción.

## 5. Generar el reporte

Antes de preparar inputs o ejecutar Python, leé obligatoriamente
[`references/report-contract.md`](references/report-contract.md). Creá
`<ubicación>/report_manifest.json`, copiá [`scripts/audit_features.py`](scripts/audit_features.py)
a `<ubicación>/audit_features.py` y ejecutá el script sobre el Parquet y las métricas.

En modo sin target el manifest no lleva `target`. El auditor produce:

- salud por feature: nulos, infinitos, denominadores cero, fuera de rango, varianza cero y
  duplicados;
- heatmaps separados de Pearson y Spearman para features numéricas;
- alertas de redundancia feature-feature: `0.60 <= |r| < 0.80` sospechosa, `|r| >= 0.80` fuerte;
- distribuciones globales: histogramas para numéricas y barras normalizadas para categóricas;
- tabla de veredicto con alertas separadas del estado;
- CSVs, figuras individuales y `feature_report.html` autocontenido.

En modo supervisado agrega alertas de posible leakage feature-target con las mismas bandas y
segmenta las distribuciones por target. Un target binario textual requiere mapping explícito; uno
multiclase segmenta distribuciones pero no se codifica para correlación. Pearson y Spearman solo
aplican a columnas numéricas. Las asociaciones son alertas y nunca descartan.

### Completion criterion

El script termina exitosamente, el HTML abre sin recursos externos, los CSVs y figuras existen, las
filas de la tabla coinciden exactamente con el inventario y cualquier feature con nulidad de al
menos 80% figura `NO FABRICABLE`.

## 6. Entregar

Dejá esta estructura mínima:

```text
<ubicación>/
├── FEATURE_CONSTRUCTION.md
├── report_manifest.json
├── sql/{approved,candidates}/
├── data/
├── figures/
├── athena/
├── audit_features.py
└── feature_report.html
```

`FEATURE_CONSTRUCTION.md` vincula handoff, universo, período, fuentes, SQL, evidencia Athena,
veredictos, alertas y limitaciones. Entregá al usuario las rutas del HTML, SQL aprobados y datasets,
más blockers concretos, con la evidencia y su interpretación. Registrar el resultado y decidir
qué sigue son de MLLC y del Data Scientist. No presentes una ejecución parcial como completa.

## Guardrails

- **Handoff cerrado:** traducí únicamente lo priorizado; un hueco explícito bloquea esa feature.
- **Día vencido:** el límite temporal es estricto; el dato más reciente permitido pertenece al día
  calendario anterior a la referencia.
- **Sin target en `features`:** el modo lo fija la etapa, no el pedido.
- **Read-only:** el producto es SQL `SELECT`/CTE ejecutable, no objetos creados ni despliegues.
- **Delegación estricta:** toda mecánica Athena pertenece a athena-lake-explorer.
- **Evidencia separada:** fabricabilidad decide estados; salud estadística y asociaciones producen
  alertas descriptivas.
- **Reproducibilidad:** persistí SQL, manifest, muestra, métricas, matrices, figuras, script y HTML.
