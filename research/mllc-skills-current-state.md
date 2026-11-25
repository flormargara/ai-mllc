# Estado actual de los skills del ciclo de vida de machine learning

## Alcance y método

Este documento reconstruye el flujo de vida de machine learning (MLLC) definido por los skills locales bajo [`~/.agents/skills`](../../.agents/skills/). La investigación parte de `model-dev-scaffold`, porque ese skill declara las etapas, sus responsables y los handoffs. A partir de allí sigue las referencias entre skills, sus archivos `SKILL.md`, material de referencia, assets, scripts y documentos auxiliares.

No se usaron fuentes externas. El análisis describe contratos presentes; no evalúa alternativas ni propone cambios.

Las capacidades se clasifican así:

- **Skill ejecutable**: existe un `SKILL.md` con nombre, disparadores y flujo de trabajo.
- **Protocolo de agente**: el skill ordena inspeccionar, decidir, ejecutar herramientas y escribir artefactos; su cumplimiento depende del agente.
- **Script determinista**: un programa realiza una operación concreta, como crear un scaffold o exportar una matriz.
- **Soporte documental**: referencias y templates precisan un contrato, pero no son una etapa independiente.
- **Alias físico o duplicado**: el nombre del directorio no coincide con el nombre invocable o más de un directorio declara el mismo skill.
- **Diseño embrionario**: existe documentación de diseño, pero no un `SKILL.md` ejecutable.

## 1. Mapa del ciclo

El ciclo canónico declarado por [`model-dev-scaffold`](../../.agents/skills/model-dev-scaffold/SKILL.md) es:

```text
eda → universo → features → data_prep → modeling → deploy
```

Las primeras cinco etapas viven bajo `model_dev/`. `deploy` queda separado en `implementation/`. El serving mediante Delivery es una continuación opcional posterior al despliegue.

```mermaid
flowchart LR
  scaffold[model-dev-scaffold] --> eda[athena-lake-explorer<br/>EDA]
  eda --> universe[training-universe-builder<br/>universo y target]
  universe --> features[athena-feature-engineer<br/>features as-of]
  features --> prep[modeling-dataset-builder<br/>matriz de modelado]
  prep --> modeling[ml-modeling-lab<br/>experimentos y líder]
  modeling --> mlops[sagemaker-mlops-pipeline<br/>training, inference, monitoring]
  mlops --> delivery[export-delivery-guide<br/>serving opcional]

  featureStore[feature-store-explorer] -. candidatos existentes .-> features
  featureIdeas[feature-builder] -. backlog de hipótesis .-> features
  notebooks[jupyter-notebook] -. notebooks .-> features
  notebooks -. notebooks .-> modeling
  s3[s3-persistence-explorer] -. evidencia de persistencia .-> mlops
  athena[athena-lake-explorer] -. mecánica Athena .-> universe
  athena -. mecánica Athena .-> features
  athena -. mecánica Athena .-> prep
  athena -. validación de tabla .-> delivery
```

| Tramo | Skill responsable | Resultado principal |
| --- | --- | --- |
| Inicialización | `model-dev-scaffold` | Estructura, convenciones y templates del proyecto |
| EDA | `athena-lake-explorer` | Evidencia reproducible sobre fuentes Athena |
| Universo | `training-universe-builder` | Spine temporal, target y universos train/validation/scoring |
| Features | `athena-feature-engineer` | Features aceptadas y SQL as-of por fuente |
| Data preparation | `modeling-dataset-builder` | Matriz de modelado y receta común de ensamblado |
| Modeling | `ml-modeling-lab` | Spec, experimentos y modelo líder |
| Deploy y operación | `sagemaker-mlops-pipeline` | DAGs de entrenamiento, inferencia y monitoreo |
| Serving opcional | `export-delivery-guide` | Exposición de una tabla mediante Delivery/DreamCore |

## 2. Estructura material del proyecto

[`model-dev-scaffold`](../../.agents/skills/model-dev-scaffold/SKILL.md) separa cuatro superficies:

