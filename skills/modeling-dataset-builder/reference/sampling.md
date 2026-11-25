# Sampling — taxonomía y trampas

Cargá este archivo en §2, antes de proponer una estrategia de sampling. El default no es
"downsamplear": es preguntar si hace falta, y recién si hace falta, elegir cómo.

Regla que atraviesa todo: **el sampling es solo del train.** Validación y scoring van completos
siempre — samplearlos cambiaría la métrica que decide el modelo y la población que se sirve.

---

## Primero: ¿hace falta samplear?

Ligá la decisión a la escala real (§0.5) y a lo que aguanta el modelado, no a un reflejo:

- **Mantener todo** es la respuesta correcta cuando el train entra en memoria/tiempo del modelo
  (LightGBM/XGBoost/CatBoost tragan decenas de millones de filas con histograma). Es la opción por
  defecto — no downsamplees por costumbre.
- **Downsamplear** se justifica cuando: el train no entra en el presupuesto de tiempo/memoria del
  entrenamiento, o el desbalance es tan fuerte que la clase mayoritaria domina el gradiente y una
  submuestra estratificada entrena igual de bien más rápido.

Si mantenés todo, igual dejá la decisión escrita en el contrato del dataset — "se evaluó y no se
sampleó" es una decisión, no un no-paso.

---

## La trampa multi-label

Si el target es multi-label (un vector de columnas binarias por fila, como un ranking de servicios),
**no existe "la fila negativa"**: una fila suele ser negativa para casi todas las columnas y positiva
para una o dos. Downsamplear "los negativos" no está definido — ¿negativo respecto a qué label?

Consecuencias:

- **No** apliques `RandomUnderSampler` ni recetas binarias de imbalance directo sobre la matriz
  multi-label: rompen la co-ocurrencia entre labels y sesgan el ranking.
- Lo que sí tiene sentido: samplear **filas enteras** (mantenés el vector de target intacto), no
  labels. Ver "por segmento" y "puras-negativas" abajo.
- La escasez por label se maneja en el **modelado** (pesos por clase, loss adecuada) — no en
  armado del dataset. Si el usuario pide "balancear", aclarale que eso es decisión del modelado, no
  del dataset.

---

## Taxonomía (para el caso temporal / snapshots)

| Estrategia | Cuándo | Cómo, sin romper nada |
|---|---|---|
| **Sin sampling** | el train entra en el presupuesto del modelo | dejar todo; documentar la decisión |
| **Por snapshot** | muchos snapshots pooled, cada uno pesa parejo | fracción fija por `fecha_corte` (mismo % por corte), no un sample global que sub-representa cortes chicos |
| **Por segmento** | hay una columna de diagnóstico (ej. `segmento_historico`) y un segmento domina | fracción por segmento, preservando la mezcla que importa al negocio |
| **Puras-negativas** | multi-label muy sparse, las filas con todo el vector en 0 dominan | downsamplear solo las filas con `SUM(targets) = 0`; las que tienen algún positivo van completas |

Combinables (ej. puras-negativas por snapshot). En todos los casos el sample es de **filas enteras**.

---

## Reproducibilidad — seed en la receta

Todo sampling lleva **seed fija** y vive en la receta, no en un notebook suelto: la matriz se tiene
que poder regenerar bit a bit. En SQL, sampleá determinístico con un hash de la clave, no con
`RANDOM()` (no reproducible entre corridas):

```sql
-- mantener ~10% de las filas puras-negativas, determinístico y estable entre corridas
WHERE sum_targets > 0                               -- todas las que tienen algún positivo
   OR ABS(FROM_BIG_ENDIAN_64(XXHASH64(CAST(entidad AS VARBINARY)))) % 100 < 10
```

Si el sampling se hace en pandas post-export, `df.sample(frac=..., random_state=<seed>)` con la seed
anotada en el contrato del dataset. Preferí el SQL: mantiene el sampling dentro de la receta, así scoring y train
comparten exactamente la misma lógica de construcción (parity).

---

## Qué anotar en el contrato del dataset

La estrategia elegida, el criterio (qué se sampleó y qué no), la fracción, la seed, y que val/scoring
quedaron completos. Suficiente para que otro regenere la misma matriz.
