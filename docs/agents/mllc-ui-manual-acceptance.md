# Tracking panel (mllc-ui): manual acceptance in Kiro remote and Cursor remote (issue #81)

This is the human acceptance for the tracking panel, run by the Data Scientist from
SageMaker connected remotely to Kiro and to Cursor, using each IDE's port forwarding. It
complements the automated suites in `ui/tests`, which cover the server, the API, path safety
and the page scripts, and which cannot open a port in a real IDE.

**Status: not run.** The agent that wrote this checklist cannot drive either IDE, so no
check below was performed by it and every result cell is empty on purpose. The commands were
run from a shell against a local install (the panel served the demo project, the scratch
project below and an empty root; the fingerprint changed after an artifact edit and after a
new file). That says nothing about the IDE steps: how each IDE detects, forwards and opens the
port is unverified here.

## How to use this document

1. Fill in the environment table once per IDE.
2. Run the checks in order, in each IDE. Checks 1 to 5 (with 2b and 2c) and 7 are the acceptance; check 6 is the
   fallback and is run when forwarding does not open (and may be run anyway to record it).
3. For each check, record the result in its table: `Pass`, `Fail` or `Blocked` (could not be
   attempted, say why), the date and anything you observed that the expected result does not
   say. Leave a cell empty only if you did not run the check.
4. **Every `Fail` becomes its own ticket** in the workspace issue tracker
   (`docs/agents/issue-tracker.md`), one ticket per failure, not one for the whole run. Write
   the ticket number in the `Ticket` column. A failure that only reproduces in one IDE says
   which. A `Blocked` check gets a ticket only if the cause is a defect, not your setup.
5. The acceptance is done when checks 1 to 5 (with 2b and 2c) and 7 are `Pass` in both IDEs, or each `Fail` has a
   ticket and the remaining checks are recorded.

## Preparation (once per remote machine)

In the SageMaker environment, from a checkout of the repository, with the Python environment
you use for the project active:

```
pip install -e ./core
pip install -e ./ui
```

Create a scratch project that outlives the panel (`--demo` deletes its project on exit, and
the live-update check needs files you can edit):

```
python -c "from mllc_ui.demo import build_demo_project; print(build_demo_project('/tmp/mllc-ui-acceptance/proyecto'))"
```

It prints the project root. The directory `/tmp/mllc-ui-acceptance/proyecto` must not exist
beforehand (remove it to start over). It holds the seven stages, a result that requires
review, `.md` reports, `.png` plots, a notebook and an unreferenced file.

Launch the panel on it, from any directory:

```
mllc-ui --root /tmp/mllc-ui-acceptance/proyecto/.mllc
```

It prints `Panel de seguimiento en http://127.0.0.1:8765/`. Leave it running in the IDE's
integrated terminal. If port 8765 is taken, add `--port N` and use `N` everywhere below.

## Environment

| | Kiro remote | Cursor remote |
| --- | --- | --- |
| IDE version | | |
| SageMaker environment (space / instance type) | | |
| How the IDE is connected to SageMaker | | |
| Browser that opens the forwarded port (IDE's own or external, and which) | | |
| Date and who ran it | | |

## Checks

Run each check once in Kiro remote and once in Cursor remote.

### 1. Open the forwarded port

Do: with the panel running in the IDE's terminal, forward port 8765 with the IDE (its ports
view, automatically if the IDE detects the address, or manually) and open the forwarded
address in a browser.

Expected: the page titled "Panel de seguimiento" loads at the forwarded address, with no
blank page or browser error. Note whether the IDE forwarded the port by itself or you had to
add it, and the local address it gave you.

| IDE | Result | Date | Notes (forwarded automatically or manually; address) | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 2. See the dashboard

Do: on the loaded page, look at the whole window, then resize it (for example to about 1300
and 1000 pixels wide).

