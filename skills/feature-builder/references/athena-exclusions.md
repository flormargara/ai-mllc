# Exclusiones de Athena

Esta tabla define las ubicaciones que `feature-builder` omite al explorar el data lake. Leé la tabla
antes de invocar `athena-lake-explorer` y pasá las coincidencias como exclusiones en la delegación.

`*` coincide con cualquier catálogo. Aplicá únicamente las exclusiones escritas aquí. La ausencia de
una ubicación en la tabla no permite inferir si es adecuada o inadecuada para idear features.

| Catálogo | Schema | Motivo |
|---|---|---|
| `*` | `apps` | Capa operativa usada para disponibilización interna y resultados de modelos, no como fuente de ideación. |