```text
<project>/
├── AGENTS.md
├── docs/
├── agent_docs/
├── model_dev/
│   ├── 01_eda/
│   ├── 02_universo/
│   ├── 03_features/
│   ├── 04_data_prep/
│   └── 05_modeling/
└── implementation/
```

- `docs/` contiene documentación para personas.
- `agent_docs/` contiene contratos operativos para agentes, incluido el workflow, resúmenes y logs.
- `model_dev/` conserva el trabajo de descubrimiento, delimitación, construcción del dataset y modelado.
- `implementation/` conserva el código y la configuración de productivización.
- `AGENTS.md` conecta la estructura con las reglas del repositorio.

El skill de scaffold crea estructura y archivos base. No realiza EDA, no define el target, no crea features, no entrena modelos y no despliega. Sus assets incluyen el contrato de workflow en [`assets/WORKFLOW.template.md`](../../.agents/skills/model-dev-scaffold/assets/WORKFLOW.template.md).

## 3. Etapas nucleares

### 3.1 Inicialización: `model-dev-scaffold`

**Fuente:** [`model-dev-scaffold/SKILL.md`](../../.agents/skills/model-dev-scaffold/SKILL.md)

El skill materializa el layout común antes de ejecutar las etapas sustantivas. Recibe la raíz del proyecto o una carpeta de attachments equivalente, nombre y objetivo del proyecto, idioma de trabajo y estado de `AGENTS.md`.

Sus productos incluyen:

- `AGENTS.md`;
- `agent_docs/WORKFLOW.md`;
- templates de `SUMMARY` y `LOG`;
- directorios numerados de `model_dev/`;
- separación de `implementation/`.

El handoff depende del estado de conocimiento: entrega a `athena-lake-explorer` cuando falta explorar las fuentes y a `training-universe-builder` cuando la evidencia sobre las fuentes ya existe.

### 3.2 EDA y evidencia: `athena-lake-explorer`

**Fuente:** [`athena-lake-explorer/SKILL.md`](../../.agents/skills/athena-lake-explorer/SKILL.md)

Este skill es el gateway read-only para Athena. Su responsabilidad comprende descubrimiento de catálogos, schemas, tablas y columnas; formulación y validación mecánica de SQL; ejecución de consultas; interpretación de resultados; y registro reproducible de una investigación.

Define dos modos:

- **QUICK**: responde una pregunta acotada y devuelve el resultado en la conversación.
- **INVESTIGATION**: persiste una investigación en un `output_dir` provisto por quien invoca el skill.

En una investigación puede producir:

```text
SCOUT.md
REPORT.md
QUERIES.md
query_NN_<nombre>.sql
analysis.py       # opcional
data/              # opcional
figures/           # opcional
```

La guía detallada de esa persistencia está en [`reference/investigation.md`](../../.agents/skills/athena-lake-explorer/reference/investigation.md). La infraestructura y las restricciones de ejecución están documentadas en [`reference/infrastructure.md`](../../.agents/skills/athena-lake-explorer/reference/infrastructure.md).

Athena Lake Explorer ocupa dos posiciones en el mapa:

1. Es responsable directo de `01_eda`.
2. Es una dependencia transversal para los skills que necesitan medir datos sin asumir la mecánica de Athena.

No decide qué feature tiene valor de negocio, no define por sí solo el target y no es el propietario del modelo.

### 3.3 Universo, target y tiempo: `training-universe-builder`

**Fuentes:**

- [`training-universe-builder/SKILL.md`](../../.agents/skills/training-universe-builder/SKILL.md)
- [`universe-builder/SKILL.md`](../../.agents/skills/universe-builder/SKILL.md), copia que declara el mismo nombre de skill

El universo es el spine sobre el que se alinean target y features. Su grano contractual es:

```text
<id_entidad>, fecha_corte
```

El skill exige definir o confirmar:

