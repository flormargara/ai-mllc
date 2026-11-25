# ADR-0002: MLLC como producto autónomo

- Estado: aceptada
- Fecha: 2026-09-15
- Decisión de origen: [issue #18](https://github.com/itti-data/pr-ai-mllc/issues/18)
- Mapa enmendado: [issue #1](https://github.com/itti-data/pr-ai-mllc/issues/1)
- Supersede parcialmente: [issues #14](https://github.com/itti-data/pr-ai-mllc/issues/14), [#15](https://github.com/itti-data/pr-ai-mllc/issues/15) y [#16](https://github.com/itti-data/pr-ai-mllc/issues/16)

## Contexto

Las primeras decisiones trataron MLLC como un modo de Spec-Kitti que debía convivir con el producto software. Ese encuadre llevó a proponer un kernel compartido, un monorepo con componentes coordinados, una distribución paraguas y pruebas de coactivación.

El equipo responsable confirmó otro destino: MLLC crecerá como proyecto fundamentalmente independiente. Puede conservar ideas o adoptar capacidades útiles de Spec-Kitti, pero no necesita compartir identidad, distribución, roadmap ni ciclo de vida.

El repositorio `itti-data/pr-ai-mllc` no es un fork Git del repositorio de Spec-Kitti. Contiene el proyecto propietario de MLLC y un checkout externo usado como referencia.

## Decisión

MLLC es un producto autónomo con autoridad, roadmap, identidad pública, distribución y ciclo de vida propios. `itti-data/pr-ai-mllc` es su repositorio propietario y **MLLC** es su nombre provisional.

Spec-Kitti queda como referencia externa de procedencia y prior art. MLLC se construye en este repositorio; no se exige convertirlo en un fork Git ni preservar mergeabilidad con el proyecto de origen.

La primera versión de MLLC:

- no depende de Spec-Kitti;
- no exige que ambos productos se instalen o activen en un mismo repositorio;
- no mantiene un monorepo conjunto ni una distribución paraguas;
- no coordina versiones, releases, actualización o desinstalación con Spec-Kitti;
- no exige un kernel, runtime, catálogo, journal, context engine o sistema de ownership compartido;
- no adopta como workflow propio `specify → plan → tasks → implement` ni deriva iniciativas de ramas `NNN-*` o de `specs/`.

Una capacidad originada en Spec-Kitti solo se incorpora cuando existe un caso concreto. MLLC puede portarla, adaptarla o consumirla mediante un contrato opcional y unidireccional. MLLC es propietario de cualquier adaptador y debe conservar un fallback que no introduzca una dependencia inversa ni permita que Spec-Kitti gobierne su roadmap. Cada incorporación revisa licencia, atribución, compatibilidad y estrategia ante cambios o ausencia del proveedor.

## Consecuencias

- Las decisiones funcionales #2–#13 permanecen vigentes.
- Las obligaciones de integración y convivencia de #14–#16 quedan supersedidas.
- El inventario #17 se conserva como evidencia de una versión observada, no como backlog de extracción.
- La spec elimina historias y criterios de aceptación sobre coactivación, preservación cruzada de recursos, versiones conjuntas y distribución paraguas.
- La aceptación principal debe ejercitar MLLC de forma independiente.
- El nombre público puede cambiar sin reabrir la autonomía decidida aquí.

## Elementos todavía abiertos

Esta decisión no fija el nombre público definitivo, los nombres de paquetes o comandos, las rutas físicas, ni qué conectores u observabilidad se incorporarán. Tampoco autoriza reutilizar código sin verificar antes sus condiciones de licencia y atribución.

> Nota (2026-09-17): [ADR-0003](0003-modelo-de-entrega-mllc.md) decide, de estos elementos abiertos, los nombres de la superficie de entrega de MLLC (router y comandos de etapa) y el modelo de adaptadores por harness. Los nombres nativos por harness, el empaquetado y el nombre público definitivo siguen abiertos.
