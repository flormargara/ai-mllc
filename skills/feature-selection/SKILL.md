---
name: feature-selection
description: >
  Reduce a feature set in one of two modes, chosen by the stage of the
  context. Target-free mode (stage features) filters by coverage, near-zero
  variance, leakage and redundancy and never reads the target. Predictive mode
  (stage model) runs inside the modeling lab's search scheme, never touches the
  validation arbiter, and returns the chosen set with its evidence in a
  notebook-report. Offers a reference catalog of methods with no default. Use
  when a stage or the Data Scientist needs to narrow a set of features.
  Support skill; writes only where the context or the invoking skill says.
---

# Feature selection

Reduce un conjunto de features. Hace solo la **ejecución** de la selección: qué
experimentos correr, cuándo parar y qué set adoptar se deciden fuera de esta
skill (el laboratorio de modelado y el Data Scientist). Tiene dos modos que
comparten métodos y formato de reporte.

## Modo

El modo lo fija la `stage` del contexto ingenierizado que recibes (o que la
skill invocante te pasa tal cual):

| Etapa del contexto | Modo | Mira el target |
|---|---|---|
| `features` | [sin target](#modo-sin-target) | nunca |
| `model` | [predictivo](#modo-predictivo) | sí, solo dentro del esquema de búsqueda |

Si la etapa es otra o falta, pregúntale a quien te invoca; no lo elijas por tu
cuenta ni lo adivines por el pedido. Al empezar di en una línea qué modo corre y
por qué.

También necesitas una **ubicación**: la `artifact_location.stage_dir` del
contexto, o la ruta que la skill invocante te pasa. Escribes dentro de ella y en
ningún otro lado; los temporales van a `scratch/`.

## Modo sin target

Filtrado básico del set de features antes de ensamblar el dataset. **Nunca lee
el target**: ni su valor ni su distribución ni su relación con ninguna feature.
Si la tabla o la matriz de entrada trae la columna del target, selecciona solo
las columnas de features y no la abras ni la cargues; si el set llega ya unido
al target, pide a quien te invoca el set sin esa columna.

Insumos: el set de features y su universo, de las referencias del contexto (los
bloques de features y el universo de la etapa) o de lo que la skill invocante te
pasa. Si falta alguno, pídelo.

Cuatro criterios, cada uno con un umbral que **propones y confirmas con el Data
Scientist** antes de aplicarlo (el umbral cambia qué set queda):

1. **Cobertura.** Fracción de filas del universo con valor, medida sobre todo el
   universo y por período. Descarta lo que cae bajo el umbral o cuya cobertura
   cambia de régimen entre períodos.
2. **Varianza casi nula.** Un valor domina la columna (fracción del valor modal)
   o hay muy pocos valores distintos para su tipo. Descarta lo constante.
3. **Leakage.** Solo con evidencia que no requiere el target: la feature usa
   información posterior a la fecha de corte (rompe el as-of), su linaje pasa
   por el evento que define la etiqueta, o es un identificador o una función
   determinista de la clave. Cada sospecha se muestra al Data Scientist con la
   evidencia; sin evidencia estructural, se conserva.
4. **Redundancia.** Pares o grupos de features casi idénticas o determinadas
   entre sí (correlación de rangos, asociación para categóricas, duplicados
   exactos). Dentro de un grupo conserva una por criterios ajenos al target:
   cobertura, simplicidad, costo de cálculo, estabilidad.

Devuelves el set conservado y, por cada feature descartada, el criterio, el
valor medido y el umbral.

## Modo predictivo

Selección que sí mira el target. Pertenece al laboratorio de modelado: corre
**solo dentro del esquema de búsqueda** que el laboratorio te entrega y **nunca**
toca el árbitro de validación: no lo cargues, no lo puntúes ni lo uses para
elegir, comparar o parar. La única evaluación contra el árbitro la hace el
laboratorio después, sobre el set que le devuelves.

### Lo que recibes del laboratorio

Cuatro piezas; si falta una, pídesela al laboratorio, no la reconstruyas:

- **Revisión de la matriz.** Identidad de la revisión del dataset de
  experimentación, con su esquema y sus particiones.
- **Esquema de búsqueda.** Los splits (CV, ventanas temporales) de la partición
  de entrenamiento sobre los que se compara. Si el esquema incluye filas del
  árbitro, devuélveselo al laboratorio: ahí no se puede seleccionar.
- **Líder vigente.** Configuración del modelo líder, su set de features y su
  métrica en el esquema de búsqueda. Es la base de toda comparación.
- **Métrica primaria.** Con su dirección (mayor o menor es mejor).

### Cómo corre

1. **Reproduce el líder** en el esquema de búsqueda y compara su métrica con la
   que trae el laboratorio. Si no coinciden, informa la diferencia antes de seguir.
2. **Elige el método con el Data Scientist** del [catálogo](#catálogo-de-métodos),
   proponiendo opciones y su costo. Familias a explorar y orden también se
   conversan, una decisión por vez.
3. **Selecciona dentro de cada fold.** Todo paso que mira el target (ranking,
   importancias, poda, regularización) se reajusta con el entrenamiento de cada
   split; el set se decide con lo que ve la búsqueda, no con filas de evaluación
   del mismo split.
4. **Compara contra el líder** con el mismo esquema y la misma métrica primaria:
   media y dispersión del set elegido y del líder, y la diferencia.
5. **Mide estabilidad**: cuánto se repite cada feature elegida entre folds o
   remuestreos.

### Lo que devuelves al laboratorio

- El **set elegido**: lista de features, en un archivo dentro de la ubicación.
- Su **métrica en el esquema de búsqueda** (media y dispersión) junto a la del
  líder, con el método y sus parámetros.
- La **evidencia** (importancias, curvas, estabilidad) en un `notebook-report`
  (ver [Evidencia](#evidencia)).

El laboratorio lo registra como un experimento más del linaje: base = líder,
diff = el set de features, y una sola evaluación contra el árbitro. Esa
evaluación, esa comparación de linaje y la decisión de adoptar el set son del
laboratorio y del Data Scientist; tú entregas el set y su evidencia.

## Catálogo de métodos

Referencia, sin default: no hay método por defecto ni orden de preferencia. El
método se elige con el Data Scientist según el costo, el tamaño del set, el tipo
de modelo y la pregunta. Aplica a los dos modos donde tenga sentido (los métodos
que usan el target solo corren en el modo predictivo).

| Método | Sirve para | A tener en cuenta |
|---|---|---|
| Filtros univariados (varianza, correlación, información mutua) | primer descarte barato | ignoran interacciones; los que usan el target solo en modo predictivo |
| Importancia por permutación | medir cuánto aporta cada feature a un modelo ya ajustado | con features correlacionadas reparte o diluye la importancia |
| Ablation por familia | decidir si una familia completa de features aporta | cuesta un reajuste por familia; la familia la define el Data Scientist |
| Eliminación recursiva (RFE) | recorrer el set de mayor a menor con un modelo | costo alto y depende del modelo base |
| Regularización L1 | selección incorporada en modelos lineales | sensible a la escala y a la correlación entre features |
| Stability selection | quedarse con lo que se repite entre remuestreos | requiere muchos reajustes; fija el umbral de frecuencia con el Data Scientist |

Un método que no está en la tabla puede entrar si el Data Scientist lo pide.

## Evidencia

La evidencia se entrega con la skill `notebook-report`: invócala pasándole la
misma ubicación (`stage_dir`), los scripts y las salidas de `scratch/` y el
propósito (qué set se eligió y por qué). El reporte lleva:

- **Sin target:** cobertura, varianza, leakage y redundancia por feature, con los
  umbrales usados y la lista de descartes con su criterio.
- **Predictivo:** importancias, curvas del método (métrica contra número de
  features), estabilidad entre folds, y la comparación con el líder.

Cada número del reporte sale de una salida citada. Los scripts que generan las
tablas y figuras quedan en la ubicación para reproducirlas.

## Cierre

Entrega a quien te invocó, con una descripción de una línea cada uno, el set
elegido (o conservado), el reporte y sus figuras, para que los registre como
referencias de sus salidas. Presenta la evidencia con su interpretación: qué
dice y qué no. No declares la etapa cerrada ni adoptes el set: registrar el
resultado y decidir qué sigue son de MLLC y del Data Scientist.