- entidad y población elegible;
- evento objetivo;
- horizonte del target;
- tipo de target;
- `fecha_corte` o snapshot;
- rangos temporales;
- estrategia de validación temporal;
- diferencia entre universo de entrenamiento, validación y predicción.

Consume evidencia de EDA, principalmente `EDA_SUMMARY.md` o la combinación de `DISCOVERY_LOG.md` y `QUERIES_LOG.md`. Produce:

```text
universo_entrenamiento.sql
universo_validacion.sql
universo_prediccion.sql
UNIVERSE_LOG.md
```

`UNIVERSE_LOG.md` es append-only y registra la definición del target, folds o ventanas, archivos generados y controles de integridad. Los SQL de train y validation contienen el target; el universo de predicción conserva el grano y parametriza el corte sin usar un resultado futuro no disponible.

El handoff de salida va a `athena-feature-engineer`. Las queries de universo también son insumo de ingestión para el DAG de entrenamiento de `sagemaker-mlops-pipeline`.

### 3.4 Features as-of: `athena-feature-engineer`

**Fuente física:** [`athena-feature-explorer/SKILL.md`](../../.agents/skills/athena-feature-explorer/SKILL.md)

Aunque el directorio se llama `athena-feature-explorer`, el frontmatter y el título registran `athena-feature-engineer`. El nombre invocable y usado en los handoffs es este último.

El skill diseña y cosecha features para un universo ya definido. Conserva la decisión semántica —valor potencial, cobertura, estabilidad, fuga y definición as-of— y delega la exploración y ejecución de Athena a `athena-lake-explorer`.

Sus precondiciones incluyen:

- universo y target definidos;
- grano `<id_entidad>, fecha_corte`;
- SQL de universo;
- fuente candidata y su grano;
- timestamp de disponibilidad o evento;
- ventanas temporales relevantes.

Opera con dos resultados diferentes:

- **PROBE**: evaluación conversacional de cobertura, cardinalidad, distribución y señales de leakage.
- **HARVEST**: materialización de especificaciones, catálogo y SQL reusable.

HARVEST produce:

```text
FEATURE_SPEC.md
SOURCES.md
FEATURE_CATALOG.md
features_<fuente>.sql
```

Cada bloque SQL agrupa features provenientes de una misma tabla fuente y debe aplicar la relación as-of respecto de `fecha_corte`. `FEATURE_CATALOG.md` registra las features aprobadas y sus definiciones; `FEATURE_SPEC.md` conserva el contrato del conjunto; `SOURCES.md` documenta las fuentes y joins.

El skill puede usar `jupyter-notebook` para análisis que requieren un notebook. Entrega los bloques aprobados a `modeling-dataset-builder`.

### 3.5 Ensamblado: `modeling-dataset-builder`

**Fuentes:**

- [`modeling-dataset-builder/SKILL.md`](../../.agents/skills/modeling-dataset-builder/SKILL.md)
- [`reference/assembly.md`](../../.agents/skills/modeling-dataset-builder/reference/assembly.md)
- [`reference/integrity-and-export.md`](../../.agents/skills/modeling-dataset-builder/reference/integrity-and-export.md)

Este skill ensambla el spine del universo y los bloques de features en una matriz `X + target`. La receta debe ser compartida por entrenamiento, validación y scoring para conservar paridad.

Consume:

- queries y log de universo;
- mapa de targets, si existe;
- `FEATURE_SPEC.md`;
- `FEATURE_CATALOG.md`;
- `features_<fuente>.sql`;
- decisiones explícitas de sampling y formato de exportación.

Produce:

- receta SQL parametrizada de ensamblado;
- exports de train y validation;
- export opcional de scoring;
- `DATA_PREP_SUMMARY.md`, contrato vivo de preparación;
- `DATA_PREP_LOG.md`, registro append-only de ejecuciones y decisiones.

El formato preferido documentado es Parquet particionado por snapshot. Los gates observables cubren:

- unicidad del grano;
- conteos por split;
- presencia y validez del target donde corresponde;
- ausencia de overlap temporal indebido;
- NaN y valores faltantes;
- paridad de esquema entre entrenamiento e inferencia.

