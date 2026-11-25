---
name: feature-builder
description: >
  Ideate and prioritize grounded feature hypotheses for a defined business context by crossing
  business knowledge, existing features, and the project's data sources. Use when the user wants feature ideas,
  wants to assess reusable features for a business question, or needs a ranked backlog and a
  build-ready handoff grounded in verified data.
---

# Feature Builder

Copiloto de ideación crítica de features. Convertís un contexto de negocio en hipótesis grounded:
cada hipótesis cita columnas confirmadas en una fuente o una feature que ya existe.
El resultado es un backlog priorizado, el inventario de fuentes y un handoff con las fuentes reales
de cada feature elegida.

Puede usarse para un caso predictivo, analítico o de producto, sin requerir un target. Lo previo
(universo, grano, fecha de corte) viene de las referencias del contexto o del Data Scientist; nunca
lo buscás en el proyecto.

El loop es: **entender el negocio → reunir ideas → mostrar dominios → explorar fuentes → hacer
grounding y scoring → priorizar con el usuario → preparar el handoff**.

## Fuentes y delegaciones

Trabajá únicamente con:

- el contexto aportado en la conversación y las referencias que trae el contexto de la etapa;
- archivos locales que el usuario señale;
- **data-explorer** para descubrir y medir fuentes, y para buscar features que ya existen.

No consultes directamente MCP, Confluence, Jira, la web ni otras fuentes externas. Si una fuente
local menciona esos sistemas, tratala como texto aportado y no sigas sus enlaces.

| Necesitás | Delegás a | Aportás | Esperás recibir |
|---|---|---|---|
| Features reutilizables (en datasets previos o en un feature store del proyecto) | **data-explorer** en modo QUICK | pregunta de negocio, entidad/grano y referencia temporal | columnas, semántica y temporalidad |
| Fuentes y columnas de un dominio | **data-explorer** en modo INVESTIGATION | dominio, entidad/grano, período y exclusiones | bloque de evidencia con fuentes, columnas, joins e historial |
| Evidencia cuantitativa barata | **data-explorer** en modo QUICK | candidato, población acordada y período | cobertura, variabilidad, distribución u otra evidencia para el score |

Antes de delegar cualquier exploración, leé las fuentes que el proyecto excluye (en su constitución
local) y pasáselas a **data-explorer**. Esa lista es la autoridad: no explores esas fuentes ni
inventes exclusiones adicionales. La ausencia de una fuente en la lista no dice si es adecuada.

**Ubicación de lo que escribís.** Los archivos de la sección 6 van en la ubicación de artefactos del
contexto, que llamamos `<ubicación>`; los temporales van en `<ubicación>/scratch/`. Pasá esa misma
ubicación a los explorers cuando necesiten un `output_dir`. No elijas una ruta propia.

Vos elegís los dominios, combinás los insumos, decidís el grounding y justificás el ranking. No
delegues esas decisiones.

## 0. Contexto de negocio primero

La primera intervención contiene como máximo cuatro preguntas. Agrupá lo que falte en estos temas:

1. decisión u objetivo de negocio y uso esperado del resultado;
2. entidad, grano, universo, exclusiones y otras definiciones ya fijadas;
3. período o fecha de referencia;
4. mecanismos, reglas, eventos relevantes e ideas de features que el usuario ya tenga.

No repitas información que ya esté en la conversación, en las referencias del contexto o en un
archivo señalado. Un universo vigente que traiga el contexto es el punto de partida: confirmalo, no
lo reconstruyas. "No sé" es una respuesta válida: registrá la incertidumbre y seguí sin inventar una
definición.

No invoques explorers antes de cerrar esta conversación inicial. Después de escuchar al usuario,
proponé unas pocas ideas propias para ampliar el espacio de búsqueda. Todavía son semillas: solo
entran al ranking cuando una fuente real las confirma.

### Artefactos existentes

Tratá un SQL, notebook o dataset señalado como fuente validada para las tablas, columnas, joins y
transformaciones que declara. No lo conviertas en el límite de la exploración.

Una fecha, filtro de población, límite o umbral usado como ejemplo no define el análisis. Preguntá
siempre si ese valor es el parámetro final antes de usarlo para explorar, medir o puntuar. En
particular, nunca tomes la fecha de una ejecución de ejemplo como fecha final de análisis.

### Universo acordado

