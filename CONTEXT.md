# Contexto de dominio: ciclo de vida de machine learning

## Propósito

Este repositorio define y construye MLLC, un producto autónomo para organizar trabajo asistido a lo largo del ciclo de vida de machine learning. El dominio actual se reconstruye a partir de los skills locales que organizan el trabajo desde la exploración de datos hasta la operación y, opcionalmente, el serving.

El estado detallado, las fuentes y las inconsistencias observadas están en [`research/mllc-skills-current-state.md`](research/mllc-skills-current-state.md). El checkout `pr-coe-genai-spec-kitti/` es una referencia externa de procedencia y prior art; no es el repositorio propietario ni una dependencia inicial de MLLC.

El producto MLLC cubre desde un PRD hasta una solución definitiva evaluada o un cierre explícito sin solución y, opcionalmente aguas abajo, el deployment de esa solución en las estructuras MLOps. Deployment es la 7ª etapa, opcional, incorporada por [`ADR-0005`](docs/adr/0005-etapa-de-deployment-mllc.md); la operación continua del modelo desplegado queda fuera de su primera frontera. Su autonomía, y la posibilidad de adoptar selectivamente una capacidad externa solo ante un caso concreto, están fijadas en [`ADR-0002`](docs/adr/0002-mllc-producto-autonomo.md).

## Mapa del dominio

```text
EDA
  → universo y target
  → features
  → data preparation
  → modelado
  → entrenamiento productivo
  → inferencia
  → monitoreo
  → serving opcional
```

Las flechas expresan una pipeline lineal de conocimiento, no una ejecución automatizada de punta a punta. Cada etapa es una sesión de trabajo dirigida por el Data Scientist: el agente realiza el trabajo pesado, el Data Scientist evalúa el resultado y su análisis, y decide cómo continuar. Una decisión puede hacer necesario volver a una etapa anterior y revisar resultados posteriores.

El flujo entre etapas y la ubicación de los artefactos de cada etapa los decide el framework MLLC, no las skills; MLLC reemplaza el rol orquestador que tenía `model-dev-scaffold`, según [`ADR-0011`](docs/adr/0011-catalogo-de-skills-de-referencia-propiedad-de-mllc.md).

## Áreas y responsables actuales

| Área | Responsabilidad | Skill responsable |
| --- | --- | --- |
| EDA | Producir evidencia reproducible sobre datos de Athena | `athena-lake-explorer` |
| Universo | Definir población, target, tiempo y splits | `training-universe-builder` |
| Features | Evaluar y cosechar features as-of | `athena-feature-engineer` |
| Data preparation | Ensamblar y validar matrices de train/validation/scoring | `modeling-dataset-builder` |
| Modelado | Fijar el spec, ejecutar experimentos y seleccionar una solución definitiva | `ml-modeling-lab` |
| MLOps | Productivizar training, inference y monitoring | `sagemaker-mlops-pipeline` |
| Serving | Exponer una tabla ingerida mediante Delivery/DreamCore | `export-delivery-guide`, opcional |

`athena-lake-explorer` también presta la mecánica de consulta Athena a otros responsables. `feature-store-explorer`, `feature-builder`, `feature-constructor`, `feature-selection`, `notebook-report` y `s3-persistence-explorer` son soportes del ciclo, no etapas que sustituyan a los responsables de la tabla.

## Glosario

### Pipeline MLLC asistida

Secuencia ordenada de capacidades desde la definición del problema hasta la selección de una solución definitiva evaluada o un cierre explícito sin solución. Es lineal por sus dependencias de conocimiento, pero no se ejecuta en una sola corrida: el Data Scientist conduce cada etapa y el agente lo asiste con ejecución, análisis y registro.

### Iniciativa de modelado

Contrato conciso destilado de un PRD que conecta una necesidad de negocio con el trabajo de model development. Conserva el objetivo, la decisión o resultado que se busca habilitar, el alcance conocido y las incertidumbres que deben resolverse durante el ciclo. Es un contrato evolutivo: cada etapa puede completar o precisar su contenido sin reescribir el PRD como si siempre hubiera contenido esas decisiones.

### Constitución base MLLC

Carta normativa, estable y versionada del producto MLLC. Gobierna proceso y gobernanza transversales sin imponer checklists, métodos estadísticos ni decisiones propias de una etapa. Se combina con la constitución local del proyecto y no se edita silenciosamente para adaptar cada iniciativa.

### Constitución local del proyecto MLLC

Capa normativa que ajusta el producto MLLC al contexto y las restricciones transversales de un proyecto. Prevalece en su ámbito sobre herramientas y condiciones locales, pero no sustituye las garantías de proceso y gobernanza de la constitución base.

### Constitución efectiva MLLC

Composición de la constitución base MLLC y la constitución local del proyecto. Gobierna todo el ciclo. Cuando sus capas parecen competir, la base prevalece en proceso y gobernanza y la local en contexto, restricciones y tooling del proyecto. Los cambios que alteran el comportamiento de forma importante requieren una explicación previa de impacto, confirmación explícita del Data Scientist y una enmienda versionada. La autoridad y precedencia vigentes se registran en [`ADR-0001`](docs/adr/0001-autoridad-constitucional-mllc.md).

### Contrato de etapa

Autoridad específica de una etapa de la pipeline MLLC. Define su propósito, entradas, resultado esperado, invariantes y decisiones materiales reservadas al Data Scientist. Especializa la constitución efectiva sin competir con ella y delega al agente las decisiones operativas o banales.