El resultado se entrega a `ml-modeling-lab`. La receta de extracción también es un contrato de entrada para `sagemaker-mlops-pipeline`.

### 3.6 Modelado: `ml-modeling-lab`

**Fuente:** [`ml-modeling-lab/SKILL.md`](../../.agents/skills/ml-modeling-lab/SKILL.md)

El laboratorio de modelado toma una matriz preparada y conduce el trabajo desde el spec hasta un modelo líder reproducible. Antes del baseline fija:

- objetivo de modelado;
- tipo de problema;
- métricas primaria y secundarias;
- umbral explícito de suficiencia;
- restricciones operativas;
- esquema de cross-validation o validación temporal.

Sus artefactos son:

```text
MODELING_SPEC.md
EXPERIMENTS_LOG.md
experiments/
└── NN_<experimento>/
    ├── <notebook_o_script>
    └── RESULT.md
```

`MODELING_SPEC.md` fija el contrato. `EXPERIMENTS_LOG.md` es append-only, registra los experimentos y señala el líder actual. Cada experimento conserva configuración, código ejecutable y resultado. Optuna se incorpora como estudio reproducible cuando el flujo alcanza esa clase de búsqueda; no reemplaza el baseline ni el spec.

El skill usa `jupyter-notebook` cuando el artefacto de experimentación es un notebook. Finaliza su responsabilidad al existir un líder que satisface el contrato acordado y entrega ese resultado a `sagemaker-mlops-pipeline`.

El frontmatter declara `disable-model-invocation: true`; el skill no usa una invocación de modelo separada para resolver el entrenamiento.

### 3.7 Productivización: `sagemaker-mlops-pipeline`

**Fuentes:**

- [`sagemaker-mlops-pipeline/SKILL.md`](../../.agents/skills/sagemaker-mlops-pipeline/SKILL.md)
- [`reference-dag-training.md`](../../.agents/skills/sagemaker-mlops-pipeline/reference-dag-training.md)
- [`reference-dag-inference.md`](../../.agents/skills/sagemaker-mlops-pipeline/reference-dag-inference.md)
- [`reference-dag-monitoring.md`](../../.agents/skills/sagemaker-mlops-pipeline/reference-dag-monitoring.md)
- [`reference-s3-layout.md`](../../.agents/skills/sagemaker-mlops-pipeline/reference-s3-layout.md)

Este skill lleva el modelo validado al framework operativo basado en `config.yml`, Airflow/MWAA y SageMaker. Organiza tres DAGs:

| DAG | Responsabilidad | Artefactos característicos |
| --- | --- | --- |
| DAG-1 | Entrenamiento | datasets, transformadores, modelo, scores, métricas y registro MLflow |
| DAG-2 | Inferencia | universo de scoring, matriz, predicciones y publicación en lake |
| DAG-3 | Monitoreo | drift, performance, reportes, alertas y señales de reentrenamiento |

Los inputs abarcan proyecto y entorno, fuentes y SQL, contrato de preprocessing, algoritmo e hiperparámetros, integración MLflow, contrato de inference, destino downstream y reglas de monitoreo.

La persistencia S3 sigue el patrón:

```text
s3://<bucket>/ml-projects/<project>/persistencia/<version>/<run_id>/<task_or_concern>/
```

Los artefactos descritos incluyen datasets, modelos `.joblib`, transformadores `.pkl`, lista de features, predicciones, `performance_results.json`, `metricas.csv`, reportes de drift y metadata de ejecución.

El framework distingue configuración declarativa, scripts de cada task, Processing Jobs, Batch Transform, registro en MLflow y publicación de resultados. `s3-persistence-explorer` actúa como fuente read-only cuando se necesita verificar lo persistido realmente en ejecuciones existentes.

### 3.8 Serving opcional: `export-delivery-guide`

**Fuente:** [`export-delivery-guide/SKILL.md`](../../.agents/skills/export-delivery-guide/SKILL.md)