Expected: the page fits the window and never scrolls as a whole; only the list and the viewers
scroll. Below 1100 pixels the list folds behind "Mostrar lista" and the sidebar narrows to a
rail of status dots (check 2b covers the viewers). The top bar shows the initiative, the "Camino vigente" and "En vivo". The sidebar on the
left shows the seven stages in order (intake, understand, observe, features, dataset, model,
deploy), each with a dot in the colour of its status (`Vigente` green, `Requiere revisión`
amber, `En exploración` blue, `Pendiente` and `Fuera del camino` gray) and a result count,
"siguiente" on Features, and "Historia" below them. The strip of KPIs reads: next stage
Features, 8 results (3 current), 8 decisions and 2 blockers (Features and Model). The list shows
the Historia, newest entry first, and the viewer shows the main result of Features. The page
shows no error and does not say it lost its connection.

Then click "Bloqueos" → "Model": Model is chosen and the viewer shows its result that requires
review. Open `<forwarded address>/#etapa=observe` in a new tab: Observe is chosen and the viewer
shows its current result.

| IDE | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 2b. Viewers side by side

Do: with the window wider than 1600 pixels, choose "Model" and open four items with "abrir al
lado": hover over a row in the list and click its ⧉ button, or Ctrl+click (Cmd+click on a Mac)
the row. Use rows of the list, a stage in the sidebar (Ctrl/Cmd+click only: the sidebar has no
⧉ button) and a file chip inside a result viewer.
Then click the tab, the ⤢ of one viewer and the ✕ of another. Finally resize the window to
about 1300 and then 1000 pixels wide, and back.

Expected: with four open, three are visible, one big on the left and two stacked on the right,
and the fourth is a thin tab in the bar above the viewers, which shows `3/3` and the hint
"Ctrl/Cmd+clic o ⧉ abre al lado". The focused viewer is outlined in the accent colour. Clicking
the tab brings it into the focused viewer's place and that one becomes a tab. ⤢ leaves that
viewer alone and folds the others into tabs; ✕ closes it and a tab takes the free place. At
about 1300 pixels two viewers share the area in halves (`2/2`); at about 1000 pixels one is
visible (`1/1`), the list is hidden behind "Mostrar lista" (which opens it as a column) and the
sidebar is a rail of dots. Resizing folds and unfolds viewers but never closes one: back at the
full width, the same viewers are there. The KPI strip still shows the blocked stages at 1000
pixels.

| IDE | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 2c. The link keeps the view

The page address keeps the chosen stage (or Historia), the visible viewers in order, the ones
folded into tabs and which viewer has the focus, after the `#`.

Do: with the window wider than 1600 pixels, choose "Model", open `curva_roc.png` with "abrir al
lado" and a third item beside it, then ⤢ on one viewer so the others fold into tabs, and click
the other visible viewer, if any, so the focus moves. Note what is shown and reload the page.
Then copy the address into a new tab. Then edit the address: change one viewer's result id or
file name after `v=` to something that does not exist, and reload. Then replace the whole hash
with `#etapa=features`, and then with `#%zz&v=nada&f=x`. Finally, after clicking around in the
panel for a while, press the browser's Back button once.

