# Visión general de MLLC

> Este documento describe el funcionamiento **propuesto** del producto. Todavía no representa una implementación ni fija los nombres definitivos de comandos, archivos o paquetes.

## Propósito

MLLC acompaña a un Data Scientist desde un PRD hasta una solución definitiva evaluada o un cierre explícito sin solución. No intenta construir una solución completa en una sola ejecución: organiza una pipeline de etapas que el Data Scientist recorre de forma progresiva, con un agente encargado del trabajo pesado.

El Data Scientist conserva el control de las decisiones. El agente investiga, ejecuta consultas y análisis, genera artefactos, interpreta resultados y recomienda cómo continuar. Una etapa no termina solo porque una herramienta terminó correctamente: debe existir evidencia, interpretación y una decisión del Data Scientist.

La primera versión termina al cerrar Modeling. Implementación, deployment, serving y monitoreo productivo quedan fuera.

## Flujo general

```mermaid
flowchart LR
  PRD["PRD"] --> INIT["Iniciativa de modelado"]
  INIT --> S1["Entender datos y problema"]
  S1 --> S2["Definir observación y evaluación"]
  S2 --> S3["Diseñar y evaluar señales"]
  S3 --> S4["Construir el dataset"]
  S4 --> S5["Experimentar y validar"]
  S5 --> MODEL["Modelo validado"]

  S2 -. revisar .-> S1
  S3 -. revisar .-> S2
  S4 -. revisar .-> S3
  S5 -. revisar .-> S4
```

1. **Intake del PRD:** el agente extrae el problema, objetivo, población candidata, resultado esperado, restricciones y desconocidos. Mediante una entrevista breve, lo convierte en una iniciativa de modelado concisa.
2. **Entender datos y problema:** se investiga la factibilidad, las fuentes disponibles y las ambigüedades del problema.
3. **Definir observación y evaluación:** se acuerdan entidad, población, target, tiempo, estrategia de validación y criterios de evaluación.
4. **Diseñar y evaluar señales:** se proponen y prueban features o reglas, reutilizando fuentes existentes cuando sea posible.
5. **Construir el dataset:** se ensamblan y validan las matrices necesarias para experimentar.
6. **Experimentar y validar:** se comparan baselines, reglas y modelos. Una solución simple puede ser el resultado final si satisface el contrato de validación.

La pipeline es lineal por sus dependencias, pero permite volver a una etapa anterior. Volver atrás no elimina el trabajo previo: crea una nueva revisión y conserva las alternativas anteriores.

## Cómo se trabaja una etapa

Cada etapa sigue un bucle corto:

```text
orientar
→ acordar el objetivo inmediato
→ ejecutar el trabajo pesado
→ presentar evidencia e interpretación
→ decidir con el Data Scientist
→ registrar el resultado
→ recomendar el siguiente paso
```

No existe una fase `plan` separada. La planificación necesaria ocurre dentro de la actividad y se ajusta conforme aparece evidencia.

El usuario puede entrar mediante:

- un **router general**, que resume el estado y recomienda la siguiente actividad;
- un **acceso directo a una etapa**, útil cuando el Data Scientist ya sabe qué quiere investigar o revisar.

Los nombres de comandos todavía no están definidos. Una superficie ilustrativa podría incluir `/mllc` para el router y comandos especializados para intake, datos, features, dataset y modeling.

## Componentes técnicos

| Componente | Qué es | Responsabilidad |
| --- | --- | --- |
| **Producto MLLC** | Herramienta autónoma que organiza el flujo de Machine Learning | Posee su pipeline, identidad, contratos, recursos y ciclo de vida |
| **Constitución MLLC** | Carta global cargada durante todo el ciclo | Define autoridad, responsabilidades, trazabilidad, continuidad y tratamiento de incertidumbre; no contiene checklists estadísticos |
| **Comandos** | Puntos de entrada usados por el usuario | Reciben la intención, resuelven la iniciativa y etapa activas, y delegan el trabajo; un comando no contiene por sí solo toda la lógica semántica |
| **Skills** | Protocolos de trabajo para el agente | Guían entrevistas, análisis, uso de herramientas, aplicación de contratos y producción de resultados por etapa |
| **Contratos de etapa** | Definiciones estables de cada parte de la pipeline | Especifican propósito, prerrequisitos, información consumida, resultado esperado y decisiones reservadas al Data Scientist |
| **Golden rules** | Buenas prácticas versionadas y aplicables por contexto | Proporcionan guidance, warnings o controles aceptados previamente; no quitan automáticamente autoridad al Data Scientist |
| **Scripts** | Código determinista para operaciones repetibles | Crean estructuras, validan formatos, ejecutan checks, actualizan índices o registran revisiones; no eligen targets, features ni modelos |
| **Context engine** | Mecanismo para recuperar contexto relevante | Entrega al agente la iniciativa, decisiones vigentes, resultados previos, contratos y reglas aplicables sin cargar todo el historial |
| **Artefactos** | Evidencia persistida del trabajo | Incluyen análisis, SQL, notebooks, datasets, resultados de experimentos, decisiones y referencias entre revisiones |
| **Herramientas externas** | Athena, notebooks, Feature Store u otros sistemas | Ejecutan capacidades técnicas concretas bajo coordinación de los skills |