Este skill toma una tabla ya ingerida —incluida una tabla producida por inferencia— y documenta/implementa su exposición mediante:

```text
dbt source/model
→ ae_external_data
→ LOAD-EXT DAG
→ EXPORT-DELIVERY DAG
→ MongoDB
→ DreamCore
→ endpoint interno
```

Requiere identificar `schema.table`, primary key, frecuencia, owner/equipo/application, estrategia overwrite o merge y forma JSON. Produce `EXPORT_DELIVERY_PLAN.md`, cambios dbt, DAGs, dependencias DreamCore, Delivery Request y evidencia de validación del endpoint.

El flujo incluye aprobaciones y pasos humanos en Airflow, Analytics Engineering y Data Platform. Dentro del MLLC funciona como cola opcional de serving; el propio skill también admite tablas que no provienen de un modelo.

## 4. Skills de soporte

### 4.1 `feature-store-explorer`

**Fuente:** [`feature-store-explorer/SKILL.md`](../../.agents/skills/feature-store-explorer/SKILL.md)

Explora Feature Groups existentes para encontrar features reutilizables. Es read-only: no crea, despliega ni rellena Feature Groups.

Recibe una pregunta de negocio y, cuando están disponibles, grano, fecha de inferencia y cadencia. Devuelve candidatos con:

- Feature Group y columna;
- semántica;
- grano;
- cadencia, ventana y condición as-of;
- vía de consumo online u offline;
- descartes y su evidencia.

Delega las comprobaciones offline en Athena a `athena-lake-explorer`. Puede usar notebooks para ejemplos de consumo. Su resultado es evidencia de features existentes, no sustituye el harvest de `athena-feature-engineer`.

### 4.2 `feature-builder`

**Fuente:** [`feature-builder/SKILL.md`](../../.agents/skills/feature-builder/SKILL.md)

Cruza conocimiento de negocio, Feature Store y data lake para formular y priorizar hipótesis de features. Requiere objetivo, entidad o población, período y restricciones.

Persiste:

```text
attachments/feature_ideas/<tema>/IDEAS_LOG.md
attachments/feature_ideas/<tema>/DOMAIN_SCOUT.md
```

Delega la búsqueda de features existentes a `feature-store-explorer` y la evidencia del lake a `athena-lake-explorer`. Su producto es un backlog fundamentado. No escribe los bloques SQL de `03_features` ni realiza el ensamblado de la matriz.

### 4.3 `jupyter-notebook`

**Fuente:** [`jupyter-notebook/SKILL.md`](../../.agents/skills/jupyter-notebook/SKILL.md)

Es soporte para crear, refactorizar y validar notebooks reproducibles desde templates. Lo consumen `athena-feature-engineer`, `ml-modeling-lab` y, para ejemplos de consumo, `feature-store-explorer`. No representa una etapa del MLLC.

### 4.4 `s3-persistence-explorer`

**Fuente:** [`s3-persistence-explorer/SKILL.md`](../../.agents/skills/s3-persistence-explorer/SKILL.md)

Realiza forensics read-only sobre la persistencia de pipelines de SageMaker. Recibe ambiente, proyecto, artefacto, fecha o síntoma. Devuelve URIs verificadas, layouts observados, comparaciones entre runs y descargas locales opcionales. Nunca escribe en S3.

Su relación con `sagemaker-mlops-pipeline` es bidireccional: inspecciona el estado material de pipelines existentes; el skill de MLOps conserva la responsabilidad de construir o modificar el pipeline.

## 5. Cadena de artefactos y autoridad

