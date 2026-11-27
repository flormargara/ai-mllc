# MLLC

MLLC acompaña a un Data Scientist desde un PRD hasta una solución de modelado
evaluada, organizando el trabajo en una pipeline de etapas que un agente ejecuta
y el Data Scientist conduce. El núcleo determinista posee el estado; el agente
hace el trabajo pesado; **ninguna etapa cierra sin una decisión humana explícita**.

- Concepto y vocabulario del dominio: [`CONTEXT.md`](CONTEXT.md).
- Visión general del producto propuesto: [`docs/mllc-tool-overview.md`](docs/mllc-tool-overview.md).

Esta guía es práctica: cómo instalar la herramienta y **recorrer la etapa de intake**
de punta a punta, hoy.

## Qué se puede probar hoy

La pipeline tiene seis etapas obligatorias: `intake → understand → observe → features → dataset → model`, más una séptima opcional aguas abajo, `deploy`, que productiviza la solución seleccionada y se recomienda sin empujar.

- **`intake` corre con una skill nuclear real** (`frame-initiative`): destila el PRD
  en una **iniciativa de modelado** y produce un *snapshot tipado* donde cada
  afirmación lleva su estado epistémico.
- **Antes del intake, un discovery opcional** (`/mllc-discovery`, con la skill
  `discover-initiative`, por ahora solo en Claude Code): cuando no hay PRD,
  conversa con quien pide el modelo, deja `DISCOVERY_LOG.md` y redacta el PRD
  que lee el intake. No es una etapa: no escribe en `.mllc/`.
- Las otras cinco etapas ya están renderizadas e invocables, pero todavía son
  *walking-skeleton*: producen contenido de relleno en lugar del trabajo de una
  skill nuclear real. Sirven para ver el flujo completo de estado, no para
  análisis real todavía.

Así que "probar hasta intake" es exactamente la frontera donde hoy hay trabajo real.

## Instalación

La instalación (requisitos, bootstrap para Cursor o Kiro, actualización y
reporte de problemas) está en un solo lugar:
[`docs/alpha-testers.md`](docs/alpha-testers.md). Para Claude Code, ver
[`adapters/claude/README.md`](adapters/claude/README.md). El bootstrap deja instalados
`mllc-core` (y `mllc-kiro` en Kiro), que usa el flujo por CLI de más abajo.

## Probar intake

### Opción A — en Kiro, Cursor o Claude Code (experiencia asistida)

Abrí el proyecto bootstrapeado en Kiro (con el agente `mllc`), en Cursor o en Claude Code e invocá:

```
/mllc-intake
```

El agente, siguiendo el contrato de la etapa:

1. te pide qué PRD leer (podés usar [`examples/prd_next_best_product.md`](examples/prd_next_best_product.md));
2. inicializa la iniciativa;
3. compone el **contexto ingenierizado** y corre la skill `frame-initiative`
   para destilar el PRD en el snapshot tipado;
4. registra el resultado y te muestra el frame y su lectura de si la iniciativa
   ya es *utilizable*;
5. te pide **cerrar la etapa** (aceptar, aceptar condicionalmente, devolver o
   descartar) — nada avanza sin tu decisión;
6. al cerrar, recomienda `/mllc-understand`. Usá `/mllc` en cualquier momento
   para ver dónde está parado el recorrido.

### Opción B — por CLI (para entender la mecánica)

El agente, por debajo, no hace más que estas llamadas al núcleo. Podés correrlas a
mano para ver el estado moverse. En Cursor usá `mllc-core` en lugar de `mllc-kiro`:
acepta los mismos subcomandos y argumentos. Desde el proyecto bootstrapeado (donde vive `.mllc/`):

