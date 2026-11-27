# Adapter de Claude Code

Renderiza la superficie de MLLC en las primitivas nativas de Claude Code. Es una copia del adapter de Cursor con las rutas cambiadas: el núcleo no se toca.

| Pieza | En el proyecto | Cómo la usa Claude Code |
|---|---|---|
| Router, etapas, `/mllc-config` y `/mllc-discovery` | `.claude/skills/mllc*/SKILL.md` | Skills invocables como `/<nombre>` |
| Skills nucleares y de soporte | `.claude/skills/<nombre>/` | Las carga la etapa según su binding |
| Constitución base y persona | `.claude/rules/mllc-constitution.md`, `mllc-agent.md` | Se cargan al empezar cada sesión |
| Constitución local | `.claude/rules/mllc-constitution-local.md` | Igual; es del proyecto y no se pisa |
| Bindings y golden rules | `.claude/mllc-bindings.json`, `.claude/mllc-golden-rules.md` | Los lee `mllc-core --config-dir .claude` |
| Versión | `.claude/mllc-version` | `/mllc` la compara con `mllc-core --version` |

## Instalación

Una sola vez, el entorno de MLLC y `mllc-core` en el PATH (Claude Code no activa venvs):

```bash
cd ~/projects/ai-mllc
python3 -m venv .venv
.venv/bin/pip install -e core -e adapters/claude/wrapper
ln -s ~/projects/ai-mllc/.venv/bin/mllc-core ~/.local/bin/mllc-core
```

En cada proyecto, desde su raíz:

```bash
source ~/projects/ai-mllc/.venv/bin/activate
bash ~/projects/ai-mllc/adapters/claude/bootstrap.sh
```

Volver a correrlo actualiza skills y reglas sin tocar `.mllc/`, los bindings, el catálogo ni la constitución local.

## Diferencias con Cursor

- **Reglas:** `.claude/rules/*.md` sin frontmatter. Claude Code carga todo archivo de esa carpeta salvo que tenga `paths` en el frontmatter.
- **`/mllc-discovery`:** discovery opcional antes del intake, con la skill `discover-initiative`. Sirve cuando no hay PRD: deja `DISCOVERY_LOG.md` y un borrador del PRD. No es una etapa y no escribe en `.mllc/`. Por ahora solo existe en este adapter.
- **Sin `/mllc-issue`:** reportaba al repo del equipo, que ya no existe. Los problemas se anotan en este repo.

## Tests

```bash
cd adapters/claude/wrapper && ../../../.venv/bin/python -m pytest -q
```
