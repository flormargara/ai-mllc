# ADR-0010: Token de soporte `/mllc-issue` para reportar desde el agente

- Estado: aceptada
- Fecha: 2026-10-09
- Decisión de origen: sesión de diseño del sistema de releases (tickets pendientes de publicar)
- Enmienda parcial de: [ADR-0003](0003-modelo-de-entrega-mllc.md) (el set de tokens de la superficie lógica deja de ser solo router más etapas)
- Relacionada con: [ADR-0009](0009-modelo-de-releases-y-distribucion-alpha-mllc.md) (modelo de releases y canal de reporte)

## Contexto

Durante alpha los testers usan MLLC desde Kiro o Cursor, dentro de su propio proyecto, y reportan lo que encuentran en un issue de este repo. Un issue libre no dice qué versión corrían, con qué harness ni en qué etapa estaban, y redactarlo a mano es fricción para quien está en medio del trabajo con un agente. ADR-0003 fijó la superficie lógica como un router y siete tokens de etapa; un token que no es una etapa no encaja en ese set.

## Decisión

1. **Token de soporte, fuera de la pipeline.** `/mllc-issue` no es una etapa: no entra en el camino vigente ni en `next_recommended_stage`, no escribe en `.mllc/` (solo lee con `inspect`) y puede invocarse en cualquier momento. La superficie lógica pasa a ser router, siete tokens de etapa y este token de soporte.
2. **Permanente y neutro.** El token no es exclusivo de alpha. Su texto sirve a cualquier usuario que quiera reportar un problema o sugerencia de MLLC y no menciona ADRs, tickets ni la etapa de madurez.
3. **Destino único.** El repositorio destino del reporte sale de una sola fuente compartida por los adaptadores y se renderiza en el token. No va en la configuración de bindings del proyecto, porque esa se siembra una sola vez y nunca se pisa: un cambio de destino no llegaría a proyectos existentes.
4. **Qué junta.** Metadata: versión del producto (el sello de ADR-0009), harness, etapa actual, `last_seq`, mensaje de error de la CLI si lo hubo, sistema operativo y versión de Python. Además, los extractos del journal o de la salida que el agente juzgue relevantes para entender el problema.
5. **El tester ve todo antes de que salga.** El agente muestra el borrador completo y espera confirmación explícita; el tester puede editar o quitar cualquier parte. Esa confirmación es la única salvaguarda sobre el contenido: el repo es interno y no se espera información sensible en los reportes.
6. **Cómo publica.** Si `gh` está instalado y autenticado, crea el issue con `gh issue create --repo <destino>` usando el formulario de alpha. Si no, guarda el borrador en un archivo y entrega una URL de nuevo issue prellenada para abrir en el navegador.
7. **Mismo esquema que el formulario.** `.github/ISSUE_TEMPLATE/alpha-report.yml` es el esquema canónico (un relato libre de qué pasó, más versión, harness, etapa y evidencia; solo el relato es obligatorio) y aplica el label `alpha-feedback`, que entra al triage existente. El token completa esos mismos campos; quien reporta a mano usa el formulario web.
8. **Harnesses.** Kiro y Cursor. Copilot queda fuera mientras esté deprecado y lo recibe al alcanzar paridad; los tests de activación de Kiro y Cursor suman `mllc-issue` a su lista de tokens.

## Alternativas consideradas

- **Solo el formulario web**: no cuesta nada y sirve de respaldo, pero depende de que el tester recuerde y reconstruya a mano versión, harness y etapa.
- **Registrar el reporte en el journal**: descartado; el núcleo es la única autoridad sobre el estado y un reporte sobre MLLC no es parte de la iniciativa.
- **Excluir por defecto el contenido de la iniciativa**: descartado; con testers internos y reportes visibles antes de enviar, la restricción restaría contexto útil sin un riesgo que lo justifique.

## Consecuencias

- Cada adaptador activo renderiza un token más y sus tests de activación lo enumeran.
- Una vez que testers usen `/mllc-issue`, quitarlo tiene costo: el token es parte de la superficie estable.
- Un cambio de destino requiere un release nuevo y volver a correr el bootstrap, porque el destino vive en la superficie renderizada.