```bash
# 1. Crear (o recuperar) la iniciativa — idempotente
mllc-kiro initialize

# 2. Leer last_seq (el núcleo protege un único escritor con este número)
mllc-kiro inspect

# 3. Componer el contexto de la etapa: resuelve el binding a frame-initiative,
#    y entrega el orden de autoridad, el sobre de resultado y dónde van los artefactos
mllc-kiro compose-context --stage intake

# 4. Registrar el resultado: el sobre + el snapshot tipado como payload.
#    Usá el last_seq del paso 2 como --expected-last-seq.
mllc-kiro record-result --stage intake --expected-last-seq 1 --content '{
  "conclusion": "Iniciativa utilizable: predecir churn para habilitar retención",
  "snapshot": {
    "problema":            {"status": "confirmada",  "text": "churn de clientes premium"},
    "decision_a_habilitar":{"status": "confirmada",  "text": "a quién contactar en la campaña de retención"},
    "entidad_y_poblacion": {"status": "candidata",   "text": "cliente premium activo a la fecha de corte"},
    "desconocidos":        {"status": "desconocida", "text": "horizonte del target todavía sin fijar"}
  }
}'

# 5. Cerrar la etapa con tu decisión (devuelve el result_id en el paso 4)
mllc-kiro inspect   # releé last_seq antes de mutar
mllc-kiro decide --result-id <result_id> --decision aceptar \
  --decided-by data_scientist --expected-last-seq <seq>

# 6. Ver el estado final: intake queda 'vigente' y la etapa recomendada pasa a understand
mllc-kiro inspect
```

Cada comando imprime un sobre JSON con un campo `status`:

- `ok` — el núcleo registró la operación; usá `data`.
- `recoverable` — el núcleo rechazó el pedido y el estado quedó intacto; mirá
  `message` y `suggested_actions` (el caso típico es un `--expected-last-seq`
  viejo: volvé a `inspect` y reintentá).
- `error` — fallo inesperado; mirá `message` y pará.

> El snapshot de arriba es un ejemplo liviano. El `--content` es opaco para el
> núcleo: la forma del snapshot la define la skill `frame-initiative`, que marca
> cada campo como `explícita`, `candidata`, `confirmada`, `desconocida` o
> `contradicha`. La exigencia no es profundidad de análisis, sino que el trabajo
> pase por la skill dentro del contexto ingenierizado.

## Configuración del proyecto

El bootstrap deja tres clases de archivo que **vos** ajustás por proyecto, más uno
que es del framework y no se toca. Esta es la lista de qué hace cada uno, qué
debería contener y cómo construirlo.

### Constitución base — `.kiro/steering/mllc-constitution.md`

- **Qué es:** la carta de proceso y gobernanza del producto, cargada en cada turno.
- **Qué contiene:** orden de autoridad, autoridad proporcional (cuándo pedir una
  decisión humana), cómo cierra una etapa, enmiendas y excepciones. No lleva
  checklists estadísticos, métricas ni nombres de comandos.
- **Cómo se construye:** no se edita por proyecto. Es superficie de producto,
  versionada; el bootstrap la refresca al re-correr. Un cambio mayor sería una
  *enmienda* con confirmación explícita del Data Scientist.

### Constitución local — `.kiro/steering/mllc-constitution-local.md`

- **Qué es:** la capa del proyecto. Compuesta con la base forma la **constitución
  efectiva**. El bootstrap la siembra una vez desde un template y **nunca la pisa**.
- **Qué debería tener:** completás tres secciones; dejar una vacía significa que la
  base aplica sin cambios.
  - **Context** — lo que un agente necesita saber del proyecto: dominio, data
    landscape, personas y roles, convenciones vigentes.
  - **Cross-cutting restrictions** — restricciones que valen en todas las etapas:
    límites de manejo de datos, fronteras de acceso, compliance, cosas que nunca
    hacer acá.
  - **Tooling** — herramientas, entornos y accesos del proyecto; defaults locales
    distintos de la base.
- **Cómo se construye:** editás el archivo a mano. Regla de composición: la local
  **endurece** la base, nunca la afloja; cuando parecen competir, gana la capa dueña
  del tema (base en proceso/gobernanza, local en contexto/restricciones/tooling).