### Golden rule MLLC

Práctica evolutiva de Data Science, estadística o ML aplicable a una etapa y contexto determinados. Su fuerza puede ser bloqueante, alerta o sugerencia. Una regla bloqueante pausa el flujo en el punto afectado hasta que el Data Scientist decide cómo resolverla; una alerta comunica una condición importante sin interrumpir automáticamente; una sugerencia orienta sin afectar el flujo. Cada regla es atómica, versionada y contextual, con identidad estable, y declara el mecanismo más barato que preserve validez: check determinista, atestación o discusión. La fuerza no la asigna quien verifica: proviene del catálogo del proyecto por identidad y versión de la regla, y el núcleo la aplica. Es contorno: no reemplaza ni reformatea los chequeos propios de una skill, que siguen siendo metodología de la skill.

### Catálogo de golden rules

Datos del proyecto —no código del núcleo— que declaran las golden rules disponibles y la fuerza por defecto de cada una. Cada entrada tiene identidad, versión, aplicabilidad (etapa y contexto), mecanismo, un estado `draft` o `active` y su enunciado en prosa, que viaja en el contexto de la etapa. Cambiar el sentido de una regla es una versión nueva; corregir su redacción no. Una versión nueva reemplaza a la anterior en el contexto de la etapa: para cada identidad solo viaja la versión más alta del catálogo, sea cual sea su estado, y la anterior puede conservarse como historia o borrarse (sigue resolviendo por identidad y versión). Subir de versión sin promover deja la regla en `sugerencia` hasta que el Data Scientist la promueva. El núcleo no incorpora reglas propias; MLLC siembra un catálogo de referencia con todas sus reglas en `draft`, que el proyecto adopta, edita o promueve. Una regla `draft` es evaluable pero nunca bloquea, cualquiera sea su fuerza por defecto.

### Configuración del proyecto MLLC

Datos del proyecto que ajustan MLLC a una iniciativa: el binding de skills, el catálogo de golden rules y la constitución local. Se siembran una vez y nunca se pisan al reprovisionar. No son estado canónico: no se registran en el journal. Se editan asistidos por el agente, que redacta con el Data Scientist, confirma y valida; el panel de seguimiento no los modifica.

### Verificador de golden rule

Skill, script, herramienta, atestación o discusión que evalúa una golden rule y devuelve un resultado estructurado con evidencia proporcional: identidad y versión de la regla, mecanismo usado, aplicabilidad y un resultado (`cumple`, `no cumple`, `no aplica` o `evidencia insuficiente`). El verificador reporta lo que observó; nunca declara ni eleva la fuerza. Un fallo o una salida no confiable se normaliza como `evidencia insuficiente`, que en una regla bloqueante impide aceptar igual que un `no cumple` —la ausencia de evidencia no produce un verde artificial—, según [`ADR-0006`](docs/adr/0006-nucleo-determinista-y-frontera-de-mutacion-mllc.md).

### Fuerza efectiva

La fuerza que el núcleo resuelve para una evaluación concreta a partir del catálogo, por identidad y versión de la regla. Es la única autoridad sobre la fuerza: el verificador no puede inventarla ni cambiarla en ninguna dirección. Solo una regla `active` con fuerza efectiva bloqueante y resultado `no cumple` o `evidencia insuficiente` marca el resultado afectado como que requiere revisión —reutilizando el mismo mecanismo que una sustitución— e impide cerrar su etapa hasta que el Data Scientist lo resuelva, sin congelar el resto del trabajo.

### Resultado de etapa

Resultado proporcional que presenta los fundamentos, implicaciones y limitaciones relevantes para una decisión. El cierre de la etapa requiere que el Data Scientist lo acepte, lo acepte condicionalmente, lo devuelva para revisión o lo descarte; el éxito técnico por sí solo no cierra la etapa. La aceptación explícita no convierte las decisiones operativas o banales de la ejecución en puntos de aprobación humana. Una vez registrado, su sobre y sus referencias son inmutables; una corrección crea otra revisión. En V1 esta garantía no preserva ni verifica el contenido ubicado detrás de una referencia, según [`ADR-0006`](docs/adr/0006-nucleo-determinista-y-frontera-de-mutacion-mllc.md).

### Camino vigente

Secuencia de resultados vigentes que actualmente alimenta la pipeline. El camino es único en la primera versión, pero su historia es acumulativa: resultados candidatos, descartados o deprecados se conservan y pueden retomarse sin borrar el avance anterior.

### Ciclo de vida de machine learning (MLLC)

Secuencia de trabajo que conecta evidencia de datos, definición de la población, construcción de variables, preparación de matrices, experimentación, productivización y operación del modelo. El ciclo actual no está representado por una única máquina de estados; se observa mediante artefactos y handoffs.

### Proyecto de model development

Repositorio donde el Data Scientist conduce una iniciativa MLLC. Su layout de artefactos de etapa lo fija el framework, no una estructura de carpetas sembrada de antemano.

### EDA

Investigación reproducible de fuentes, schemas, distribuciones, cardinalidades, relaciones y calidad de datos. Athena Lake Explorer distingue respuestas rápidas de investigaciones persistidas con consultas y reporte.

### Universo

Spine de entidades elegibles en fechas de corte determinadas. Su grano contractual es `<id_entidad>, fecha_corte`. Es la base sobre la que se alinean target y features.

