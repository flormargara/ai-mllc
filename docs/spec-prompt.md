# Prompt — producir el spec real de MLLC a partir de los tickets del wayfinder

## Qué existe

Una corrida de `/wayfinder` sobre MLLC produjo 18 issues en
`itti-data/pr-ai-mllc`: el issue #1 es el `[Spec]` actual, y #2–#18 son tickets
de decisión que resuelven la arquitectura (Problema / Decisión / Consecuencias).

El issue #1 se generó demasiado pronto y se lee como una síntesis plana. No
conserva la profundidad que los tickets de decisión ya resolvieron, así que
sub-especifica un producto de esta complejidad. El wayfinder en sí fue
minucioso; lo que quedó corto es el spec.

## Objetivo

Producir un spec real de MLLC ejecutando `/to-spec` — pero solo después de que
esta sesión ya sostenga todo el contexto resuelto, para que la síntesis tenga
algo que valga la pena sintetizar.

## Por qué el orden es todo el truco

`/to-spec` no entrevista; sintetiza la conversación actual. Una conversación
pobre produce un spec pobre — así fue exactamente como salió #1. La calidad del
spec queda fijada *antes* de ejecutar `/to-spec`, según cuán completamente esta
sesión haya absorbido los tickets.

Mantené el gathering y la llamada a `/to-spec` en la **misma sesión**. El spec
necesita los tickets como fuente primaria; un subagente devolvería un resumen
con pérdida y reproduciría la falla original. No delegues la lectura.

## Pasos

1. Leé cada ticket de decisión y el spec actual vía
   `gh --repo itti-data/pr-ai-mllc` (issues #1–#18). Leé el cuerpo completo de
   cada uno, incluidos los comentarios, no solo el título.
2. Respetá el estado de cada ticket. Un ticket `[Resolved]` o `[Reference]` está
   vigente y obliga al spec; un ticket `[Superseded]` es historia — arrastrá su
   resultado solo donde un ticket posterior lo referencia, nunca como decisión
   viva.
3. Anclá la lectura en los docs de dominio que los tickets asumen: `CONTEXT.md`,
   `docs/mllc-tool-overview.md` y `docs/adr/` (ADR-0001 autoridad constitucional,
   ADR-0002 producto autónomo).
4. Reconciliá los tickets en un relato coherente dentro de esta conversación:
   las etapas de la pipeline y sus contratos, la estratificación constitucional,
   las fuerzas de las golden rules, el modelo de estado/journey (camino vigente,
   inmutabilidad, revisión) y la separación de evaluar / rankear / liderar /
   seleccionar en Modeling. Hacé aflorar cualquier contradicción entre tickets
   acá, antes del spec, no dentro de él.
5. Recién entonces ejecutá `/to-spec`.

## Estándar de calidad del spec

El spec debe permitir que un implementador construya MLLC sin releer los 18
tickets:

- Cada decisión resuelta aparece con su rationale y su consecuencia, no solo con
  su resultado.
- Los contratos de etapa se especifican como comportamiento observable —
  propósito, entradas, resultado esperado, decisiones materiales reservadas al
  Data Scientist, condiciones de cierre — sin imponer algoritmos, librerías ni
  nombres físicos.
- La jerarquía de autoridad (constitución efectiva → contrato de etapa → golden
  rule → resultado de etapa) es explícita, y se enuncian sus reglas de
  precedencia.
- Las fronteras de alcance son explícitas: solo de intake a Modeling; sin
  deployment; Spec-Kitti es referencia externa, no una dependencia.
- La terminología coincide exactamente con `CONTEXT.md`; el spec no introduce
  vocabulario nuevo.
