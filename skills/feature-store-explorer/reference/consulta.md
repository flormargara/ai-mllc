# Consulta — recomendador, catálogo real y consumo

Mecánica de las dos capas de búsqueda del Feature Store. El SKILL decide *qué* buscar y *cómo leer*
el resultado; acá está el *cómo ejecutar*. Athena se corre **vía athena-lake-explorer**; el
recomendador y el `get_record` online corren en una sesión Python de SageMaker Studio (notebook,
terminal o script).

---

## Recomendador de features

Motor de búsqueda híbrida (léxica BM25 + semántica k-NN sobre embeddings Titan + reranking con
Cohere Cross-Encoder) sobre un índice de OpenSearch (`feature_groups`) que espeja los metadatos de
todos los Feature Groups de SageMaker. Devuelve, por lenguaje natural, los features más relevantes.

Se invoca desde una sesión Python de SageMaker Studio (JupyterLab o terminal):

```python
from mlops_utils_package.recommend_features import recommend_features

recommend_features(
    query_text="Busco features relacionados con extracciones de efectivo en cajeros automáticos",
    k_final=5,  # cantidad de recomendaciones (default 5)
)
```

Salida: un `pandas.DataFrame` renderizado con cuatro columnas —
**Feature Group**, **Descripción FG**, **Feature**, **Descripción Feature**. Los puntajes internos
(`rrf_score`, `reranker_score`) ordenan las filas pero se ocultan.

Cómo leerlo:
- El motor entiende negocio y traduce términos a códigos (`"tarjeta"` → `TAR`, `"diario"` →
  `DAILY`). Podés escribir la query en lenguaje natural o forzar códigos técnicos.
- Si el primer intento trae poco, reformulá con sinónimos o el código de la nomenclatura. Es barato.
- El ranking es **relevancia semántica**, no una garantía de que el FG esté poblado o fresco: cada
  fila es una **pista** que se confirma en §Catálogo real.

Frescura del índice: el catálogo de OpenSearch se resincroniza con SageMaker una vez por semana
(backfill calendarizado). Un FG creado hace pocos días podría no aparecer todavía — si sospechás
eso, andá directo al catálogo real.

---

## Catálogo real — Athena (offline store)

Ground truth de qué FGs existen y qué contienen. **Corré esto vía athena-lake-explorer** (QUICK
para un lookup, INVESTIGATION si la evidencia tiene que quedar reproducible). El offline store se consulta como tablas Athena.

- **Catálogo / base de datos:** `AwsDataCatalog` / base `sagemaker` (algunas tablas aparecen bajo
  `sagemaker_featurestore`). WorkGroup: `data-mlops-workgroup`.
- Las tablas del FG llevan un sufijo timestamp: `<feature_group>_<timestamp>`.

Listar y describir Feature Groups:

```sql
SHOW TABLES IN sagemaker_featurestore;
-- luego, sobre el FG de interés:
DESCRIBE sagemaker_featurestore."consumosueno_codpersona_monthly_1776344351";
```

Samplear y medir (contra el FG, no contra el lake crudo):

```sql
-- vistazo
SELECT * FROM sagemaker_featurestore."<fg>_<timestamp>" LIMIT 10;

-- frescura / última partición (si el FG está particionado por fecha)
SELECT MAX(<col_fecha>) FROM sagemaker_featurestore."<fg>_<timestamp>";

-- cobertura de una feature sobre el grano
SELECT COUNT(*) AS filas,
       COUNT(<feature>) AS no_nulos
FROM sagemaker_featurestore."<fg>_<timestamp>";
```

> Recordá el guardrail de athena-lake-explorer: en tablas particionadas, filtrá a una sola
> partición antes de `COUNT`/agregaciones, o vas a sumar todos los snapshots históricos.

Alternativa vía API de SageMaker (si preferís no pasar por Athena para el listado): `boto3`
`sagemaker.list_feature_groups()` y `sagemaker.describe_feature_group(FeatureGroupName=...)` dan
nombre, `primary_key`, definiciones de features y descripción — es la misma fuente que indexa el
recomendador.