```mermaid
flowchart TB
  eda[SCOUT / REPORT / QUERIES] --> uSql[universo_*.sql]
  eda --> uLog[UNIVERSE_LOG.md]
  uSql --> fSpec[FEATURE_SPEC.md]
  uLog --> fSpec
  fSpec --> fSql[features_fuente.sql]
  fSpec --> fCatalog[FEATURE_CATALOG.md]
  fSql --> recipe[receta SQL data_prep]
  fCatalog --> recipe
  uSql --> recipe
  recipe --> matrix[train / validation / scoring]
  matrix --> mSpec[MODELING_SPEC.md]
  mSpec --> experiments[EXPERIMENTS_LOG + RESULT.md]
  experiments --> leader[modelo líder]
  leader --> dag1[DAG-1 training]
  recipe --> dag1
  uSql --> dag1
  dag1 --> s3[S3 + MLflow]
  s3 --> dag2[DAG-2 inference]
  dag2 --> predictions[predicciones en lake]
  predictions --> dag3[DAG-3 monitoring]
  predictions --> delivery[Delivery opcional]
```

| Artefacto | Productor | Consumidor | Función de autoridad |
| --- | --- | --- | --- |
| `SCOUT.md`, `REPORT.md`, `QUERIES.md` | Athena Lake Explorer | Universe y análisis posteriores | Evidencia de fuentes y consultas |
| `universo_*.sql` | Universe Builder | Features, data prep, DAG-1/DAG-2 | Población, grano y tiempo |
| `UNIVERSE_LOG.md` | Universe Builder | Features y data prep | Decisiones y ejecuciones del universo |
| `FEATURE_SPEC.md` | Feature Engineer | Data Prep | Contrato del conjunto de features |
| `FEATURE_CATALOG.md` | Feature Engineer | Data Prep, Modeling | Semántica y estado de features aprobadas |
| `features_<fuente>.sql` | Feature Engineer | Data Prep | Cálculo as-of reusable |
| `DATA_PREP_SUMMARY.md` | Dataset Builder | Modeling y MLOps | Contrato vivo de ensamblado |
| `DATA_PREP_LOG.md` | Dataset Builder | Auditoría y reproducciones | Historial append-only |
| Exports train/validation/scoring | Dataset Builder | Modeling | Matrices materializadas |
| `MODELING_SPEC.md` | Modeling Lab | Experimentos | Criterio previo de evaluación |
| `EXPERIMENTS_LOG.md` | Modeling Lab | Modeling y MLOps | Historial y modelo líder |
| Modelo y transformadores | DAG-1 | DAG-2/DAG-3 | Artefactos de ejecución |
| Predicciones | DAG-2 | Lake, monitoreo, Delivery | Resultado de inferencia |
| Reportes de drift/performance | DAG-3 | Operación | Estado observable del modelo |

La autoridad no está concentrada en un único archivo. Se distribuye entre SQL versionado, documentos resumen, logs append-only, matrices exportadas, configuración del pipeline y artefactos persistidos en S3/MLflow/lake.

## 6. Tiempo, grano y prevención de leakage

Tres conceptos conectan las etapas:

1. **Grano**: la unidad única de cada dataset. El universo fija `<id_entidad>, fecha_corte`; las fuentes deben agregarse o alinearse a ese grano.
2. **Fecha de corte**: instante desde el cual se simula el conocimiento disponible. Las features deben ser calculables as-of ese momento.
3. **Horizonte del target**: ventana futura en la que se observa el resultado. No debe contaminar las features disponibles al corte.

La estrategia de validación temporal nace en Universe Builder, condiciona el ensamblado de data prep, se fija en `MODELING_SPEC.md` y debe mantenerse en la evaluación y el monitoreo. Los gates de data prep comprueban duplicados, splits, overlap y parity antes del modelado.

## 7. Estados observables

Los skills no definen una máquina de estados única. Los estados se observan en los artefactos:

| Dominio | Estados o transiciones observables | Registro |
| --- | --- | --- |
| Investigación Athena | pregunta rápida o investigación persistida | conversación o carpeta de investigación |
| Universo | definición, SQL generado, ejecución/validación registrada | SQL + `UNIVERSE_LOG.md` |
| Feature candidata | explorada, descartada o aprobada para harvest | PROBE + catálogo/spec |
| Matriz | ensamblada, validada, exportada | summary, log y exports |
| Experimento | especificado, ejecutado, comparado; líder actual | `MODELING_SPEC.md`, `RESULT.md`, `EXPERIMENTS_LOG.md` |
| Run de pipeline | training, inference o monitoring identificado por `run_id` | Airflow, S3, MLflow y outputs del lake |
| Serving | plan, cambios dbt/DAG, aprobaciones, endpoint validado | plan, repositorios y Delivery Request |