### Entidad

Objeto sobre el que se realiza una predicción, identificado por `id_entidad` o una clave equivalente.

### Población elegible

Conjunto de entidades que cumplen las condiciones de entrada al universo en una fecha de corte.

### Grano

Combinación de columnas que identifica de forma única una fila. El universo fija el grano temporal; las demás fuentes deben alinearse o agregarse a él.

### Fecha de corte

Instante que representa qué información estaba disponible para construir una observación. Se usa para reproducir el conocimiento disponible al momento de la decisión.

### Snapshot

Materialización o vista del universo y sus variables para una fecha de corte. Puede formar parte de train, validation o scoring.

### Target

Resultado que el modelo intenta predecir. Su contrato incluye evento, tipo, ventana u horizonte y reglas de observación.

### Horizonte del target

Intervalo posterior a la fecha de corte en el que se observa el resultado. Se distingue de las ventanas históricas usadas para calcular features.

### Universo de entrenamiento

Observaciones históricas elegibles con target disponible, usadas para ajustar el modelo.

### Universo de validación

Observaciones reservadas para estimar desempeño fuera de la muestra, respetando la estrategia temporal declarada.

### Universo de predicción o scoring

Observaciones elegibles para inferencia. Mantiene el grano y la fecha de corte, pero no depende de un target futuro disponible.

### Estrategia de validación temporal

Regla que separa entrenamiento y evaluación en el tiempo. Incluye holdout temporal, ventanas deslizantes, ventanas expansivas y backtesting cuando así se define.

### Señal

Hipótesis sobre información que podría ayudar a la decisión. En el vocabulario propio del producto MLLC se distingue de su representación calculable, la feature; esta distinción no se presupone como terminología universal. Una señal puede originar varias features y se conserva en un backlog local a la iniciativa o proyecto.

### Feature

Representación calculable de una señal o de una justificación técnica explícita. Tiene nombre, semántica, fuente, grano, disponibilidad relevante, ventana de cálculo y tratamiento de ausencia cuando corresponde. Habilitarla para Dataset no demuestra que aporte al modelo.

### Feature as-of

Feature calculable usando únicamente información legítimamente disponible en la frontera de observación. Cuando existe tiempo, distingue el timestamp del evento de su disponibilidad real y declara ventana, cutoff y retraso conocido; su cálculo debe preservar esa restricción.

### Leakage

Uso directo o indirecto de información que no estaba disponible en la frontera de observación, o que revela el resultado durante la construcción de features o la validación. Una asociación anormal con el target es una sospecha que requiere investigación, no prueba suficiente por sí sola.

### Feature candidata

Representación concreta todavía bajo especificación, construcción o auditoría. Puede provenir del conocimiento del Data Scientist, propuestas del agente, el data lake o una Feature Group existente.

### Feature habilitada

Feature cuyo cálculo es reproducible, conserva el grano, respeta la frontera de información y cuenta con evidencia técnica suficiente para entrar a Dataset y experimentación. Todavía puede resultar redundante, inestable o sin aporte predictivo durante Modeling.

### Familia de features

Conjunto generado por un mismo mecanismo, fuente y plantilla de cálculo. Un manifiesto enumera sus miembros concretos, por ejemplo las combinaciones de métricas, ventanas y agregaciones, para permitir auditoría en lote y decisiones por familia o miembro.

### Feature Group

Unidad publicada en SageMaker Feature Store. Puede ofrecer acceso online u offline. `feature-store-explorer` la inspecciona de forma read-only. Consumir literalmente una feature compatible cuenta como reutilización; transformarla o combinarla produce una feature local derivada.

### Probe de features

Evaluación proporcional de una candidata o familia. Todas las features concretas reciben una auditoría básica en lote; cálculos complejos, riesgos, anomalías y apuestas principales reciben probes profundos. Las pruebas target-aware son diagnósticas y no sustituyen la selección predictiva de Modeling.

### Harvest de features

Materialización local del contrato de features habilitadas, sus fuentes, catálogo, manifiestos y cálculos reutilizables. No publica aprendizaje a un catálogo global ni afirma utilidad predictiva.

### Bloque de features

Cálculo reproducible de variables desde una fuente, alineado con la observación o universo aplicable. Puede agrupar una familia y expandirse a sus features concretas, o traer una sola feature. Lo que lo hace ensamblable no es cuántas columnas trae sino su forma: parte del universo y preserva sus filas, devuelve la entidad, la fecha de corte y sus features, no duplica claves y respeta el as-of.

### Selección de features

Reducción del conjunto de features en dos tiempos. El **filtrado básico**, sin mirar el target, cierra la etapa de features: descarta por cobertura, varianza casi nula, leakage o redundancia. La **selección predictiva**, que mira el target, pertenece a Modeling y corre dentro del esquema de validación del laboratorio, porque seleccionar con el target fuera de ese esquema sesga la estimación, y queda registrada como un experimento más del linaje. Qué familias explorar, en qué orden y con qué método seleccionar se decide con el Data Scientist en cada iniciativa, no con un checklist fijo.

### Dataset de experimentación

Revisión identificada y reproducible que combina observaciones, variables, particiones, esquema y procedencia para que Modeling pueda ejecutar comparaciones válidas. El contrato admite representaciones tabulares, secuencias, pares de ranking, series, grafos u otras variantes; la matriz de modelado es su variante tabular. Dataset materializa la estrategia de evaluación vigente y prepara transformaciones, pero cualquier ajuste aprendido sobre los datos pertenece a Modeling.

