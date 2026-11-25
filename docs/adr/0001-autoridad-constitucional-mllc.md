# ADR-0001: Autoridad constitucional de MLLC

- Estado: aceptada
- Fecha: 2026-09-08
- Decisión de origen: [issue #2](https://github.com/itti-data/pr-ai-mllc/issues/2)
- Mapa: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)

## Contexto

MLLC necesita una constitución propia para gobernar un flujo dirigido por decisiones de un Data Scientist. La constitución debe proporcionar autoridad normativa estable sin convertir cada acción del agente ni cada práctica estadística en una aprobación humana.

También debe distinguir las normas transversales de las obligaciones propias de una etapa y de las prácticas evolutivas expresadas como golden rules.

## Decisión

### Composición constitucional

La constitución efectiva se compone de dos capas:

1. La **constitución base MLLC**, común al producto, gobierna proceso y gobernanza.
2. La **constitución local del proyecto MLLC** ajusta contexto, restricciones transversales y tooling del proyecto.

La constitución base prevalece en proceso y gobernanza; la local prevalece en su ámbito de contexto, restricciones y tooling. Un **contrato de etapa** especializa la constitución efectiva para una etapa sin competir con ella.

### Autoridad proporcional

El Data Scientist conserva la autoridad sobre las decisiones materiales de modelado y sobre el cierre de cada etapa. El agente trabaja autónomamente entre esos puntos y decide cuestiones operativas o banales sin solicitar aprobación constante.

El agente solicita intervención cuando:

- un contrato reserva materialmente la decisión al Data Scientist;
- se activa una golden rule bloqueante;
- una ambigüedad cambia sustancialmente el significado o la validez del resultado;
- se propone una excepción o un cambio importante de comportamiento;
- se intenta cerrar, aceptar condicionalmente, devolver para revisión o descartar una etapa.

Antes de solicitar una decisión, presenta de forma proporcional sus fundamentos, implicaciones y limitaciones relevantes.

### Fuerza de las golden rules

Una golden rule puede tener una de tres fuerzas:

- **Bloqueante:** pausa el flujo en el punto afectado y requiere que el Data Scientist decida cómo resolverlo. No congela definitivamente el trabajo: una vez elegida la resolución, el flujo continúa.
- **Alerta:** comunica de forma visible una condición importante sin interrumpir automáticamente. El Data Scientist puede decidir detenerse, profundizar o iterar.
- **Sugerencia:** propone una mejora opcional sin interrumpir el flujo.

Esta decisión fija la semántica de cada fuerza, pero no cómo se asigna, cambia o versiona; esa gobernanza corresponde a una decisión posterior.

### Cierre de una etapa

El éxito técnico no cierra una etapa. Para cerrarla, el agente presenta el resultado requerido por el contrato y el Data Scientist decide explícitamente entre:

- aceptar;
- aceptar condicionalmente;
- devolver para revisión;
- descartar.

La aceptación explícita aplica al cierre, no a cada acción intermedia.

### Cambios y excepciones

Los cambios constitucionales mayores se explican antes de aplicarse, con tono informativo y sin alarmismo. La explicación identifica el comportamiento que cambia, el motivo, los contratos o resultados afectados y la necesidad de revisar trabajo existente. El cambio requiere confirmación explícita del Data Scientist y queda registrado como una enmienda versionada.

Una desviación acotada no cambia la norma general. Se registra como excepción estructurada con:

- regla u obligación afectada;
- alcance;
- motivo;
- consecuencias aceptadas;
- responsable de la decisión;
- resultados dependientes;
- condición de revisión o vencimiento.

### Exclusiones de la constitución base

La constitución base no contiene:

- checklists de EDA, leakage, features, datasets o modeling;
- métodos estadísticos concretos;
- métricas o umbrales particulares;
- nombres de comandos o rutas de artefactos;
- modelos o herramientas específicas;
- instrucciones exclusivas de una etapa.

Estos contenidos pertenecen, según su alcance, a la constitución local, los contratos de etapa o las golden rules.

## Consecuencias

- MLLC mantiene un diseño constitucional propio por capas.
- Los contratos son autoridades locales de etapa, no constituciones independientes.
- La interacción humana se concentra en decisiones materiales, bloqueantes y cierres de etapa.
- Una golden rule bloqueante crea un checkpoint resoluble; una alerta no se eleva implícitamente a bloqueo.
- Los cambios de comportamiento y las excepciones permanecen visibles y trazables.
- La gobernanza detallada de golden rules y el metamodelo de contratos deben respetar esta decisión, pero siguen abiertos en sus tickets correspondientes.