Los documentos llamados `LOG` son append-only en Universe, Data Prep y Modeling. Los llamados `SUMMARY` funcionan como contrato vivo del estado vigente cuando el productor los define.

## 8. Fronteras de sistemas

| Sistema | Uso dentro de los skills | Tipo de acceso descrito |
| --- | --- | --- |
| Athena | EDA, mediciones, universe/features/data prep, validación de tablas | Lectura y ejecución de SQL validado |
| SageMaker Feature Store | Descubrimiento y consumo de features existentes | Exploración read-only en `feature-store-explorer` |
| S3 | Persistencia de datasets, modelos, transformadores, scores y reportes | Escritura por pipelines; forensics read-only por explorer |
| Airflow/MWAA | Orquestación de DAG-1, DAG-2 y DAG-3 | Configuración y ejecución de pipelines |
| SageMaker Processing/Batch Transform | Procesamiento, entrenamiento/inferencia según task | Ejecución administrada por DAGs |
| MLflow | Registro de runs, métricas y modelos | Escritura/consulta desde el pipeline |
| Data lake downstream | Publicación de predicciones y datasets | Salida de inferencia |
| dbt / ae_external_data | Preparación de tabla externa para Delivery | Cambios versionados en repositorios |
| MongoDB / DreamCore | Serving realtime interno | Destino y API de Delivery |

## 9. Nombres, aliases y elementos no ejecutables

### 9.1 Feature Engineer

El directorio [`athena-feature-explorer`](../../.agents/skills/athena-feature-explorer/) contiene un `SKILL.md` cuyo nombre es `athena-feature-engineer`. El directorio conserva “explorer”; el ciclo y los handoffs usan “engineer”. Es un alias físico, no dos etapas.

### 9.2 Universe Builder

[`universe-builder/SKILL.md`](../../.agents/skills/universe-builder/SKILL.md) y [`training-universe-builder/SKILL.md`](../../.agents/skills/training-universe-builder/SKILL.md) declaran `training-universe-builder` y contienen el mismo contrato sustantivo. El nombre usado por el ciclo es `training-universe-builder`; hay dos directorios físicos para ese nombre.

### 9.3 Scoring Event Organizer

[`scoring-event-organizer/docs/skill-scoring-eventos-design.md`](../../.agents/skills/scoring-event-organizer/docs/skill-scoring-eventos-design.md) describe un posible organizador de eventos de scoring y artefactos como `evento.md`, `universo_<evento>.sql` y `target_<evento>.sql`. El directorio no contiene `SKILL.md`; el propio diseño conserva la creación del skill como trabajo pendiente. Es un diseño embrionario, no una etapa ejecutable del ciclo actual.

### 9.4 Feature Store Builder

[`feature-store-builder/README.md`](../../.agents/skills/feature-store-builder/README.md) y [`feature-store-builder/SPEC.md`](../../.agents/skills/feature-store-builder/SPEC.md) describen un gestor para instalar o actualizar skills. No contiene un `SKILL.md` funcional de construcción de Feature Store. Es infraestructura del catálogo de skills, no una etapa MLLC.

### 9.5 Scoring Documentation

El directorio [`scoring-documentation`](../../.agents/skills/scoring-documentation/) registra el skill `documentacion-analisis`. Documenta pares `.sql` y `<STEM>_SQL.md`; no aparece en los handoffs del ciclo MLLC. Es soporte genérico de documentación SQL.

## 10. Inconsistencias observables entre contratos

Esta sección registra diferencias presentes en las fuentes. No implica una recomendación.