### Revisión de dataset

Identidad lógica de un dataset de experimentación. Queda determinada por las revisiones de sus entradas, la receta, los parámetros, el esquema lógico y la asignación de particiones. Una exportación adicional de la misma revisión es otra materialización, no otra revisión.

### Manifiesto de revisión de dataset

Fuente de verdad de una revisión de dataset. Enlaza inputs, receta versionada, parámetros, esquema, particiones, controles ejecutados y materializaciones. Permite reproducir qué se ejecutó sin tratar un archivo exportado o la receta aislada como autoridad suficiente.

### Materialización de dataset

Representación consumible de una revisión mediante snapshot, tabla, vista versionada, archivos u otro medio estable. Varias materializaciones pueden compartir la misma identidad lógica. Una consulta sobre fuentes mutables sin versión o snapshot no basta para reproducir una revisión.

### Alcance experimental

Límite declarado de la evidencia de una revisión de dataset, por ejemplo población, período, fuentes o cobertura. Una revisión parcial puede sostener experimentos dentro de ese alcance; ampliarlo crea otra revisión y obliga a reevaluar qué conclusiones siguen siendo comparables.

### Matriz de modelado

Variante tabular del dataset de experimentación, ensamblada con claves del universo, features y target cuando corresponde. Puede materializarse para train, validation o scoring.

### Receta de data preparation

Transformación parametrizada que une universo y bloques de features, aplica controles y produce matrices con el mismo contrato de esquema.

### Paridad train–inference

Propiedad por la que entrenamiento, validación y scoring comparten el mismo esquema lógico de inputs, con nombres, semántica, tipos compatibles y orden determinista. Scoring puede omitir el target. Diferencias declaradas entre variantes o particiones no rompen la paridad.

### Sampling

Regla explícita para seleccionar o reducir observaciones. Si define la población experimental o reduce de forma persistente una partición, pertenece a Dataset y crea una revisión nueva con método, semilla y pesos cuando apliquen. Un subsampling temporal para acelerar una ejecución pertenece a Modeling y se registra en el experimento sin cambiar el dataset base.

### Gate de integridad

Conjunto de comprobaciones que protege la validez del dataset antes de Modeling. Bloquea contradicciones con el contrato de observación, identidad o grano inválidos, target incoherente cuando aplica, overlap prohibido, leakage confirmado, esquema no consumible y falta de una receta reproducible. Missingness, balance, representatividad, volumen y drift se presentan como evidencia y solo bloquean por imposibilidad material, una golden rule aplicable o una decisión local.

### Spec de modelado

Contrato evolutivo que registra cómo se interpretan y comparan los experimentos. Antes de la primera comparación requiere objetivo o target, unidad de observación, esquema de validación y una métrica primaria al menos provisional; métricas diagnósticas, criterios de suficiencia y restricciones pueden completarse cuando pasen a afectar una decisión. Si falta información, el copiloto pregunta para completarla sin convertir la spec en un bloqueo automático; si el Data Scientist decide avanzar, distingue la evidencia exploratoria o no comparable.

### Copiloto de Modeling

Rol del agente durante Modeling. El Data Scientist propone cada experimento y conserva el control de la dirección; el agente organiza la secuencia, implementa y ejecuta el código solicitado, registra la evidencia y puede ofrecer sugerencias acotadas. Resuelve detalles operativos cuando puede, pero consulta al Data Scientist ante decisiones materiales. Antes de una corrida claramente larga, por ejemplo una búsqueda amplia sobre un dataset grande, advierte que puede tardar y consulta si debe iniciarla. Ejecuta los diagnósticos pedidos o ya incluidos en la spec; ante una señal sospechosa, puede sugerir un análisis concreto, pero no lanza baterías autónomas. No inicia experimentos ni optimiza métricas por cuenta propia.

### Baseline

Solución reproducible contra la cual pueden compararse cambios posteriores. Suele ser el primer experimento cuando existe un comparador útil, pero no es un requisito para ejecutar lo que propone el Data Scientist. Puede ser una regla, heurística, referencia estadística o modelo simple, y el Data Scientist puede seleccionarla como solución definitiva.

### Experimento

Hipótesis o pedido explícito del Data Scientist que agrupa una o más ejecuciones técnicas identificables. Puede plantear, por ejemplo, probar una familia de modelos o combinar un modelo con una transformación determinada. Reintentos, variaciones de hiperparámetros, búsquedas solicitadas y cambios menores que preservan la hipótesis pertenecen al mismo experimento. Una hipótesis materialmente distinta inicia otro experimento. Todo intento, incluso si falla, forma parte de la evidencia registrada.

### Linaje experimental

Relación explícita entre un experimento y otro que modifica o extiende. Es opcional: una hipótesis independiente no recibe un ancestro artificial y la mera reutilización de código común no crea linaje.

### Run de Modeling

Ejecución reproducible de un experimento. Un experimento puede contener varios runs por reintentos, semillas, ajustes o búsquedas solicitadas sin cambiar de identidad.

### Trial

Configuración evaluada dentro de una búsqueda perteneciente a un run de Modeling. Cada trial conserva estado y resultados suficientes para ordenar lo ocurrido dentro del experimento.

### Resultado representativo de experimento

