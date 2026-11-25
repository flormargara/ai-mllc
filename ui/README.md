# mllc-ui: panel de seguimiento

El panel de seguimiento es una vista de solo lectura, en el navegador, para seguir una
iniciativa MLLC mientras se trabaja: el estado de cada etapa, las decisiones del Data Scientist,
los resultados de etapa y los artefactos de etapa (reportes `.md`, plots, etc.).

El panel **nunca conduce el flujo**. No registra resultados, no decide, no cambia la vigencia
de nada y no evalúa golden rules. El flujo se conduce desde tu harness; el panel solo lo
refleja. Solo acepta pedidos `GET` y lee el estado a través del `inspect()` del núcleo y del
journal. El núcleo no depende del panel: es opcional y funciona igual sin él.

## Instalar

Desde un checkout del repositorio de MLLC, en el entorno Python que uses para el proyecto
(Python 3.10 o superior):

```
pip install -e ./core
pip install -e ./ui
```

El panel usa solo la biblioteca estándar de Python. Las dos bibliotecas de JavaScript que
necesita (`marked` y `DOMPurify`) ya vienen incluidas; no hace falta npm ni acceso a internet.

Esto deja disponible el comando `mllc-ui` (también `python -m mllc_ui`).

## Levantar el panel

Con un proyecto de demostración, para ver cómo se ve sin tener nada registrado:

```
mllc-ui --demo
```

Imprime `Panel de seguimiento en http://127.0.0.1:8765/`. Abrí esa dirección en el navegador.
La demo es un proyecto temporal con las siete etapas, decisiones, un resultado que requiere
revisión, reportes `.md`, un plot `.png`, un notebook y un archivo sin referenciar. Se elimina
al detener el panel con Ctrl+C.

Con un `.mllc/` real, parado en la raíz del proyecto (el directorio que contiene `.mllc/`):

```
mllc-ui
```

O apuntando a otro `.mllc/`:

```
mllc-ui --root ruta/al/proyecto/.mllc
```

Si todavía no hay una iniciativa en esa raíz, el panel lo dice con un mensaje y empieza a
mostrar el estado solo cuando aparece la primera entrada; no hace falta recargar la página.

## Opciones

| Opción | Por defecto | Qué hace |
| --- | --- | --- |
| `--root RUTA` | `./.mllc` | Directorio `.mllc/` a mostrar. La raíz del proyecto es el directorio que lo contiene. |
| `--demo` | apagada | Muestra un proyecto de demostración temporal en lugar de `--root`. No se combina con `--root`. |
| `--host DIRECCIÓN` | `127.0.0.1` | Dirección en la que escucha. |
| `--port N` | `8765` | Puerto. `0` elige uno libre y lo imprime. |

El panel no tiene autenticación. Mantenelo en `127.0.0.1`; si lo hacés escuchar en otra
dirección, avisa en la terminal, y cualquiera que llegue a esa dirección puede ver tu
iniciativa. Si el puerto está ocupado, termina con un mensaje; elegí otro con `--port`.

## Qué muestra

El panel es un tablero de una sola pantalla: la página no scrollea, solo scrollean la lista y los
visores. Se actualiza solo, cada unos 2 segundos, cuando entra una entrada nueva al journal o
cambia un artefacto visible. Al actualizarse, ningún visor se cierra: cada uno, también los
plegados en pestañas, sigue mostrando lo mismo, en la misma posición, y un archivo que no cambió
no se vuelve a pedir. Si pierde la conexión con el
servidor, lo avisa, muestra lo último que recibió y reintenta.

- **Barra superior.** La iniciativa, el camino vigente, si el panel está en vivo o sin
  conexión, y el botón de tema (ver abajo).
- **Etapas.** A la izquierda, las siete etapas en orden (intake, understand, observe, features,
  dataset, model, deploy), cada una con un punto del color de su estado (verde `Vigente`, ámbar
  `Requiere revisión`, azul `En exploración`, gris `Pendiente` y `Fuera del camino`), la cantidad
  de resultados y la marca "siguiente" en la etapa recomendada. Debajo, **Historia**.
