# Changelog

Cada versión tiene su sección `## X.Y.Z`. El cuerpo del Release de GitHub es el
texto de esa sección, sin el encabezado; si la versión no tiene sección, el
release falla. Incluí solo las secciones que tengan contenido.

<!--
Plantilla de una versión nueva:

## X.Y.Z

### BREAKING
Cambios incompatibles con `.mllc/`, con la instrucción de migración o de
reinicio de la iniciativa. Solo salen con un cambio de minor.

### Qué probar
Qué recorrido conviene hacer con esta versión y qué observar.

### Agregado
- Capacidades nuevas.

### Cambiado
- Cambios de comportamiento de lo que ya existía.

### Corregido
- Errores corregidos.
-->

## Sin publicar

### Agregado
- Discovery opcional antes del intake: el token `/mllc-discovery` (en los adapters de Claude Code, Cursor, Kiro y Copilot) y la skill compartida `discover-initiative`. Cuando no hay PRD, verifica si hace falta ML, registra cada respuesta con su estado y su fuente en `DISCOVERY_LOG.md` y redacta el PRD para el intake. No es una etapa y no escribe en `.mllc/`.

### Cambiado
- `/mllc-intake` y `frame-initiative` leen el `DISCOVERY_LOG.md` como encuadre previo, y el intake ofrece el discovery cuando no hay PRD. `/mllc` lo ofrece cuando no hay iniciativa ni PRD. El agente `mllc` de Kiro y las personas de Cursor y Copilot nombran el token.
- El bootstrap de Copilot provisiona `discover-initiative` aunque ninguna etapa la tenga en sus bindings, porque `/mllc-discovery` la usa.

## 0.1.0a1

### Qué probar

Recorré la etapa de intake de punta a punta en Kiro o en Cursor:

1. Instalá MLLC en un proyecto con el bootstrap de tu harness, como indica `docs/alpha-testers.md`.
2. Invocá `/mllc-intake` con un PRD real: la skill `frame-initiative` lo destila en una iniciativa de modelado y produce un snapshot donde cada afirmación lleva su estado epistémico.
3. Cerrá la etapa con una decisión explícita tuya y mirá cómo queda reflejada en el estado de la iniciativa.
4. Opcional: probá el panel de seguimiento (`ui/README.md`).
5. Reportá lo que encuentres con `/mllc-issue`, o con el formulario de reporte del repositorio si no podés usar el token.

Las demás etapas (`understand`, `observe`, `features`, `dataset`, `model`) y `deploy` están renderizadas e invocables, pero todavía son esqueleto: producen contenido de relleno. Sirven para ver el flujo de estado completo, no para análisis real.

### Agregado

- Intake real: la skill `frame-initiative` convierte un PRD en una iniciativa de modelado con snapshot tipado.
- Panel de seguimiento (`mllc-ui`): vista de solo lectura en el navegador del estado de cada etapa, las decisiones, los resultados y los artefactos de una iniciativa.
- Formulario de reporte en GitHub, donde alcanza con contar qué pasó (versión, harness, etapa y evidencia son opcionales).
- Token `/mllc-issue`: arma el reporte con la versión, el harness, la etapa y el contexto de la iniciativa, te muestra el borrador completo y lo publica solo cuando lo confirmás. No es una etapa y no escribe en `.mllc/`.
- Versión visible: `mllc-core --version` y las CLIs de los adaptadores informan la versión instalada; el bootstrap deja un sello con ese número en la superficie renderizada del proyecto.
- Una sola versión para el núcleo, los adaptadores y el panel.