Run o trial válido que resume un experimento según el criterio indicado por el Data Scientist. Cuando el criterio es inequívoco, el copiloto identifica mecánicamente al ganador. Si el resultado es comparable, entra al ranking vigente; todavía se distingue de la solución definitiva.

### Registro de experimentos

Historia ordenada con un resumen por experimento y el detalle enlazado de sus runs, búsquedas, trials, fallos y artefactos. Mantiene el índice general breve sin perder la evidencia técnica de cada hipótesis.

### Estado técnico de experimento

Hecho registrado por el copiloto sobre la ejecución: pendiente, ejecutando, completado, fallido o cancelado. Se mantiene separado de la decisión del Data Scientist sobre qué hacer con el resultado.

### Disposición de experimento

Decisión del Data Scientist que mantiene un experimento vigente, lo designa líder, lo descarta o lo considera reemplazado. El copiloto puede recomendar una disposición, pero no borra la evidencia ni convierte una recomendación en decisión.

### Cohorte de comparación

Conjunto de experimentos comparables bajo las mismas revisiones de spec y dataset, protocolo de evaluación y definición de la métrica aplicable. Los experimentos históricos de otra cohorte se conservan, pero no participan del ranking vigente sin ser reevaluados bajo la cohorte actual.

### Resultado no comparable

Evidencia experimental que se conserva, pero queda fuera del ranking y de la promoción automática por falta de una spec suficiente, pertenencia a otra cohorte o invalidez comprobada, como leakage o particiones incorrectas. Esta clasificación factual no impide que el Data Scientist decida qué hacer después.

### Ablation

Experimento que elimina o modifica componentes del pipeline o subconjuntos de features para observar su aporte.

### Estudio Optuna

Búsqueda reproducible de hiperparámetros solicitada por el Data Scientist con espacio, criterio y alcance identificados. Sus trials pertenecen al experimento cuya hipótesis se está probando; un baseline previo puede aportar contexto, pero no es un requisito universal.

### Evaluación iterativa

Medición usada durante Modeling para comparar candidatos y orientar nuevas decisiones. Se distingue de la evaluación terminal porque puede consultarse repetidamente durante la búsqueda.

### Evaluación terminal

Medición de una solución candidata sobre un dataset evaluador identificado al cerrar una revisión de Modeling. Normalmente usa un test o holdout reservado hasta el final. Si falta al momento de seleccionar una solución, el copiloto pregunta si debe ejecutarla y no la inicia por cuenta propia. El Data Scientist puede cerrar con la evaluación existente; la ausencia de una evaluación separada o cualquier consulta anticipada del evaluador queda registrada como limitación sin impedir el cierre.

### Solución evaluada

Heurística, baseline o modelo aprendido cuya ejecución acordada sobre un dataset evaluador identificado produjo las métricas solicitadas. Describe evidencia obtenida: no implica suficiencia, aprobación, liderazgo ni superioridad.

### Ranking métrico

Orden factual y automático de los resultados representativos comparables según la métrica y revisión vigentes del spec. Permanece separado de cualquier override del líder y de la selección de una solución definitiva.

### Líder vigente

Referencia predeterminada para continuar Modeling. Desde el primer resultado comparable, el copiloto promueve al primer puesto del ranking y mantiene siempre un líder. El Data Scientist puede elegir otro resultado evaluado; ese override persiste hasta que lo retire y su divergencia del ranking queda registrada. Al abrir una cohorte nueva, el líder anterior permanece como referencia provisional fuera del ranking hasta que exista un resultado comparable en la nueva cohorte. Antes del primer resultado comparable todavía no existe líder.

### Criterio de parada de Modeling

Decisión exclusiva del Data Scientist sobre cuándo dejar de proponer experimentos. El copiloto puede señalar evidencia como falta de mejoras, costo creciente, objetivo alcanzado o una limitación persistente, pero no inicia, detiene ni prolonga la iteración por cuenta propia.

### Solución definitiva

Solución evaluada que el Data Scientist selecciona para cerrar la revisión vigente de Modeling. Puede ser una heurística, baseline o modelo aprendido, y puede reemplazarse en una revisión posterior sin borrar la historia anterior. Si se selecciona sin una evaluación terminal separada, el cierre conserva esa limitación.

### Cierre sin solución seleccionada

Cierre decidido por el Data Scientist cuando existe evidencia suficiente para decidir, pero no elige ningún candidato. Conserva la causa y la evidencia disponible, y no produce un handoff de modelo.

### Cierre inconcluso de Modeling

Cierre decidido por el Data Scientist sin solución definitiva porque falta evidencia o capacidad material. Conserva la evidencia obtenida, la causa y la etapa a la que convendría volver, pero no produce un handoff de modelo.

### Retorno desde Modeling

Decisión del Data Scientist de volver a una etapa responsable cuando la evidencia experimental cuestiona features, dataset, target u otro contrato anterior. El copiloto explica el hallazgo y sugiere el destino; las nuevas revisiones abren las cohortes correspondientes sin reinterpretar ni borrar los experimentos anteriores.

### Etapa de deployment

Séptima etapa de la pipeline MLLC, opcional y aguas abajo del cierre de Modeling, que productiviza una solución definitiva evaluada en las estructuras MLOps. Su prerrequisito obligatorio es un handoff de modelo: solo es alcanzable si Modeling cerró con una solución definitiva evaluada, porque los cierres sin solución seleccionada o inconcluso no producen handoff. "Modelo evaluado, no desplegado" es un estado final legítimo. Su contrato es abstracto y fino: declara la capacidad `desplegar` y delega el trabajo a la skill bindeada. Autoridad en [`ADR-0005`](docs/adr/0005-etapa-de-deployment-mllc.md).