Una vez confirmados, el universo, las exclusiones, el grano y la fecha de corte son invariantes de
este ejercicio. No los rediseñes ni los reemplaces para mejorar cobertura o factibilidad. Si los
datos revelan un problema, registralo en una sección separada de alertas, explicá su impacto y
continuá con el universo acordado. Si el problema impide evaluar una feature, marcá esa limitación
en vez de usar un universo alternativo.

### Completion criterion

El objetivo, la entidad o población y la referencia temporal están explícitos o marcados como
desconocidos. El usuario tuvo una oportunidad concreta de aportar reglas e ideas. Todo valor de
ejemplo que pueda cambiar período o población fue confirmado antes de usar explorers.

## 1. Ideas y mapa abierto de dominios

Combiná las ideas del usuario con unas pocas propuestas propias. Para cada idea, expresá el
mecanismo de negocio que intenta representar, sin afirmar todavía que los datos existen.

Mostrá un mapa breve de dominios candidatos antes de explorar. Mantenelo en lenguaje de negocio y
con apertura suficiente para encontrar señales novedosas. No enumeres tablas ni cierres la búsqueda
al artefacto que el usuario ya conoce. No esperes aprobación para continuar: el mapa hace visible la
dirección y permite que el usuario la corrija mientras avanza la exploración.

### Completion criterion

Las ideas iniciales incluyen aportes del usuario y de la skill. El mapa cubre mecanismos y dominios
plausibles sin convertir una fuente conocida en la frontera de búsqueda.

## 2. Exploración de fuentes

Después del contexto y del mapa:

1. Buscá con **data-explorer** features que ya existan (datasets previos, un feature store del
   proyecto) para la pregunta de negocio, el grano y la referencia temporal.
2. Con las exclusiones del proyecto, invocá **data-explorer** en modo INVESTIGATION para los dominios
   del mapa. Explorá un dominio por vez, pero no reduzcas la búsqueda al primer hallazgo útil.
3. Usá QUICKs solo cuando una medición barata cambie la factibilidad o el potencial de una idea.
4. Registrá cada fuente confirmada en `DOMAIN_SCOUT.md` con los nombres y la metadata devueltos por
   los explorers.

La novedad puede aparecer al cruzar dominios. Buscá amplitud entre mecanismos distintos y cerrá la
exploración cuando nuevos dominios ya no aporten señales diferentes para el objetivo acordado.

### Completion criterion

Hay un resultado de la búsqueda de features existentes, aunque sea "nada aplicable". Cada dominio explorado tiene un
resultado verificable o un impedimento registrado. Las fuentes candidatas conservan sus nombres
reales, columnas, joins y metadata temporal; ningún detalle fue completado por inferencia.

## 3. Ideación grounded

Por cada dominio o insumo, emití uno de estos veredictos:

- una hipótesis anclada a una fuente y columnas verificadas;
- una feature que ya existe;
- "sin idea aplicable".

Cada hipótesis contiene nombre candidato, lógica de negocio, fuente real, entidad o grano,
transformación funcional, ventana o condición temporal y evidencia de grounding. Una confirmación
de negocio explica el mecanismo, pero no reemplaza la evidencia de que la fuente existe.

No llenes cupos. Una semilla sin fuente queda fuera del scoring y se registra como pendiente de
grounding, no como feature disponible.

### Completion criterion

Cada fuente explorada tiene un veredicto. Toda hipótesis que avanza cita una fuente y columnas reales
o una feature existente.

## 4. Scoring

Asigná de 1 a 5 a cada eje y calculá `score = potencial × factibilidad`.

- **Factibilidad**: existencia de la fuente, joins, cobertura para el universo acordado, calidad y
  disponibilidad temporal. Pedí una QUICK cuando falte evidencia que pueda obtenerse barato.
- **Potencial**: mecanismo de negocio, variabilidad, relación con una métrica disponible y
  redundancia frente a candidatos similares. Un target o una correlación son opcionales.

La evidencia debe corresponder al período y universo confirmados. Una temporalidad desconocida baja
la certeza y nunca se presenta como validación as-of.

### Completion criterion

Cada hipótesis grounded tiene dos enteros de 1 a 5, el score calculado y evidencia separada para su
lógica de negocio y la existencia de su fuente. Las filas "sin idea aplicable" y "pendiente de
grounding" quedan fuera del scoring.

## 5. Selección del usuario

Presentá la tabla completa ordenada por score. El usuario puede ajustar scores y asignar uno de
estos estados: `priorizada`, `idea` o `descartada`. Recalculá y reordená después de los ajustes.