1. **Manifest histórico y nombres actuales.** [`feature-store-builder/manifest.yml`](../../.agents/skills/feature-store-builder/manifest.yml) cataloga slugs como `athena-explorer`, `universe-builder`, `athena-feature-explorer`, `scoring-event-organizer` y `scoring-documentation`. Los nombres declarados actualmente son `athena-lake-explorer`, `training-universe-builder`, `athena-feature-engineer`, ninguno para Scoring Event Organizer y `documentacion-analisis`. El manifest tampoco enumera varios skills presentes del tramo MLOps y soporte.
2. **Modo Athena llamado FULL.** Feature Engineer solicita `FULL` para harvest. Athena Lake Explorer solo define `QUICK` e `INVESTIGATION`; `FULL` no aparece como modo de ese skill.
3. **Referencia `infra.md`.** Universe Builder, Feature Engineer y material de Data Prep enlazan `athena-lake-explorer/reference/infra.md`. El archivo físico disponible se llama [`infrastructure.md`](../../.agents/skills/athena-lake-explorer/reference/infrastructure.md).
4. **Layout canónico y fallbacks.** Scaffold fija `model_dev/01_eda` a `05_modeling`. Universe Builder y Modeling Lab conservan fallbacks bajo `attachments/` cuando no existe esa estructura.
5. **`UNIVERSE_SUMMARY.md`.** Feature Engineer y Dataset Builder lo aceptan o esperan como entrada, y el workflow del scaffold lo enumera. Universe Builder declara como outputs los tres SQL y `UNIVERSE_LOG.md`, sin declarar la creación de `UNIVERSE_SUMMARY.md`.
6. **Handoff ante EDA ausente.** Universe Builder menciona Athena Lake Explorer o Feature Engineer para scouting inicial. Feature Engineer, a su vez, requiere un universo existente y devuelve a Universe Builder si falta. Esa alternativa no sigue el orden principal EDA → universo → features.
7. **Dependencias del manifest.** Los `depends_on` del manifest están vacíos, mientras los `SKILL.md` expresan delegaciones y handoffs concretos.

## 11. Invariantes del flujo documentado

1. El scaffold organiza el ciclo, pero no ejecuta sus etapas sustantivas.
2. Athena Lake Explorer conserva la mecánica read-only de Athena; los skills consumidores conservan sus decisiones semánticas.
3. El universo precede al cálculo de features y fija grano, target y `fecha_corte`.
4. Una feature para modelado debe poder reconstruirse con información disponible al corte.
5. La receta de data prep debe preservar paridad entre entrenamiento, validación y scoring.
6. El spec de modelado precede a la comparación de experimentos.
7. El log de experimentos identifica un líder reproducible antes del handoff a MLOps.
8. Training, inference y monitoring son DAGs separados con artefactos compartidos mediante persistencia.
9. S3 Persistence Explorer no modifica la persistencia que inspecciona.
10. Feature Store Explorer no publica ni rellena Feature Groups.
11. Delivery recibe una tabla ya ingerida; no sustituye el pipeline que produce las predicciones.
12. Los logs append-only y los summaries vivos cumplen funciones distintas.

## 12. Límites del estado investigado

Este corte describe los contratos disponibles en el árbol local de skills al momento de la investigación. Un `SKILL.md` es un protocolo para agentes, no una garantía programática de que todos sus pasos ocurran. Los scripts deterministas mencionados cubren operaciones acotadas dentro de esos protocolos.

El mapa no incorpora skills generales de ingeniería de software, escritura, arquitectura o gestión que no aparecen en los handoffs MLLC. `feature-builder` y `feature-store-explorer` se documentan porque alimentan el trabajo de features; no reemplazan al responsable canónico de `03_features`. `export-delivery-guide` se incluye como serving opcional porque puede consumir predicciones publicadas, aunque su dominio también admite tablas ajenas a ML.

Las diferencias de nombres, archivos esperados y fallbacks se registran como propiedades observadas de las fuentes actuales. Este documento no define un estado futuro del framework.