### Capacidad `desplegar`

Slot abstracto que el contrato de la etapa de deployment declara. Se satisface con una familia de skills bindeadas por tipo de deployment, no con variantes de etapa. El binding de referencia de V1 es batch, vía `sagemaker-mlops-pipeline`; el binding real-time es una skill futura todavía no diseñada, y la exposición vía Delivery queda fuera de alcance.

### Artefacto de deployment

Entregable que el agente autora dentro de las estructuras MLOps a través de la skill bindeada, por ejemplo `config.yml` y scripts o queries de tasks para los DAGs de training, inference y monitoring. Es la parte del resultado de la etapa que el agente posee, distinta del despliegue productivo en sí, que ocurre fuera de su poder.

### Cierre por atestación

Forma de cierre de la etapa de deployment, en dos partes. Primero el agente autora los artefactos de deployment y el Data Scientist acepta el plan, lo que lleva el resultado a `aceptado`. El resultado pasa a `vigente` solo cuando el Data Scientist atesta que el despliegue externo —correr los DAGs productivos, probar, cutover, aprobaciones, todo fuera del poder del agente— ocurrió y quedó confirmado. Reusa el mecanismo de attestation con evidencia de las golden rules.

### Atestación de despliegue

Declaración del Data Scientist de que el despliegue externo ocurrió y quedó confirmado. Es la evidencia que promueve el resultado de deployment a `vigente` y queda registrada como parte de la unidad versionada inmutable; un redeploy posterior abre una revisión nueva.

### Run

Ejecución identificable de una tarea o pipeline. En persistencia se vincula con `run_id`, versión, proyecto y ambiente.

### Pipeline MLOps

Conjunto de DAGs y tareas configuradas para entrenamiento, inferencia y monitoreo mediante Airflow/MWAA y SageMaker.

### DAG-1: training

Pipeline que ingiere o construye datasets, aplica preprocessing, entrena, evalúa, persiste artefactos y registra resultados en MLflow.

### DAG-2: inference

Pipeline que construye el universo y la matriz de scoring, carga artefactos del modelo, genera predicciones y las publica en el lake.

### DAG-3: monitoring

Pipeline que calcula drift y performance, produce reportes y emite señales operativas o de reentrenamiento según su configuración.

### Artefacto de modelo

Representación persistida del modelo entrenado, por ejemplo un archivo `.joblib`, junto con los metadatos que permiten identificar su run.

### Transformador

Objeto persistido de preprocessing, por ejemplo un `.pkl`, requerido para reproducir exactamente la transformación durante inference.

### Persistencia

Layout de artefactos en S3 organizado por proyecto, versión, run y tarea o concern. Incluye datasets, modelos, transformadores, predicciones, métricas y reportes.

### Registro MLflow

Historial de runs, parámetros, métricas y modelos usado por el pipeline de entrenamiento.

### Drift

Cambio observado entre distribuciones de referencia y actuales. Forma parte del dominio de monitoreo y no equivale por sí solo a performance observada.

### Performance

Medición del comportamiento predictivo cuando existe target maduro para comparar predicciones con resultados.

### Predicción publicada

Salida de inference persistida en una tabla o dataset downstream para consumo analítico, operativo o de serving.

### Serving mediante Delivery

Exposición opcional de una tabla ingerida a una API interna mediante dbt, `ae_external_data`, DAGs de carga y exportación, MongoDB y DreamCore.

### Fuente de verdad

Artefacto que gobierna una parte del contrato. En el estado actual es distribuida: SQL para población y cálculos, specs para criterios, logs para historial, matrices para datos materializados, S3/MLflow para runs y el lake para predicciones.

### Summary vivo

Documento que refleja el contrato vigente de una etapa y puede actualizarse cuando cambia ese estado.

### Log append-only

Registro histórico al que se agregan entradas sin reescribir decisiones o ejecuciones anteriores. En MLLC el journal es el registro append-only canónico de resultados y decisiones; una skill no lleva un log de decisiones propio.

### Artefacto de etapa

Archivo que una etapa produce durante su trabajo, por ejemplo un reporte `.md`, un plot, un SQL o un export. Se distingue del resultado de etapa: el resultado es el sobre registrado en el journal y el artefacto es lo que ese resultado referencia por ubicación. Toda salida de la etapa se registra como referencia del resultado, con una descripción y la skill que la produjo, para que se sepa dónde está la información y de dónde vino. Un artefacto presente en el directorio de la etapa pero ausente de las referencias del resultado es un artefacto sin referenciar.

### Panel de seguimiento

Vista de solo lectura, independiente de cualquier harness, que deja seguir el estado de una iniciativa: el estado de cada etapa, las decisiones del Data Scientist, los resultados de etapa y sus artefactos. Nunca registra, decide ni cambia vigencia; el flujo se conduce desde el harness y el panel solo lo refleja.

### Handoff

Transferencia explícita de artefactos y autoridad entre dos etapas. No es solo una secuencia nominal: el consumidor requiere outputs concretos del productor.

### Skill nuclear

Skill responsable de una etapa canónica del ciclo.

### Skill de soporte