- **Resumen.** Una franja con la etapa siguiente (y una barra con cuánto del camino está hecho),
  la cantidad de resultados (y cuántos vigentes), las decisiones (y la última) y los bloqueos
  (los resultados que requieren revisión). La etapa siguiente y cada bloqueo se pueden cliquear:
  abren esa etapa o ese resultado.
- **Lista.** Con Historia elegida, todas las entradas del journal (iniciativa creada, resultado,
  decisión y evaluación de golden rule), la más reciente arriba. Con una etapa elegida, primero
  sus resultados (el vigente arriba), después sus decisiones y al final sus archivos (ver abajo).
- **Visores.** Un clic en la lista, en las etapas o en el resumen reemplaza lo que muestra el
  visor enfocado (ver [Visores lado a lado](#visores-lado-a-lado)). De un resultado muestra los campos del sobre que están presentes, la selección y la
  validez, las decisiones (quién, cuándo y por qué, o "sin justificación"), las evaluaciones de
  golden rules (regla, versión, resultado y fuerza), de qué otros resultados depende y los
  archivos que referencia. De un archivo muestra en la cabecera su ruta y el resultado que lo
  produjo, o "sin referenciar", y en el cuerpo su contenido (ver abajo).

Al abrir el panel, la lista muestra la Historia y el visor el resultado principal de la etapa
siguiente recomendada. Al elegir una etapa, el visor abre su resultado vigente, o el más reciente
si no tiene vigente.

### Qué guarda el link

La dirección de la página guarda lo que se está mirando: la etapa elegida (o la Historia), los
visores visibles en su orden, los plegados en pestañas y cuál tiene el foco. Recargar la página,
o abrir el link en otra pestaña, vuelve a ese mismo estado. Todo va después del `#`, así que el
servidor no interviene y el link funciona igual detrás de un proxy con prefijo. Por ejemplo:

```
#etapa=model&v=result|model|<id>&v=file|model|mllc-artifacts/model/curva_roc.png&t=result|intake|<id>&f=1
```

`etapa` es la etapa elegida (sin `etapa`, la Historia); cada `v` un visor visible, en orden;
cada `t` una pestaña; `f` la posición del visible con foco, contando desde 0. Cada visor se
nombra como `result|<etapa>|<id>`, `file|<etapa>|<ruta>` o `stage|<etapa>|`, con `&`, `=`, `#`
y `%` codificados.

- Un link `#etapa=<etapa>` solo, sin visores, abre esa etapa con su resultado vigente; sin
  `etapa` ni visores, el panel arranca como siempre.
- Si en la ventana entran menos visores que los del link, queda visible el que tenía foco y los
  primeros; los demás pasan a pestañas.
- Si el link nombra un resultado o un archivo que ya no está, ese visor lo dice y el resto del
  panel funciona normalmente. Lo que no se entiende del link se ignora.
- Navegar dentro del panel reemplaza la dirección y no agrega entradas al historial del
  navegador: "Atrás" vuelve a la página anterior al panel.

### Visores lado a lado

Los visores forman un mosaico: se pueden mirar varios resultados o archivos a la vez, sin nada
que se arrastre ni flote.

- **Abrir al lado.** Un clic reemplaza lo que muestra el visor enfocado. Ctrl+clic (Cmd+clic en
  Mac) sobre un ítem de la lista, una etapa del sidebar o un link dentro de un visor (los archivos
  de un resultado, el resultado del que depende, el resultado que produjo un archivo) suma un
  visor al lado del enfocado. Los ítems de la lista y los links de los visores tienen además el
  botón ⧉, que hace lo mismo.
- **Cuántos entran.** Depende del ancho de la ventana: más de 1600 px, tres (uno grande a la
  izquierda y dos apilados a la derecha); entre 1100 y 1600 px, dos en mitades; menos de 1100 px,
  uno. Con uno solo, la lista queda detrás del botón "Mostrar lista", que la abre como columna, y
  el sidebar se reduce a un riel con los puntos de estado de las etapas.
- **Pestañas.** Los visores que no entran se pliegan a pestañas en la barra de arriba de los
  visores, junto al contador `visibles/capacidad` y la ayuda "Ctrl/Cmd+clic o ⧉ abre al lado".
  Cada pestaña tiene su ✕ para cerrarla.
- **Controles de cada visor.** ✕ lo cierra. ⤢ lo deja solo y pliega los demás a pestañas, sin
  cerrarlos. El visor enfocado se marca con el color de acento; en la lista, lo que muestra el
  visor enfocado se resalta y lo que muestra otro visor visible lleva una marca gris.

El foco y el plegado siguen estas reglas:

- Un clic sobre algo que ya está visible solo le da foco. Si está plegado, toma el lugar del
  visor enfocado, y ese pasa a pestaña.
- Un clic sobre algo nuevo reemplaza el contenido del visor enfocado; si no hay ninguno, lo abre.
- Abrir al lado algo nuevo lo inserta después del enfocado; algo plegado vuelve como visible.
- Si los visibles no entran, se pliega el que hace más tiempo que no tiene foco, nunca el
  enfocado. Redimensionar la ventana pliega o despliega visores, nunca los cierra.
- Al cerrar un visor, o al agrandar la ventana, las pestañas vuelven a ocupar los lugares libres,
  empezando por la plegada más recientemente. Si se cerró el enfocado, el foco pasa al visible
  usado más recientemente.

## Artefactos referenciados y sin referenciar

Un artefacto de etapa es un archivo que una etapa produce, por ejemplo un reporte `.md` o un plot.
La lista de la etapa elegida muestra sus archivos:

1. Primero los artefactos **referenciados**: los que los resultados de la etapa declaran en sus
   referencias. Muestran a qué resultado pertenecen. Si el archivo referenciado no existe, se
   marca "archivo no encontrado".
2. Después los artefactos **sin referenciar**: los archivos que están en
   `mllc-artifacts/<etapa>/` (en cualquier subdirectorio) pero que ningún resultado referencia.
   Se marcan "sin referenciar". No se listan los archivos temporales: `scratch/` directamente
   bajo `mllc-artifacts/<etapa>/` y los archivos o directorios ocultos (su nombre empieza con `.`),
   los mismos que el núcleo no registra como salidas. Si un resultado referencia un archivo de
   `scratch/`, se muestra como referenciado.

Las rutas se resuelven solo dentro de la raíz del proyecto. Una ruta con `..`, una ruta absoluta
o un enlace simbólico que salga de la raíz se marca "ruta no permitida" y nunca se lee.

Lo que se ve es el **contenido actual en disco**, no el que había cuando se registró el
resultado. El registro de un resultado fija su sobre y sus referencias, no el contenido de los
archivos a los que apuntan. Si alguien edita un reporte después, el panel muestra la edición.

## Qué se dibuja y qué no

| Tipo | Cómo se muestra |
| --- | --- |
| `.md` | Como HTML, saneado: no sobreviven scripts, atributos de eventos, enlaces `javascript:`, frames ni formularios. Las imágenes se muestran solo si apuntan con una ruta relativa a un archivo del proyecto que el panel lista (por ejemplo `![Curva ROC](curva_roc.png)` junto al `.md`, o `../features/importancia.png`); una imagen con URL externa, `data:` o ruta absoluta se descarta. Si las bibliotecas no cargan, se muestra el texto. |
| `.png`, `.jpg`, `.svg` | Como imagen. Un `.svg` es solo una imagen: un script dentro no se ejecuta. |
| `.sql`, `.json`, `.yml`, `.log`, `.txt` | Texto monoespaciado; el marcado que contengan se muestra, no se interpreta. |
| `.csv` | Texto monoespaciado cortado a las primeras 200 líneas o 256 KiB, lo que ocurra primero, con un aviso visible de cuántas líneas se muestran. |
| `.html` | En un `iframe` aislado (`sandbox`, sin acceso a la página ni a su API, y sin red). Puede ejecutar sus propios scripts. |
| Cualquier otro, incluido `.ipynb` | Solo el nombre y la ruta. El contenido no se envía al navegador. |

Los archivos de más de 10 MiB no se muestran. Todo el contenido se sirve sin interpretación del
navegador, sin caché y con una política de seguridad restrictiva.

## Tema claro y oscuro

El panel tiene un tema claro y uno oscuro. Al abrirlo usa el del sistema (o el del navegador) y
cambia solo si cambia esa preferencia. El botón al final de la barra superior elige el otro
tema a mano; su nombre dice a cuál cambia. La elección queda guardada en el navegador y se
mantiene al recargar; desde ese momento el panel ya no sigue al sistema. Si el navegador no
deja guardarla, la elección dura hasta recargar.

Los dos temas usan los mismos colores con otros valores, definidos en
`src/mllc_ui/static/css/tokens.css`: un único acento violeta y los colores de estado con el
mismo significado en ambos. El contenido de los archivos (markdown, tablas, código, texto y csv)
sigue el tema; las imágenes y los reportes html mantienen su fondo claro propio.

## Bibliotecas incluidas

`marked` y `DOMPurify` son el único código de terceros que corre la página. Están copiados en
`src/mllc_ui/static/vendor/` en versiones exactas, con sus licencias y un README que registra la
versión y el hash de integridad de cada una y cómo volver a verificarlos. La página las carga de
su propio origen y no hace pedidos a ningún otro: funciona sin acceso a internet.

Para dibujar un tipo de archivo nuevo se registra un renderizador en
`src/mllc_ui/static/js/artifact_renderers.js`; los tipos sin renderizador muestran solo nombre y
ruta.

## Usarlo desde SageMaker con un IDE remoto

Con el IDE (Kiro o Cursor) conectado por remoto a SageMaker, el panel corre en la máquina
remota y el navegador en la tuya, así que hay que exponer el puerto.

1. En la terminal del IDE remoto, parado en la raíz del proyecto, levantá el panel:

   ```
   mllc-ui
   ```

   Dejalo en `127.0.0.1`: el reenvío del IDE alcanza para llegar hasta él, y así el panel no
   queda expuesto en la red.
2. Reenviá el puerto `8765` con el IDE, desde su vista de puertos (si el IDE detecta la
   dirección impresa en la terminal, puede reenviarlo solo).
3. Abrí en tu navegador la dirección local que te indica el IDE para ese puerto, normalmente
   `http://localhost:8765/`.

Si el puerto local está ocupado, o querés otro, elegí uno con `--port` y reenviá ese.

### Si el reenvío no abre

Como alternativa, hay dos caminos.

Un proxy que monte el panel bajo un prefijo de ruta, por ejemplo el de Jupyter o Studio
(`https://<servidor>/proxy/8765/`). El panel pide sus recursos y su API con direcciones
relativas al documento (`static/...`, `api/...`), así que funciona bajo cualquier prefijo que el
proxy quite antes de reenviar. Abrí la dirección **con la barra final** (`.../proxy/8765/`): sin
ella el navegador resuelve las direcciones relativas contra el directorio superior y la página no
carga sus recursos. Si el proxy no redirige por su cuenta, el panel no puede corregirlo desde su lado: recibe la
misma ruta `/` en ambos casos.

Un túnel SSH hacia el puerto del panel, que lo sirve en la raíz de una dirección propia:

```
ssh -L 8765:127.0.0.1:8765 <usuario>@<host-remoto>
```

y abrí `http://localhost:8765/`.

## Tests

```
cd ui && pytest
```

Las pruebas de scripts corren con Node si está instalado y se omiten si no. Las pruebas de
seguridad del markdown que usan un navegador real corren si Playwright y Chromium están
instalados (`pip install playwright && playwright install chromium`) y se omiten si no.