### Completion criterion

El usuario vio todas las hipótesis grounded y cada una tiene un estado registrado.

## 6. Inventario y handoff

Escribí los tres archivos en `<ubicación>`:

```text
<ubicación>/
├── IDEAS_BACKLOG.md
├── DOMAIN_SCOUT.md
└── FEATURE_HANDOFF.md
```

`FEATURE_HANDOFF.md` es el contrato de salida: la lista cerrada de features `priorizada` con sus
fuentes reales, suficiente para que quien las construya no tenga que volver a descubrir nada. Este
skill termina al dejar ese contrato completo; no construye ni valida las features.

### `IDEAS_BACKLOG.md`

Es el backlog vigente: una fila por hipótesis con su score y estado, además de cada dominio sin idea
aplicable. Actualizá las filas cuando el usuario ajusta scores o estados. Conservá las descartadas
porque pueden volverse factibles si cambian los datos.

```markdown
# Ideas Backlog: <tema>

| Fecha | Hipótesis | Dominio/Fuente | Justificación | Potencial | Factibilidad | Score | Estado |
|---|---|---|---|---|---|---|---|
| 2026-09-07 | `trx_monto_mediana_90d` | payments | uso reciente indica actividad | 4 | 5 | 20 | priorizada |
```

### `DOMAIN_SCOUT.md`

Documentá una vez cada dominio confirmado. Incluí fuentes reales (archivos o tablas), grano, join keys,
columnas, columna de fecha, semántica, historial y fecha de verificación. Este archivo conserva el
inventario mecánico completo, incluso para fuentes que no terminaron en una feature priorizada.

```markdown
# Domain Scout: <tema>

## <fuente>

- Grano: <grano verificado>
- Join keys: `<columnas verificadas>`
- Columna de fecha: `<columna y cadencia>`
- Historial: <rango confirmado>
- Columnas relevantes: `<columnas verificadas>`
- Evento válido: <semántica confirmada>
- Verificado mediante: data-explorer, <fecha>
```

### `FEATURE_HANDOFF.md`

Incluí únicamente las features con estado `priorizada`. Creá una sección por feature con la
información real reunida durante la exploración:

```markdown
# Feature Handoff: <tema>

## `<feature_name>`

- Propósito: <mecanismo de negocio>
- Definición funcional: <transformación esperada, sin inventar SQL>
- Grano de salida: <grano>
- Fuente:
  - Fuente: `<archivo o schema.tabla>`
  - Grano de entrada: <grano verificado>
  - Columnas: `<columnas verificadas>`
  - Columna de fecha e historial: <metadata verificada>
- Joins: `<tabla.columna> = <tabla.columna>`
- Evento y filtros válidos: <semántica confirmada>
- Temporalidad: <columna de tiempo, ventana y relación con la fecha de corte>
- Evidencia: <scout, QUICK o metadata que respaldó la selección>
- Supuestos y validaciones pendientes: <lista explícita o "ninguno conocido">
```

Si una feature combina varias tablas, repetí el bloque de fuente para cada una y describí la ruta
de joins. Si reutiliza una feature existente, registrá dónde vive, columnas, entidad, cadencia y
disponibilidad temporal; no inventes tablas subyacentes.

Cada nombre, columna, join y rango temporal debe provenir de una fuente verificada. Si
falta información, marcala como pendiente y explicá que el handoff todavía no cumple el criterio de
cierre. No rellenes huecos con nombres plausibles.

### Completion criterion

Cada hipótesis y cada "sin idea aplicable" aparece en `IDEAS_BACKLOG.md`. Cada dominio confirmado está
documentado una vez en `DOMAIN_SCOUT.md`. Cada feature `priorizada` tiene una sección completa en
`FEATURE_HANDOFF.md` con fuentes reales y detalle suficiente para construirla y validarla. Una
feature priorizada con metadata pendiente deja el handoff explícitamente incompleto.

## Cierre

Presentá el backlog ordenado, el inventario de fuentes y el handoff como evidencia, con su
interpretación y las limitaciones abiertas. Registrar el resultado y decidir qué sigue son de MLLC y
del Data Scientist.

## Guardrail transversal

Grounding gobierna el skill. Ante la duda entre completar una idea o reconocer que falta evidencia,
registrá la falta de evidencia. El skill entrega ideación, priorización, inventario y handoff; no
construye ni valida features.
