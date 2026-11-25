---
name: notebook-report
description: >
  Assemble a notebook-style report as a non-executable markdown file:
  narrative, summarised or final code, outputs, tables and embedded plots,
  built from the scripts and outputs of the work at hand. Use when a skill or
  the Data Scientist wants a readable report of an analysis, experiment or
  evidence. Optional support skill, never a required output; writes only where
  the context or the invoking skill says.
---

# Notebook report

Armas un **reporte tipo notebook**: un markdown que se lee de arriba abajo y
cuenta un análisis con su narrativa, su código resumido o final, sus salidas,
sus tablas y sus plots. No se ejecuta: es la lectura de trabajo que ya existe
(scripts y salidas), no un lugar donde correrlo.

Es una herramienta **opcional**. Quien te invoca decide si el trabajo gana con
un reporte; ninguna etapa lo exige y ningún formato es obligatorio. El template
es un punto de partida: quita las secciones que no aplican y agrega las que sí.

## Lo que recibes

Quien te invoca (una skill o el Data Scientist) te da tres cosas. Si falta una,
pídesela a quien te invocó, no la inventes.

- **Ubicación.** Una carpeta de artefactos: la `artifact_location.stage_dir`
  del contexto de la etapa, o la ruta que la skill invocante te pasa tal cual.
  Escribes dentro de ella y en ningún otro lado. Los archivos temporales van a
  `scratch/` dentro de esa ubicación.
- **Insumos.** Las rutas de los scripts y de las salidas que el reporte cuenta.
- **Propósito.** La pregunta que responde el reporte.

## Pasos

1. **Copia el template.** Parte de [`assets/report-template.md`](assets/report-template.md)
   y escríbelo como `<ubicación>/<nombre>.md`, con un nombre que diga de qué
   trata. El template trae una figura de ejemplo en `assets/reporte_figuras/`;
   no la copies: cada plot del reporte es uno tuyo.
2. **Cuenta con narrativa.** Cada sección abre con qué se hizo y por qué, en
   prosa corta, y cierra con la interpretación: qué dice el resultado y qué no.
3. **Muestra el código resumido.** En un bloque de código va el fragmento que
   enseña el método o el código final que quedó; el script completo se cita por
   su ruta. El bloque es lectura, no una celda ejecutable.
4. **Pega las salidas que se interpretan.** Recorta la salida textual a lo que
   se lee; las tablas van como tablas markdown, resumidas a las filas y
   columnas que sostienen la conclusión.
5. **Embebe los plots como archivos.** Guarda cada plot como `.png`, `.jpg` o
   `.svg` en `<ubicación>/<nombre>_figuras/` y enlázalo con una ruta relativa al
   reporte: `![Figura 1: qué muestra](<nombre>_figuras/figura-1.png)`. El panel
   de seguimiento dibuja los archivos del proyecto; no dibuja URLs ni imágenes
   incrustadas como datos.
6. **Revisa contra las fuentes.** Cada número del texto sale de una salida
   citada, cada imagen enlazada existe en la carpeta, y el reporte no contiene
   HTML ni celdas ejecutables.

## Cierre

Entrega a quien te invocó la ruta del reporte y de sus figuras, cada una con una
descripción de una línea, para que las registre como referencias de sus
salidas. Presentas el reporte con su interpretación; registrar el resultado y
decidir qué sigue son de MLLC y del Data Scientist.
