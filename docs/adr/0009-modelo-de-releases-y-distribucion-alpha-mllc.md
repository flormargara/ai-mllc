# ADR-0009: Modelo de releases y distribución durante alpha

- Estado: aceptada
- Fecha: 2026-10-09
- Decisión de origen: sesión de diseño del sistema de releases (tickets pendientes de publicar)
- Completa: [ADR-0003](0003-modelo-de-entrega-mllc.md) (elemento abierto "empaquetado e instalación por harness")
- Relacionada con: [ADR-0010](0010-token-de-soporte-mllc-issue.md) (canal de reporte)

## Contexto

MLLC no tiene releases ni tags. Los cinco paquetes (`mllc-core`, `mllc-kiro`, `mllc-cursor`, `mllc-copilot`, `mllc-ui`) están en `0.1.0` escritos a mano, y el bootstrap instala con `pip install -e` desde el checkout local: la versión que recibe un compañero es la de la rama que clonó. Menos de cinco testers internos van a usar MLLC con Kiro y Cursor, sin modificarlo, y van a levantar issues. Hace falta un sistema de releases que les entregue versiones identificables y que un agente pueda ejecutar de punta a punta.

## Decisión

1. **Una sola versión de producto.** Núcleo, adaptadores, panel y skills avanzan juntos bajo un mismo número; los cinco `pyproject.toml` llevan el mismo valor. La versión de la constitución base, la de cada golden rule y `schema_version` del journal conservan su propio ciclo.
2. **Numeración PEP 440, tag idéntico.** `0.1.0a1` en los `pyproject` y `v0.1.0a1` como tag, sin traducción entre ambos. Secuencia `a` → `b` → `rc` → estable. Mientras sea `0.x`, un cambio de minor puede romper compatibilidad y un patch no. El GitHub Release se marca *pre-release* cuando la versión lleva `a`, `b` o `rc`.
3. **Solo desde `main`.** Un release lo corta quien mantiene el repo, a demanda, cuando se mergea un conjunto coherente de tickets. Compuerta: CI verde más un smoke manual del recorrido del tester (bootstrap, `intake`, cierre con decisión, reporte con `/mllc-issue`) en Kiro y en Cursor. `main` tiene branch protection: PR obligatorio y checks requeridos. La compuerta de CI cubre core, Kiro, Cursor y panel; Copilot queda fuera mientras esté deprecado, pero su `pyproject` se versiona igual.
4. **Consistencia verificable.** Un script de bump reescribe los cinco `pyproject` a la vez. CI y el workflow de release fallan si algún `pyproject` no coincide con el tag.
5. **Notas de release curadas.** `CHANGELOG.md` en la raíz, con secciones `BREAKING`, `Qué probar`, `Agregado`, `Cambiado` y `Corregido`. El cuerpo del GitHub Release es la sección de esa versión. Un workflow disparado por el push de un tag `v*` verifica la consistencia, corre los tests y crea el Release.
6. **Distribución por clon.** El tester clona el repo y corre el bootstrap de su harness; no elige tag. Actualizar es `git pull` en el clon y luego, en cada proyecto, `bash <checkout>/adapters/<harness>/bootstrap.sh` (`kiro` o `cursor`). Los releases se cortan solo desde `main`, así que el clon refleja el último estado liberado o uno posterior; el sello de versión dice cuál. El tag sigue siendo la referencia de cada release para quien necesite reproducir una versión exacta. Se anota como destino un instalador que lleve la superficie como package-data (`mllc init --harness …`); se pospone hasta que la superficie se estabilice.
7. **Versión visible.** `mllc-core --version` (y las CLIs de los adaptadores) informan la versión instalada, y el bootstrap deja un sello con ese número en la superficie renderizada de cada proyecto. Si core y sello difieren, el agente lo avisa. El bootstrap valida antes de instalar que Python sea ≥ 3.12 y que estén `uv` o `pip`, y sigue instalando en el Python activo: no hay dependencias de terceros que puedan chocar.
8. **Compatibilidad en alpha.** La única promesa dura es sobre `.mllc/`: un cambio incompatible del journal solo sale con bump de minor, marcado `BREAKING` y con instrucción de migración o de reinicio de la iniciativa. Los tokens `/mllc-*` son estables. Todo lo demás puede cambiar entre alphas.
9. **Documentación para agentes.** `docs/agents/releasing.md` es el runbook para quien corta un release (precondiciones comprobables, comando exacto y criterio de "listo" por paso, y puntos donde se detiene a pedir confirmación: push del tag, creación del Release, cambios de configuración del repo). `docs/alpha-testers.md` es el instructivo del tester: breve, sin pasos de verificación formales.

## Alternativas consideradas

- **Bundle como asset del Release** (zip con core, adaptadores, skills y un `install`): evita clonar, pero los testers ya leen el repo y no les molesta el historial; cuesta un workflow de empaquetado sin resolver un problema real.
- **Instalador con package-data desde el inicio**: es la mejor experiencia, pero obliga a reubicar los archivos de la superficie y a escribir un CLI nuevo antes de tener un primer tester.
- **Versión por paquete**: el bootstrap instala core y adaptador del mismo checkout y la superficie renderizada es parte del mismo contrato, así que versionarlos por separado solo produciría combinaciones no probadas.

## Consecuencias

- Un tag publicado no se reescribe; un error se corrige con el siguiente release.
- Actualizar el checkout (`git pull`) cambia el core de todos los proyectos del tester (install editable), mientras que las superficies renderizadas solo se actualizan al volver a correr el bootstrap en cada uno. El sello de versión existe para que ese desfase sea visible.
- El empaquetado como producto instalable sigue abierto y deberá resolverse con un ADR propio antes de salir de alpha.
