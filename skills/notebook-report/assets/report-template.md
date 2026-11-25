# «Título del reporte»

> «Una o dos frases: la pregunta que responde este reporte y la conclusión principal.»

## Contexto

«Qué se analizó, con qué insumos y para qué. Nombra los scripts y las salidas de las que sale cada número del reporte.»

| Insumo | Descripción |
|---|---|
| `«ruta del script o de la salida»` | «qué contiene» |

## «Sección: una pregunta o un paso»

«Narrativa: qué se hizo y por qué, en prosa corta.»

Código resumido (el método, no el script entero; el script completo se cita por su ruta):

```python
# «fragmento que muestra el método»
resumen = df.groupby("segmento")["target"].agg(["count", "mean"])
```

Salida:

```text
«salida textual, recortada a lo que se interpreta»
```

Tabla de resultados:

| «columna» | «columna» | «columna» |
|---|---|---|
| «valor» | «valor» | «valor» |

![«Figura 1: qué muestra el plot»](reporte_figuras/figura-1.png)

«Interpretación: qué dicen la salida, la tabla y la figura, y qué no dicen.»

## Hallazgos

- «Hallazgo, con la salida o la figura que lo respalda.»

## Limitaciones y pendientes

- «Lo que este reporte no cubre o lo que queda por verificar.»

## Reproducción

- Scripts: `«ruta»`
- Salidas fuente: `«ruta»`
