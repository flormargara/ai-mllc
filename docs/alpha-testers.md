# Probar MLLC

Instalá MLLC en un proyecto tuyo (Kiro o Cursor), recorrelo de punta a punta y contanos qué tal te fue. No hace falta modificar MLLC.

Necesitás git, Python 3.12 o superior, `uv` o `pip`, y acceso de lectura a [itti-data/pr-ai-mllc](https://github.com/itti-data/pr-ai-mllc). Si querés que el reporte se publique solo, también `gh` autenticado (opcional).

## Instalar

Cloná MLLC una vez por máquina y corré el bootstrap de tu harness desde la raíz de tu proyecto (`kiro` o `cursor`):

```bash
git clone https://github.com/itti-data/pr-ai-mllc.git ~/mllc
cd <tu-proyecto>
bash ~/mllc/adapters/<kiro|cursor>/bootstrap.sh
```

Si tu `python3` es anterior a 3.12, activá antes un entorno con uno más nuevo (`uv venv --python 3.12 .venv && source .venv/bin/activate`); el bootstrap instala en el Python activo y te avisa si falta algo.

Para comprobar que quedó: abrí el proyecto en Kiro (con el agente `mllc`) o en Cursor e invocá `/mllc`. Debería decirte dónde está el recorrido.

El bootstrap no toca `.mllc/` y se puede volver a correr cuando quieras.

## Probar

1. Invocá `/mllc-intake` y pasale un PRD real, o [`examples/prd_next_best_product.md`](../examples/prd_next_best_product.md) si preferís probar con uno de ejemplo.
2. Cerrá la etapa con tu decisión. `/mllc` te recomienda la siguiente.
3. Seguí recorriendo las etapas hasta donde quieras.

Qué esperar:

- **`intake` es real:** destila el PRD en una iniciativa con un snapshot tipado.
- **El resto de las etapas son esqueleto:** se invocan, mueven el estado y piden tu decisión, pero producen contenido de relleno. Eso es esperado, no un bug.
- **Cada etapa cierra con una decisión tuya.** Nada avanza sin ella.

Si querés ver el estado en el navegador, hay un panel opcional: [`ui/README.md`](../ui/README.md).

## Reportar

En cualquier momento, invocá `/mllc-issue`. Arma el reporte con la versión, el harness y la etapa, te muestra el borrador y lo publica solo cuando confirmás. Si no tenés `gh`, te deja el borrador y un enlace para abrir en el navegador.

Sin agente, usá el formulario **Reporte de alpha** en [Issues](https://github.com/itti-data/pr-ai-mllc/issues/new/choose). Alcanza con contar qué pasó; el resto es opcional.

No importa si es un error, algo confuso o una idea: todo sirve.

## Actualizar

```bash
git -C ~/mllc pull
cd <tu-proyecto>
bash ~/mllc/adapters/<kiro|cursor>/bootstrap.sh
```

Repetí el bootstrap en cada proyecto donde uses MLLC. Si las notas de la versión (`CHANGELOG.md`) marcan un cambio `BREAKING`, traen la instrucción para tu iniciativa.

## Qué se promete

Durante alpha, lo único que se mantiene compatible es el estado `.mllc/` de tus iniciativas en curso (un cambio incompatible se marca `BREAKING` en el changelog). Los nombres de los comandos `/mllc-*` también son estables. Todo lo demás puede cambiar entre versiones.

Tu proyecto es tuyo: la constitución local y los bindings que el bootstrap siembra se editan libremente (formato en el [README](../README.md#configuración-del-proyecto)). El código de MLLC y `.mllc/` no se tocan a mano.
