# Convención de los diagramas y superficies de interacción

Las figuras de columnas y muros presentan `N = -P_ETABS`: compresión positiva arriba
y tracción negativa abajo. Se aplica la misma transformación a la superficie,
los cortes N–M2/N–M3 y todos los puntos de esfuerzo. M2 y M3 mantienen sus signos
y ejes locales; los ejes indican las unidades tf y tf·m.

Los cálculos, tablas, demandas originales, factores de reducción y ratios siguen
usando P con el signo guardado de ETABS. La transformación pertenece únicamente a
la presentación y no requiere volver a analizar ni diseñar el modelo. Los tooltips
identifican tanto N gráfico como P_ETABS para permitir la comparación con las tablas.

Para regenerar las figuras del reporte de columnas desde el diseño guardado:

```text
cas columna report nombre
```

La vista interactiva y la imagen exportada aplican la misma convención. Una
compresión P_ETABS=-98,67 tf se representa en N=+98,67 tf; una tracción P_ETABS=+60,75 tf
se representa en N=-60,75 tf. Los límites de rango y la verificación de capacidad
conservan sus valores originales, independientes de la orientación gráfica.