Skill que aporta una capacidad transversal —exploración de Feature Store, ideación, selección de features, reportes tipo notebook o forensics S3— sin asumir la autoridad completa de una etapa. Viaja con el catálogo de referencia: toda skill de soporte que un binding nombra se provisiona junto con las nucleares. Una skill de soporte de la que otras skills dependen es fundacional: se provisiona verbatim, sin ediciones, para no propagar un fork a cada dependiente, según [`ADR-0007`](docs/adr/0007-mecanismo-de-binding-de-skills-mllc.md).

### Agente

Agente de codificación LLM que opera dentro de un harness y realiza el trabajo pesado del ciclo bajo la dirección del Data Scientist. Investiga, ejecuta, analiza, registra y recomienda; decide lo operativo o banal entre checkpoints y consulta al Data Scientist ante decisiones materiales, reglas bloqueantes o cierres de etapa. No es el producto MLLC ni el humano que lo dirige.

### Harness de agentes

Entorno IDE o CLI que hospeda al agente y carga los comandos, skills y contexto de MLLC. MLLC es agnóstico del harness; su set compatible en la primera versión son Cursor, Kiro IDE, Kiro CLI y Copilot, con Kiro como referencia. La autoridad y el alcance vigentes de esta decisión se registran en [`ADR-0003`](docs/adr/0003-modelo-de-entrega-mllc.md).

### Asistente compatible

Un harness concreto del set soportado por MLLC. Es el término que se usa al hablar de un harness específico; "harness de agentes" es el concepto genérico.

### Adaptador de harness

Componente propiedad de MLLC que renderiza su superficie de entrega a los primitivos nativos de un harness (comandos, skills o reglas, y contexto). Es unidireccional y conserva un fallback: no crea una dependencia inversa ni permite que un harness gobierne el roadmap de MLLC, conforme a [`ADR-0002`](docs/adr/0002-mllc-producto-autonomo.md).

### Superficie de entrega

Conjunto canónico propiedad de MLLC —router, comandos de etapa, skills y contratos, context engine y layout de estado— nombrado de forma independiente del harness. Es la capa portable con nombres literales; su proyección al mecanismo nativo de cada harness pertenece al adaptador correspondiente.

### Framework MLLC

Núcleo del producto, que no es un skill. Mantiene y controla los contratos (constitución efectiva, contratos de etapa, golden rules), orquesta el bucle de etapa, aplica autoridad y checkpoints, posee el estado y el journey, recupera e ingenieriza el contexto, propaga el cambio de contexto y provisiona las skills. Nunca produce por sí mismo el trabajo científico de una etapa. La autoridad vigente de esta separación se registra en [`ADR-0004`](docs/adr/0004-modelo-de-skills-y-crecimiento-mllc.md).

### Capacidad de etapa

Slot abstracto que un contrato de etapa declara (por ejemplo, investigar fuentes, construir features as-of o ejecutar experimentos). No nombra una skill: expresa qué trabajo debe cubrirse para satisfacer el contrato.

### Binding de skill

Asignación concreta de una skill a una o más capacidades de un contrato. Una capacidad puede tener varias skills candidatas; el binding efectivo lo fija la configuración del proyecto y el Data Scientist puede overridearlo. Sustituir el binding no cambia el contrato. Bindear **provisiona** la skill, no la forkea: lo MLLC-específico —sobre de resultado, solicitud tipada, rol nuclear o de soporte, ubicación de artefactos— vive en la capa externa (contexto ingenierizado y protocolo de operaciones), no editado dentro de la skill. La autoridad de este mecanismo se registra en [`ADR-0007`](docs/adr/0007-mecanismo-de-binding-de-skills-mllc.md).

### Variante de etapa

Especialización de un contrato de etapa para un tipo de problema —supervisado, no supervisado, ranking, causal u otro—, registrable como un pack que extiende el núcleo universal del contrato sin competir con él.

### Contexto ingenierizado

Composición que el framework entrega a una skill al invocarla: constitución efectiva, golden rules efectivas, contrato de etapa, resultados vigentes relevantes y las referencias a los artefactos de esos resultados. Incluye además la ubicación de artefactos que el framework asigna, de modo que la skill nunca elige dónde escribir sus salidas. Lo que la tarea necesite de etapas previas más allá de eso se le pide a MLLC a demanda; la skill nunca lo busca en el filesystem. El contexto también orienta: qué etapas existen, dónde está parada la iniciativa y cómo pedir más. Alinea el trabajo de la skill con la autoridad y las reglas sin que la skill elija su propia alineación.

### Provisión de skills

Materialización que hace el framework de las skills en carpetas locales del proyecto, en la ubicación nativa de cada harness a través del adaptador. No hay instalación global ni se le pide al usuario crear o instalar las skills que MLLC usa. La provisión no reshapea la skill: la materializa tal como está. El catálogo de referencia combina dos tipos: una **copia sincronizada** espeja una skill del catálogo del Data Scientist con el diff más chico posible —verbatim si es fundacional, como `athena-lake-explorer`—; una **skill adoptada** (MLLC-owned) la mantiene MLLC y puede reescribirse para el flujo, sin sync con un upstream. Las nucleares hoja del catálogo de referencia son adoptadas. Adaptar una skill es trabajo de los mantenedores, fuera del flujo: el framework nunca modifica una skill que el Data Scientist genera o necesita; la bindea tal como está. Autoridad en [`ADR-0007`](docs/adr/0007-mecanismo-de-binding-de-skills-mllc.md) y [`ADR-0011`](docs/adr/0011-catalogo-de-skills-de-referencia-propiedad-de-mllc.md).