Las capacidades externas se incorporan solo cuando existe un caso concreto y mediante contratos propiedad de MLLC.

## Información y estado

La iniciativa mantiene un índice central liviano y distribuye el detalle en las etapas:

```text
iniciativa/
├── INITIATIVE.md       # objetivo, alcance, conocidos y pendientes
├── JOURNEY.md          # estado e índice de resultados vigentes
└── stages/
    ├── understanding/
    ├── observation/
    ├── signals/
    ├── dataset/
    └── modeling/
```

La estructura es ilustrativa. La decisión importante es separar:

- un resumen central para orientarse;
- resultados detallados y artefactos dentro de cada etapa;
- un historial acumulativo que permita reconstruir por qué se tomó cada decisión.

Un resultado puede estar `en exploración`, `aceptado`, `vigente`, `deprecado`, `requiere revisión` o `descartado`. En la primera versión hay un único camino vigente por iniciativa, pero se conservan candidatos y revisiones anteriores. Si cambia una decisión upstream, los resultados dependientes se marcan para revisión en lugar de borrarse.

## Relación entre constitución, contratos y golden rules

Estas capas tienen autoridades diferentes:

1. La **constitución** gobierna cómo colaboran el Data Scientist y el agente durante todo el proceso.
2. El **contrato de etapa** define qué problema resuelve una etapa y qué debe producir.
3. Las **golden rules** incorporan prácticas de Data Science, estadística y ML que pueden evolucionar con el tiempo.
4. El **resultado de etapa** registra qué ocurrió en una iniciativa concreta.

Por ejemplo, la constitución exige que el Data Scientist tome la decisión y que la evidencia permanezca trazable. El contrato de dataset exige evidencia, interpretación y aceptación antes de experimentar. Una golden rule puede advertir sobre desbalance o leakage. Finalmente, el resultado registra qué se observó y qué decidió el Data Scientist.

## Ejemplo esquemático: Next Best Product

Este ejemplo muestra cómo una iniciativa puede comparar un baseline de reglas con un modelo de Machine Learning, volver a una etapa anterior y conservar todos los avances.

```mermaid
flowchart TD
  P["PRD de Next Best Product"] --> I["Iniciativa de modelado"]
  I --> U["Entender fuentes y factibilidad"]
  U --> O["Definir usuario elegible, target y evaluación"]
  O --> F["Diseñar señales de portafolio y comportamiento"]
  F --> D["Construir dataset reproducible"]

  D --> R["Baseline basado en reglas"]
  D --> M["Candidato de Machine Learning"]
  R --> C["Comparar en validación"]
  M --> C
  C --> DS{"Decisión del Data Scientist"}

  DS --> V["Resultado vigente aceptado"]
  DS --> B["Volver a revisar señales"]
  B --> F

  R -.-> H["Historial acumulativo"]
  M -.-> H
```

En este caso, las reglas pueden quedar como resultado vigente si cumplen el contrato de validación y el modelo de Machine Learning no aporta una mejora que justifique adoptarlo. Si el análisis revela que faltan señales, el Data Scientist vuelve a la etapa de features. El baseline y el candidato anterior permanecen registrados para compararlos o retomarlos más adelante.

## Ejemplo de ejecución

1. El usuario entrega un PRD.
2. Un comando de intake activa el skill correspondiente.
3. El skill extrae información, detecta contradicciones y entrevista al usuario solo sobre decisiones necesarias.
4. Scripts deterministas crean o actualizan la iniciativa y su índice.
5. El router recomienda investigar datos.
6. El skill de la etapa consulta fuentes, produce evidencia y explica sus implicaciones.
7. El Data Scientist acepta una conclusión, pide profundizar o vuelve atrás.
8. La herramienta registra la revisión y actualiza qué resultados siguen vigentes.
9. El proceso continúa hasta que el contrato de modelo validado queda satisfecho y el Data Scientist acepta el resultado.

El objetivo no es sustituir al Data Scientist, sino darle una forma cómoda, trazable y asistida de recorrer el ciclo de model development.