```markdown
## Context
Riesgo crediticio retail. Datos entregados por el cliente como parquet en
`data/raw/`. El Data Scientist conduce; el agente ejecuta. Fechas de corte mensuales.

## Cross-cutting restrictions
Prohibido usar variables de origen étnico, género o religión como features.
Nunca copiar datos fuera de la carpeta del proyecto.
Fuentes excluidas: `data/raw/scores_vigentes/` (salidas de modelos, no son fuente de features).

## Tooling
data-explorer con DuckDB (default). `DATA_SETUP_SQL=sql/views.sql` nombra los
parquet como vistas (`solicitudes`, `pagos`, `clientes`).
```

### Bindings — `.kiro/mllc-bindings.json`

- **Qué es:** qué skill nuclear ejecuta cada etapa y qué skills de soporte puede
  llamar. El bootstrap lo siembra desde los defaults de referencia y **no lo pisa**.
- **Qué contiene:** un objeto `bindings` con una entrada por etapa; cada entrada
  declara `capabilities`, la skill `nuclear` y la lista `support`.
- **Cómo se construye:** editás solo las etapas que querés sobreescribir.
  Sustituir un binding **no cambia el contrato ni el resultado esperado** de la
  etapa: mismo sobre, mismo cierre, distinta musculatura. La skill que nombres
  tiene que existir provisionada en `.kiro/skills/<nombre>/`.

```json
{
  "bindings": {
    "intake": {
      "capabilities": ["frame-initiative"],
      "nuclear": "frame-initiative",
      "support": []
    }
  }
}
```

### Golden rules — catálogo del proyecto (`mllc-golden-rules.md`)

- **Qué es:** las buenas prácticas de Data Science/estadística/ML que guían una
  etapa con una fuerza, en **un único markdown** junto a los bindings
  (`.kiro/`, `.cursor/` o `.github/`). **El núcleo trae cero reglas**; el
  bootstrap siembra una vez un catálogo de referencia (3 reglas en `draft`, una por
  mecanismo) que **no pisa** al reprovisionar. El núcleo lo detecta solo:
  `--catalog-path` es opcional y, si lo pasás, gana.
- **Formato:** una sección por regla, con encabezado `## <id> (v<version>)`, una
  lista `clave: valor` y el enunciado en prosa debajo:

  | Clave | Valores | Significado |
  |---|---|---|
  | `fuerza` | `bloqueante` \| `alerta` \| `sugerencia` | **la fuerza vive acá**, en el catálogo |
  | `etapa` | una de las siete etapas | dónde aplica |
  | `mecanismo` | `check_determinista` \| `atestacion` \| `discusion` | el mecanismo más barato que preserva validez |
  | `estado` | `draft` \| `active` | una `draft` nunca bloquea (resuelve a `sugerencia`) |

  El enunciado viaja en el contexto de la etapa. Una sección mal formada se
  rechaza con un error que nombra la regla. Cambiar el sentido de una regla es una
  versión nueva (otra sección `(v2)`); corregir su redacción no.
- **Cómo se usa:** el **verificador reporta, el núcleo resuelve la fuerza**: el
  verificador nunca nombra una fuerza; solo reporta `outcome` (`cumple` /
  `no_cumple` / `no_aplica` / `evidencia_insuficiente`), `mechanism` y evidencia.