### Versión del producto

Número único que identifica un estado coherente de MLLC completo: núcleo, adaptadores, skills provistas, constitución base y panel de seguimiento avanzan juntos bajo un mismo número. No se confunde con la versión de la constitución base, la versión de una golden rule ni la versión del formato del journal, que siguen su propio ciclo.
_Avoid_: versión del paquete, versión del adaptador

### Release

Estado nombrado e inmutable de MLLC, publicado desde la rama principal con notas que dicen qué cambió y qué conviene probar. Es lo que un tester alpha recibe; el trabajo en ramas no es un release.
_Avoid_: build, entrega (que ya nombra la superficie de entrega)

### Alpha

Etapa de madurez previa a la primera versión estable, en la que MLLC se entrega a testers internos que lo usan y reportan. Durante alpha, la única compatibilidad prometida es la del estado `.mllc/` de las iniciativas en curso; todo lo demás puede cambiar entre releases.

### Tester alpha

Persona que usa MLLC en su trabajo durante alpha y reporta lo que encuentra. No modifica el código de MLLC.

### Token de soporte

Entrada de la superficie de entrega que no es una etapa de la pipeline: no integra el camino vigente, no escribe estado y puede invocarse en cualquier momento. `/mllc-issue` es el primero y sirve para reportar un problema o sugerencia sobre MLLC, siempre mostrando el borrador al usuario antes de enviarlo. Decisión en [`ADR-0010`](docs/adr/0010-token-de-soporte-mllc-issue.md).
_Avoid_: comando auxiliar, etapa de soporte (se confunde con skill de soporte)

## Relaciones e invariantes

1. Observación y Evaluación fija la unidad, población y frontera legítima de información antes del harvest de features; en el caso supervisado temporal, el universo alinea entidad, fecha de corte y target.
2. Cada feature respeta esa frontera y distingue evento de disponibilidad cuando aplica; Dataset verifica que joins y splits no reintroduzcan información futura.
3. Data Preparation consume el conjunto habilitado y sus cálculos reproducibles; no redefine su semántica ni realiza ideación de features.
4. Train, validation y scoring comparten una receta compatible para preservar paridad.
5. El spec de modelado existe antes de ordenar candidatos o designar un líder vigente.
6. La solución definitiva evaluada cierra Modeling; si se productiviza, sus artefactos identificados alimentan el pipeline de entrenamiento productivo, no constituyen una predicción publicada.
7. DAG-1 produce artefactos; DAG-2 los consume para predecir; DAG-3 observa datos, predicciones y targets maduros cuando existen.
8. La persistencia efectiva se verifica en S3; `s3-persistence-explorer` solo la inspecciona.
9. Feature Store Explorer identifica elementos reutilizables, pero no crea Feature Groups.
10. Delivery consume una tabla ya ingerida y no sustituye training, inference ni publicación en el lake.

## Artefactos principales por etapa

| Etapa | Artefactos |
| --- | --- |
| EDA | `SCOUT.md`, `REPORT.md`, `QUERIES.md`, `query_NN_*.sql` |
| Universo | `universo_entrenamiento.sql`, `universo_validacion.sql`, `universo_prediccion.sql`, `UNIVERSE_LOG.md` |
| Features | backlog local de señales, `FEATURE_SPEC.md`, `SOURCES.md`, `FEATURE_CATALOG.md`, manifiestos de familias y cálculos `features_<fuente>.sql` |
| Data preparation | receta SQL, exports, `DATA_PREP_SUMMARY.md`, `DATA_PREP_LOG.md` |
| Modeling | `MODELING_SPEC.md`, `EXPERIMENTS_LOG.md`, `experiments/NN_*`, `RESULT.md` |
| MLOps | `config.yml`, scripts/queries de tasks, artefactos S3, runs MLflow, predicciones y reportes |
| Serving | `EXPORT_DELIVERY_PLAN.md`, modelo dbt, DAGs y Delivery Request |

## Nomenclatura física vigente

- El skill invocable `athena-feature-engineer` vive en `.agents/skills/athena-feature-explorer/`.
- `training-universe-builder` aparece en los directorios `training-universe-builder/` y `universe-builder/`.
- `scoring-event-organizer/` contiene un diseño, no un skill ejecutable.
- `feature-store-builder/` es un gestor de skills, no el responsable de construir Feature Store.
- `scoring-documentation/` registra `documentacion-analisis`, soporte genérico de documentación SQL.

## Frontera del contexto

Este contexto describe el vocabulario propio de MLLC. El modelo de entrega y el entorno de ejecución —MLLC como superficie de entrega operada por un agente dentro de un harness, agnóstica del harness con un núcleo canónico portable y adaptadores por asistente— se deciden en [`ADR-0003`](docs/adr/0003-modelo-de-entrega-mllc.md); los nombres físicos nativos de cada adaptador y el formato de cada recurso siguen abiertos al diseño ejecutable. Spec-Kitti no gobierna esas decisiones: su checkout es una referencia externa y cualquier capacidad que MLLC adopte deberá justificarse por un caso concreto conforme a [`ADR-0002`](docs/adr/0002-mllc-producto-autonomo.md). Las diferencias contractuales encontradas entre skills están registradas en la investigación enlazada y no se convierten aquí en decisiones de arquitectura.
