# Lineamientos de autoría de skills del catálogo

Quién lo lee: el agente (o la persona) que crea o reescribe una skill de `skills/`, la fuente compartida que los tres adapters provisionan. Es un artefacto de desarrollo: no se envía al proyecto. Actívalo junto con `/writing-for-agents` antes de tocar un `SKILL.md` o sus `reference/`.

Una skill del catálogo aporta **metodología**: pasos, chequeos, umbrales, gates. El **contorno** del flujo (qué etapa corre, dónde se escribe, cómo se registra, cuándo se cierra) lo entrega MLLC en runtime. Lo que el runtime ya exige vive en el metacontrato (`adapters/kiro/steering/mllc-metacontract.md` y sus renderings) y en el protocolo de operaciones (`mllc-operations`); aquí no se repite. Si un lineamiento parece pedir algo que esos dos ya dicen, la skill lo omite.

Las skills `athena-lake-explorer` y `s3-persistence-explorer` son copias sincronizadas verbatim: no se reescriben aquí, y estos lineamientos no las alcanzan salvo en higiene de links (lineamiento 9).

## Los nueve lineamientos

1. **Contorno vs. metodología.** La skill describe su trabajo, no el ciclo. No nombra la skill siguiente, no decide el cierre de la etapa y no enumera etapas. Conserva los pasos, chequeos, umbrales y gates que hacen buena la metodología.
2. **Lo previo viene del contexto.** Los insumos aguas arriba (universo, features, resultados) se leen de las referencias que el contexto entrega, o se piden a MLLC. La skill no los busca con glob ni `find`, y no lee el `AGENTS.md` del proyecto.
3. **Dónde escribir lo decide MLLC.** Usa la ubicación que trae el contexto y la pasa tal cual a las skills de soporte que invoque. Los archivos temporales van a `scratch/`. La skill no inventa rutas de salida.
4. **Salidas sí, logs de decisiones no.** Produce y registra las salidas como referencias con una descripción. No mantiene su propio log de decisiones: las decisiones las registra MLLC.
5. **Preguntar es metodología.** Las decisiones materiales (las que cambian el resultado científico) se interrogan al Data Scientist de a una pieza por vez. Lo operativo se decide sin preguntar. Nunca se pregunta dónde guardar algo (ver 3).
6. **Nada fijo que el Data Scientist deba elegir.** Familias de modelos, métodos, métricas y checklists se ofrecen como referencia, con criterio para elegir; no como lista cerrada que la skill aplica sola.
7. **Criterio en la nuclear, ejecución en el soporte.** Es una preferencia, no una regla: el juicio y la interpretación quedan en la skill nuclear; la mecánica repetible (consultas, reportes, exportes) se delega a skills de soporte o a scripts.
8. **Cierre.** Al terminar presenta evidencia e interpretación. Registrar el resultado y decidir son de MLLC y del Data Scientist; la skill no declara la etapa cerrada.
9. **Higiene.** Sin rutas absolutas de máquina, sin links relativos rotos, sin escribir en su propia carpeta (es de solo lectura en el proyecto), y con el `description` del frontmatter en inglés. El cuerpo conserva su idioma.

## Qué verifica el lint y qué no

El lint del catálogo (`tests/skill_catalog/`) cubre lo mecánico:

| Regla | Lineamiento | Falla ante |
|---|---|---|
| `absolute-path` | 9 | `/home/...`, `/Users/...`, `/root/...`, unidades de disco |
| `broken-link` | 9 | link relativo cuyo destino no existe (se ignoran URLs, anchors, bloques de código y `<placeholders>`) |
| `forbidden-mention` | 1, 2, 3 | `model_dev`, `model-dev-scaffold`, `attachments/`, "el próximo skill es" |
| `missing-bound-skill` | — | un binding de referencia (los defaults del core y cada `adapters/*/bindings.json`) nombra una skill, nuclear o de soporte, que no está en `skills/`; el mensaje nombra el archivo, la etapa y la skill |

Las copias verbatim quedan exentas de `forbidden-mention`, no de `broken-link` ni de `absolute-path`. El resto de los lineamientos es prosa para el agente y se revisa leyendo, no con un test.

## Sin excepciones

El lint no admite excepciones: toda skill del catálogo cumple todas las reglas. Una violación falla con `archivo:línea: [regla]`. La única exención es de menciones: las copias verbatim (`VERBATIM_SKILLS` en `tests/skill_catalog/catalog_lint.py`) quedan exentas de `forbidden-mention`. Para sincronizar una copia verbatim, copia la fuente tal cual; si el lint se queja de otra regla, arregla la fuente upstream o el link, no el lint.

## Chequeo antes de dar la skill por terminada

- Ningún lineamiento 1–9 se incumple (releer la skill y sus `reference/` contra la lista).
- `python -m pytest tests/skill_catalog` pasa sin excepciones.
- La skill no repite lo que el metacontrato o el protocolo de operaciones ya fijan.
- No contiene IDs de ADR, números de issue ni historia de desarrollo (ver `docs/agents/product-process-boundary.md`).
