# Bd automático en el procedimiento de columnas

La fracción viva sostenida se define **al ejecutar**, como decidió el usuario.
No se aplica un 0%, 25% o Bd=0.6 por defecto. Ejemplo de sintaxis, cuyos números
deben sustituirse por el criterio adoptado para el edificio:

```text
cas columna etabs-import 7 3 --bd auto --fraccion-viva 0.25
cas columna diseno
cas columna report
```

`etabs-diseno` acepta las mismas opciones. El criterio queda guardado en el proyecto:
las importaciones posteriores del mismo modelo pueden omitir `--fraccion-viva`.
La captura conserva unidades y selección, requiere modelo analizado/bloqueado y no
crea casos, analiza, diseña, modifica ni guarda modelos reales.

## Componentes y procedencia

Se leen `RespCombo.GetTypeCombo/GetCaseList`, los tipos de casos, sus cargas y los
tipos de patrones. Las combinaciones LinearAdd anidadas se expanden con sus signos;
se suman las referencias repetidas y se detectan ciclos. No se interpreta una fórmula
escrita en el nombre de la combinación.

| Fuente | Criterio inicial |
|---|---|
| Patrones Dead/SuperDead | Sostenidos al 100%; incluye la respuesta por peso propio ya presente en el caso |
| Live/ReduceLive/Rooflive/PatternLive | Fracción explícita `--fraccion-viva`, de 0 a 1 |
| Quake/Wind, aceleraciones y ResponseSpectrum | No sostenidos en este criterio; se registra la clasificación |
| Otros tipos o duración mixta dentro del caso | Requieren criterio explícito o separación de casos; no se adivinan |

El usuario puede declarar una fracción para un caso estático completo:

```text
cas columna etabs-import 7 3 --bd auto --fraccion-viva 0.25 --fraccion-caso ALMACEN=0.8,PRESION=1
```

Esa fracción es una hipótesis del diseñador sobre la respuesta axial del caso completo.
Un caso con distintas duraciones y distribución espacial no debe dividirse por una
proporción global sin justificarla. La aplicación no fabrica resultados por patrón.
No se considera sostenido un caso espectral mediante una fracción positiva.

Se captura una sola tabla adicional de los casos estáticos base, con normalización
a tf/m. El esfuerzo de caso ya incorpora sus factores internos: no se multiplican
otra vez los factores de patrón ni el peso propio.

## Cálculo y magnificación

Para cada columna, piso, estación y combinación con compresión:

```text
P_sost_ETABS = suma(factor_combinacion × fraccion_sostenida_caso × P_caso_ETABS)
Pu_sost = -P_sost_ETABS
Pu_total = -P_combinacion_ETABS
Bd = Pu_sost / Pu_total
EI = 0.4 Ec Ig / (1 + Bd)
```

Se conserva la suma firmada y se expresa la compresión positiva al formar el cociente.
No se aplica abs() a cada componente ni se limita silenciosamente Bd a 1. En
combinaciones enteramente estáticas se comprueba que los casos reproduzcan el P
total importado. Para combinaciones con espectro, se utiliza el P total de ETABS,
sin atribuir signo físico a la respuesta espectral ni sumarla como carga sostenida.

EI, Pc y delta utilizan el Bd correspondiente a la demanda; Cm se obtiene por
combinación/estado. En pares Max/Min completos, la mayor compresión de la misma
estación y combinación gobierna una cota común para magnificar ambos momentos.
Se guarda el extremo gobernante y se conserva el carácter no simultáneo de la
envolvente. Con axial nulo o de tracción no se inventa un Bd: la magnificación por
pandeo axial es unitaria, manteniendo los demás controles.

Esta ruta verifica columnas arriostradas. Los pórticos con traslación requieren el
procedimiento correspondiente; no se aprueban por aplicar el Bd axial.
La definición de Bd procede de la [E.060, 10.11.1](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf#page=81).

## Datos pendientes y compatibilidad

Faltas de fracción viva, esfuerzos de otra estación, duplicados, condiciones iniciales,
casos no compatibles o combinaciones Envelope/SRSS/AbsoluteAdd/RangeAdd quedan
SIN VERIFICAR con motivo. Para estas últimas se deben seleccionar sus combinaciones
lineales de diseño, o adoptar explícitamente otro procedimiento verificable.
Un error de captura/restauración cancela la importación completa y conserva lo anterior.

Los casos, factores, criterio y fuerzas se guardan en `col_bd.json`, `col_casos_bd.csv`
y la instantánea de diseño. Una firma vincula el criterio con la clasificación capturada;
editar solo esa política exige reimportar, evitando rotular respuestas antiguas con
fracciones nuevas. Reutilizar un criterio de otro archivo de modelo queda pendiente.

Se conserva la alternativa manual y los comandos anteriores:

```text
cas columna etabs-import 7 3 --bd 0.60
cas columna props 15 --actualizar --bd 0.60
cas columna props-bulk --todas --actualizar --bd 0.60
```

Las adopciones por columna se conservan al reimportar el mismo modelo. `--bd auto`
restablece explícitamente el cálculo automático. Los proyectos anteriores con Bd
escalar siguen su procedimiento histórico; no se convierten sin importar datos.

El reporte conserva tablas y pasos anteriores, añadiendo desarrollo de Bd y desglose
de casos, coeficientes, fracciones y contribuciones firmadas. Presenta exclusivamente
resultados guardados. Después de migrar/reimportar entradas se ejecuta `columna diseno`
antes de generar el reporte.