---

## Consumo online (baja latencia)

Si el FG tiene `online: True`, se recupera un registro por `primary_key` (casteada a string) —
útil para confirmar que el candidato sirve en realtime:

```python
import boto3

client = boto3.Session(region_name="us-east-1").client("sagemaker-featurestore-runtime")

response = client.get_record(
    FeatureGroupName="FEATURE_GROUP_NAME",
    RecordIdentifierValueAsString=str(314587),   # el valor de la primary_key
    FeatureNames=["COLUMNA_A", "COLUMNA_B"],       # si se omite, devuelve todas
)
record = {f["FeatureName"]: f["ValueAsString"] for f in response.get("Record", [])}
```

Un FG puede tener Online Store creado pero no alimentado (la flag `online` decide si se escribe en
cada ingesta). Si `get_record` no devuelve nada para una entidad que sabés que existe, el candidato
probablemente sirve solo offline.

---

## Temporalidad — cómo leer cadencia, ventana y as-of

Las tres partes de la temporalidad de un candidato y de dónde sale cada una:

- **Cadencia / frescura** — cada cuánto se re-ingesta el FG. Fuente: la calendarización del DAG,
  documentada en la página FG de Confluence (ej. *"diariamente a las 8 AM"*) o en el
  `schedule_interval` del `config.yml` del repositorio del FG. Define el **lag**: en la fecha de
  inferencia, el valor disponible corresponde a la última corrida, no a hoy. Cruzá esto con la
  cadencia de scoreo del consumidor: un FG mensual bajo un scoreo diario arrastra hasta ~30 días de
  lag.
- **Ventana de agregación** — cuánto tiempo mira la feature hacia atrás. Está codificada en el
  nombre por la nomenclatura del store:
  - **Feature**: `[empresa]-[unidad_negocio]-[operacion]-[nombre]-[ventana]`; el sufijo de ventana
    es `1D`, `30D`, `1M`, etc. (ej. `UE_CON_SUM_TRANSPORTE_1M` → suma del último mes).
  - **Feature Group**: `[dominio]-[id_principal]-[frecuencia]`; la `frecuencia` (`DAILY`, `MONTHLY`)
    indica el period type del FG (ej. `CONSUMOSUENO_CODPERSONA_MONTHLY`).
  La descripción de la feature (en Athena `DESCRIBE`, en la página FG, o en la salida del
  recomendador) confirma la semántica de la ventana.
- **As-of / anterioridad a la fecha de inferencia** — el dato de un FG refleja el estado hasta la
  fecha de su última ingesta, que **debe quedar anterior a la fecha de inferencia**; si el valor
  mira igual o después, es leakage.
  - **Offline store (Athena)**: guarda historial con timestamps. Permite reconstruir el valor
    *as-of* una `fecha_corte` pasada — lo que necesita training. Verificá que hay filas con fecha
    anterior a los `fecha_corte` del universo.
  - **Online store (`get_record`)**: devuelve solo el **último** valor, sin historial. Sirve para
    scoring en producción (donde "último" ya es anterior a la inferencia por el lag de ingesta),
    no para reconstruir as-of histórico.

Los códigos válidos de dominio, frecuencia y ventana viven en AWS Parameter Store bajo
`/pr-mlpipelines-framework/feature-store/` (`valid-frecuencias`, `valid-ventanas-de-tiempo`, etc.),
por si necesitás resolver una abreviación que no reconozcas.

## Semántica humana — Confluence (space Personalization&Relevance)

Las páginas **"Feature Group - …"** del space *Personalization&Relevance* documentan cada FG en
lenguaje de negocio: descripción, owner/referente, `primary_key`, universo, dependencias (tablas
del lake que lo alimentan), DAG y calendarización, y una query de ejemplo. Úsalas para la semántica
y la frescura cuando el esquema Athena no alcanza. Buscá por el nombre del FG dentro de ese space.
