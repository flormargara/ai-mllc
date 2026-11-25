# ADR-0005: Deployment como 7ª etapa opcional de MLLC V1

- Estado: aceptada
- Fecha: 2026-09-23
- Decisión de origen: sesión de grilling sobre la etapa de deployment (mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1))
- Enmienda: [ADR-0003](0003-modelo-de-entrega-mllc.md) (set de etapas y tokens de superficie) y [ADR-0004](0004-modelo-de-skills-y-crecimiento-mllc.md) (pipeline de V1 deja de ser fija en seis)
- Relacionada: [issue #12](https://github.com/itti-data/pr-ai-mllc/issues/12) (cierre terminal de Modeling)

## Contexto

El alcance de MLLC V1 terminaba en el cierre de Modeling y excluía deployment a propósito (spec #1, ADR-0002, `docs/spec-prompt.md`). El equipo responsable decidió **agregar deployment como etapa dentro de V1**: tras llegar a la mejor solución posible, el Data Scientist puede continuar y productivizar el modelo en las estructuras ya definidas por MLOps.

Esto no fue un wayfinder porque la arquitectura ya nombró cómo se agrega una etapa (ADR-0004, mecanismo 4) y cómo crece por método vía skills bindeadas a una capacidad (ADR-0004, mecanismo 1). No hay niebla arquitectónica; es accionar una bisagra que el diseño ya construyó.

La etapa de deployment es distinta de las seis anteriores en un punto material: su desenlace real vive **fuera del poder del agente** (correr los DAGs productivos en Airflow/MWAA, probar, cutover, aprobaciones). El agente autora los artefactos de deployment; no puede ejecutar el paso terminal ni aprobarlo. La decisión debe encajar esta asimetría en los contratos y el estado ya definidos, sin inventar arquitectura nueva.

## Decisión

### Deployment como 7ª etapa, opcional y aguas abajo

- La pipeline de V1 pasa de seis a **siete puntos de decisión**: intake → entender → observar → features → dataset → modeling → **deployment**.
- Deployment es **opcional y aguas abajo**: el cierre terminal de Modeling (#12, "solución definitiva evaluada + aceptación del Data Scientist") **sigue siendo válido**. "Modelo evaluado, no desplegado" es un estado final legítimo. Deployment corre *después* del cierre de Modeling solo si el Data Scientist decide seguir.
- **Prerrequisito obligatorio**: deployment solo es alcanzable si Modeling cerró con una **solución definitiva evaluada**. Los cierres `sin solución seleccionada` e `inconcluso` no producen handoff de modelo, así que no habilitan deployment. No es rigidez sobre el Data Scientist: es una dependencia material de input, y el Data Scientist siempre puede volver a Modeling a producir una solución.

### Forma fiel a la filosofía: contrato abstracto + capacidad `desplegar`

- La etapa expone un **contrato de etapa abstracto** (solo comportamiento observable, sin nombres físicos) que declara una única **capacidad `desplegar`**. El detalle del trabajo vive en la **skill bindeada**, no en el contrato: nada estricto, coherente con ADR-0004 (framework dueño de contratos, skill dueña del método).
- `desplegar` se satisface con una **familia de skills bindeadas por tipo de deployment** (ADR-0004, mecanismo 1). No son variantes de etapa: el contrato es único y abstracto.
- **Binding de referencia de V1: batch**, vía `sagemaker-mlops-pipeline` (productivización de training, inference y monitoring como DAGs). El binding **real-time es una skill futura todavía no diseñada**, growth por binding fuera de V1. La exposición vía Delivery (`export-delivery-guide`) queda **fuera de alcance** (opcional, al final del ciclo).

### Cierre en dos partes por atestación

Como el desenlace terminal es externo, asíncrono y con gates humanos, el cierre de la etapa es **en dos partes**:

1. **Parte del agente**: la skill bindeada autora los artefactos de deployment, corren los checks y el Data Scientist **acepta el plan/artefactos** → resultado `aceptado`.
2. **Parte externa (atestación)**: correr los DAGs productivos, probar, cutover y aprobaciones quedan fuera del poder del agente. La etapa las registra como **atestación del Data Scientist** ("desplegado + confirmado"), no como evidencia producida por el agente. El resultado pasa a `vigente` **solo cuando el Data Scientist atesta** que el despliegue externo ocurrió y quedó confirmado.

Esto reusa el mecanismo "attestation con evidencia" de las golden rules y respeta que el éxito técnico por sí solo no cierra una etapa: acá el agente literalmente no puede ejecutar el paso terminal, así que la atestación del Data Scientist es el cierre.

### Estado, journey y golden rules

- **Sin estado nuevo**: se reusan los estados de Selección ya definidos (ADR-0001, #22). `aceptado` = plan aceptado por el agente; `vigente` = despliegue atestado por el Data Scientist. La unidad versionada inmutable es artefactos + atestación; un redeploy es una **revisión nueva**.
- **Retorno flexible**: el Data Scientist puede volver desde deployment a Modeling o antes (p. ej. una feature no productivizable, o paridad train–inference que se rompe en la infra destino), siguiendo el modelo de retorno existente: el agente explica el hallazgo, sugiere destino, el Data Scientist decide, y el retorno abre una revisión nueva sin borrar historia. Nada empuja al Data Scientist: el router recomienda, igual que en las demás etapas.
- **Golden rules por catálogo**: el contrato solo declara los puntos donde se resuelven golden rules; no las enumera. Prácticas como rollback, monitoreo en su lugar o paridad viven en el catálogo (#24), no en el contrato.

### Alcance: dónde termina V1 ahora

V1 termina en un **modelo desplegado en las estructuras MLOps, con la infra de monitoreo parada y confirmada por el Data Scientist**. La **operación continua** —correr esas pipelines en el tiempo, responder a drift y el loop de reentrenamiento— queda **fuera de V1**.

## Consecuencias

- El set de etapas de V1 es siete; se agrega el token de superficie `/mllc-deploy` (enmienda a ADR-0003).
- La pipeline de V1 deja de ser "fija en seis"; la etapa nueva ejercita el mecanismo 4 de crecimiento (enmienda a ADR-0004), que ADR-0004 declaraba fuera del alcance de V1.
- El walking skeleton (#21) mantiene su terminal en el cierre de Modeling y se extiende con una **continuación opcional** que ejercita `/mllc-deploy` hasta el cierre por atestación, con el paso externo atestado/mockeado en la prueba de caja negra en Kiro.
- El spec #1 incorpora deployment como 7ª etapa opcional con su contrato, cierre por atestación y prerrequisito de handoff; `CONTEXT.md` incorpora el vocabulario (etapa de deployment, capacidad `desplegar`, artefacto de deployment, cierre por atestación, atestación de despliegue).
- El cierre terminal de Modeling (#12) no cambia: deployment es opcional aguas abajo y volver desde él no reabre ni invalida ese cierre.

## Elementos todavía abiertos

- El binding real-time (skill futura) y su forma concreta.
- El formato canónico exacto del contrato de deployment y de los artefactos de deployment, que quedan al diseño ejecutable y a la skill bindeada.