Expected: after the reload and in the new tab, the same stage is chosen and the same viewers
are visible in the same order, with the same tabs and the same focused viewer. The edited
viewer says the result "ya no aparece en la etapa" (or, for a file, that it "ya no está en la
lista de la etapa") and the other viewers and the list work. `#etapa=features` opens Features
with its main result. The garbage hash opens the panel as usual, with no error. Back leaves the
panel (to the page you were on before opening it), instead of stepping through the viewers.
In a window narrower than the link needs, the focused viewer stays visible and the others are
tabs.

| IDE | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 3. Open a `.md`

Do: choose the stage "Intake" in the sidebar, and click `brief.md` under "Archivos" in the list.

Expected: the viewer's header shows the file's path and the Intake result that produced it.
The report is drawn as formatted text (a heading, bold text, a list), not as raw markdown, and
the viewer says it shows the current on-disk content. In "Understand", the list shows
`fuentes.md` first and `glosario.md` last, marked "sin referenciar"; opening `glosario.md` says
"sin referenciar" in the viewer's header.

| IDE | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 4. Open a plot

Do: choose the stage "Features" and click `importancia.png` in the list. Then "Model" and
`curva_roc.png`.

Expected: each plot is drawn as an image inside the viewer. In "Model", `experimentos.ipynb`
shows only its name and path, with no content, and `reporte.html`, if opened, shows inside a
boxed frame that fills the viewer.

| IDE | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 5. See a live update

Do: with "Intake" chosen, `brief.md` open in the viewer and scrolled down a little, and the
page visible, append a line to the report from another terminal in the same remote environment:

```
printf '\nLinea agregada durante la aceptacion manual.\n' >> /tmp/mllc-ui-acceptance/proyecto/mllc-artifacts/intake/brief.md
```

Expected: within a few seconds, without reloading the page, the new line shows in the open
report; the chosen stage stays "Intake", the viewer stays on `brief.md` and its scroll position
does not jump. With other viewers open beside it or folded into tabs, none closes and each keeps
its content and scroll.

Then create a new file in another stage:

```
printf '# Nota nueva\n' > /tmp/mllc-ui-acceptance/proyecto/mllc-artifacts/observe/nota_nueva.md
```

Expected: choosing "Observe" lists `nota_nueva.md` among the files at the end of the list,
marked "sin referenciar", again without a reload. (If "Observe" was already chosen, it appears
in place.)

| IDE | Result | Date | Notes (how long the update took; anything that needed a reload) | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

### 6. Fallback through a proxy, if forwarding does not open

Run this when check 1 fails, and, if you want it on record, when it passes.

Do: pick the route that your environment offers and repeat checks 2 to 5 (with 2c) through it.

- Path-prefix proxy (for example a Jupyter or Studio proxy): open
  `https://<server>/proxy/8765/`, **with the trailing slash**. The panel uses addresses
  relative to the page (`static/...`, `api/...`), so it is supported under any prefix the proxy
  strips before forwarding. Without the trailing slash the browser resolves those addresses one
  level up and the page does not load its scripts; unless the proxy redirects by itself, the panel cannot detect that case because it receives the
  same path `/` in both forms. Open the browser's network tab once and confirm
  that every request stays under the prefix.
- SSH tunnel: from your own machine, open a tunnel to the SageMaker host (replace the user and
  host with the ones you use to reach it) and open the tunneled address:

```
ssh -L 8765:127.0.0.1:8765 <user>@<remote-host>
```

  then open `http://localhost:8765/`.

Expected: the page behaves as in checks 2 to 5 through either route. If a request leaves the
prefix (the browser shows a failed request to `/static/...` or `/api/...` at the server root),
record it, including the failed requests if you can see them.

| IDE | Route tried (tunnel / prefixed proxy / other) | Result | Date | Notes | Ticket |
| --- | --- | --- | --- | --- | --- |
| Kiro remote | | | | | |
| Cursor remote | | | | | |

### 7. Switch the theme

Do: with the dashboard open, note whether your system (or browser) is set to a light or a dark
appearance. Click the button with a moon or a sun at the right end of the top bar. Reload the page. Then open
`brief.md` (Intake), `muestra.csv` (Dataset), `curva_roc.png` and `reporte.html` (Model).

Expected: on first opening, before any click, the panel uses the same theme as the system.
The button's tooltip says which theme it switches to ("Cambiar a tema oscuro" or "Cambiar a
tema claro"); a click switches the whole panel, and after the reload the panel stays on the
chosen theme. In both themes the text, the markdown (headings, tables, code), the csv and the
status pills are easy to read, the status colours keep their meaning (green `Vigente`, amber
`Requiere revisión`, blue `En exploración`, gray `Pendiente` and `Fuera del camino`), and the
plot and the html report keep their own light background.

| IDE | Result | Date | Notes (system theme at the start) | Ticket |
| --- | --- | --- | --- | --- |
| Kiro remote | | | | |
| Cursor remote | | | | |

## Reporting failures

Each `Fail` is a ticket of its own, opened in the workspace tracker, with: the check number,
the IDE and its version, what you did, what you expected (quote the line above), what
happened, the terminal output of `mllc-ui` at that moment, and, if the page loaded, the browser
console and network errors. Then write the ticket number in the table. Do not fix the panel as
part of this acceptance; the result of the run is the record.

## Clean up

Stop the panel with Ctrl+C, close the port forward or the tunnel, and remove the scratch
project:

```
rm -rf /tmp/mllc-ui-acceptance
```