```bash
# 1. Las reglas efectivas viajan en el contexto de la etapa, con su enunciado y la fuerza ya resuelta
mllc-core compose-context --stage model --config-dir .cursor

# 2. Tras registrar un resultado, registrás la evaluación del verificador
mllc-core evaluate-golden-rule --config-dir .cursor \
  --result-id <result_id> \
  --rule-id report-metric-uncertainty --rule-version 1 \
  --mechanism atestacion --outcome cumple \
  --expected-last-seq <seq>
```

  Qué efecto aplica el núcleo:

  - Solo una regla **`active` + fuerza efectiva `bloqueante` + outcome `no_cumple`
    o `evidencia_insuficiente`** marca el resultado como *requiere revisión* y
    mantiene la etapa abierta hasta que el Data Scientist lo resuelva (nueva
    revisión, o `decide --decision revalidar`).
  - `evidencia_insuficiente` bloquea igual que `no_cumple`: la ausencia de evidencia
    no produce un verde artificial.
  - Todo lo demás (`cumple`, `no_aplica`, o fuerza `alerta` / `sugerencia`) se
    registra y se muestra, pero deja la etapa libre para cerrar.
  - Una regla `draft` nunca bloquea, cualquiera sea su `default_force`: sirve para
    probar una práctica antes de activarla.

Las reglas del catálogo de referencia, todas en `draft`:

| Regla (`id`) | Etapa | Fuerza | Mecanismo |
|---|---|---|---|
| `no-credentials-in-artifacts` | dataset | bloqueante | check_determinista |
| `report-metric-uncertainty` | model | alerta | atestacion |
| `rollback-path-agreed` | deploy | alerta | discusion |

## Dónde vive el estado

El estado canónico vive bajo `.mllc/` en el proyecto, y su único dueño es el
núcleo. **No lo edites a mano**: toda lectura y mutación pasa por `mllc-kiro`
(o `mllc-core` directamente). `mllc-kiro inspect` reconstruye la vista compacta
—camino vigente, resultados por etapa con su selección y validez, y la etapa
recomendada— desde el journal.

Si `mllc-kiro` no estuviera disponible, `mllc-core` expone los mismos
subcomandos y argumentos.

## Layout del repositorio

```text
core/                      # mllc-core: el núcleo determinista y su CLI
skills/                    # skills nucleares (fuente compartida, harness-agnóstica)
adapters/kiro/             # el adapter de Kiro (harness de referencia)
  bootstrap.sh             #   instala las CLIs y renderiza la superficie
  bindings.json            #   bindings de referencia (etapa → skill nuclear + soporte)
  steering/                #   constitución, metacontrato, router y tokens /mllc-*
  skills/                  #   skills de superficie del adapter (mllc-operations)
  wrapper/                 #   mllc-kiro: el wrapper fino sobre el núcleo
adapters/cursor/           # el adapter de Cursor (paridad funcional en V1)
  bootstrap.sh             #   instala mllc-core y renderiza la superficie
  bindings.json            #   bindings de referencia (seed del proyecto)
  skills/                  #   /mllc, los siete /mllc-*, metacontrato y operaciones como .cursor/skills/*/SKILL.md
  rules/                   #   constitución y persona como .cursor/rules/*.mdc
  wrapper/                 #   mllc-cursor: el renderer fino (sin wrapper conductual)
adapters/claude/           # el adapter de Claude Code (ver adapters/claude/README.md)
  bootstrap.sh             #   instala mllc-core y renderiza la superficie
  skills/                  #   /mllc, los siete /mllc-*, /mllc-config, metacontrato y operaciones como .claude/skills/*/SKILL.md
  rules/                   #   constitución y persona como .claude/rules/*.md
  wrapper/                 #   mllc-claude: el renderer fino (sin wrapper conductual)
examples/                  # PRDs de ejemplo
docs/                      # documentación para personas (overview, ADRs, dominio)
```

## Correr los tests

```bash
# núcleo
pip install -e ./core && pytest core -v

# adapter (wrapper mllc-kiro)
pip install -e "./adapters/kiro/wrapper[dev]"
cd adapters/kiro/wrapper && pytest -v

# adapter de Cursor (renderer mllc-cursor; smoke de activación)
pip install -e "./adapters/cursor/wrapper[dev]"
cd adapters/cursor/wrapper && pytest -v
```

En un entorno conda con `langsmith`/`pydantic` instalados puede haber un choque
de versiones al cargar plugins de pytest ajenos a este repo; en ese caso corré
con `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q`.
