# Corrección de verificaciones de muros

El cálculo conserva los valores exportados de ETABS: P negativo a compresión,
P positivo a tracción y los signos de M2/M3 en sus ejes locales. Los CSV fuente
mantienen piso, combinación, extremo, tipo de paso y número de paso.

## Cambios de cálculo

- Una capacidad manual se compara contra la demanda, incluyendo phi.
- La compresión incrementa el esfuerzo comprimido y el momento de agrietamiento.
- El espesor se compara con el mínimo absoluto y la altura entre apoyos dividida entre 25.
- Las cuantías adoptadas se actualizan en el cálculo, antes de guardar o imprimir.
- Un Av de junta explícito se respeta, incluido cero. El acero adicional diseñado
  automáticamente se incorpora a la cuantía adoptada cuando Av no fue proporcionado.
- La junta reserva resistencia de diseño para la tracción neta antes de calcular la
  resistencia restante al corte. Se usa conservadoramente el mismo phi de junta para
  esa reserva; una armadura insuficiente para tracción falla incluso con cortante cero.
- La compresión auxiliar utiliza phi=0.70, la altura del piso y el mismo cálculo en
  consola y almacenamiento. Su verificación centrada no sustituye la interacción PMM.
- El motor rectangular no estima capacidad flexional ni c a partir de una cuantía
  preliminar sin posiciones de barras. Se requiere Mn manual o una superficie exportada;
  c debe ser proporcionado para las comprobaciones de borde que lo necesiten.
- En el modo manual se utiliza phi=0.70 para compresión y 0.90 para tracción/flexión
  sin compresión. El caso de compresión es una elección conservadora sin interpolar Pb.
- La comprobación con diagrama último utiliza sus coordenadas ya reducidas; no aplica
  otro phi sobre esa superficie. Deben corresponder a la norma/factores del proyecto.

## Interacción

`axis.interaction.InteractionSurface` conserva las coordenadas vectoriales de todas
las curvas. Sus etiquetas angulares describen la orientación del eje neutro;
la dirección del momento se obtiene de atan2(M2,M3), con 0° hacia +M3 y 90° hacia +M2.
La consulta usa intersecciones con facetas de la malla, sin interpolar magnitudes
entre etiquetas ni reflejar una demanda a otro cuadrante.

El D/C principal es radial en P-M2-M3. Para obtener Mn se intersecta el corte a P constante.
No se recorta el axial al dominio disponible, incluso con ambos momentos nulos.
Una superficie incompleta, una demanda sin intersección o una envolvente sin
correlación dejan el resultado sin verificar. Se necesita una exportación completa
de 360°, con estaciones compatibles. El resultado es una aproximación a la superficie
muestreada y su precisión depende de la discretización exportada.

El diagrama nominal y el último son entradas distintas. Un último faltante no se
sustituye por el nominal. Las gráficas muestran los signos originales de P y todos
los puntos, incluidos los que exceden el encuadre de capacidad.

## Ejes y origen de referencia

Asignar los diagramas y registrar la correspondencia de referencias:

```text
cas muro asignar MEX-1 SECCION_NOMINAL SECCION_ULTIMA EJES 0 0 0
```

Los tres números después de EJES son giro en grados, desplazamiento del origen
en dirección local 2 y desplazamiento del origen en dirección local 3, en metros.
Use 0 0 0 únicamente si los ejes y el origen de las fuerzas coinciden con el diagrama.
Las asignaciones anteriores siguen legibles, pero no permiten aprobación automática
hasta registrar esa correspondencia. No se deduce del nombre MEX/M EY ni del ángulo de curva.

Para cambiar del origen ETABS al del diagrama, con d=nuevo origen-origen ETABS:
M2'=M2-d3*P y M3'=M3+d2*P. Luego se aplica el giro explícito de la base 2/3.
P no cambia. La transformación se guarda junto con los resultados; las fuerzas
fuente permanecen intactas. Las reflexiones o inversiones del eje axial no se suponen.

## Flujo y estados

`muro etabs-diseno` evalúa cada fila de combinación/extremo. Cada control puede
adoptar una envolvente conservadora, identificada como tal, pero no se crea una
demanda PMM combinando máximos de filas diferentes. Los pisos se relacionan por
su nombre físico guardado y su elevación, no por los dígitos del nombre.

Los reportes guardados se recalculan desde los mismos CSV fuente mediante
`muro multi` / `muro multi-report`. El reporte no consulta ETABS silenciosamente,
no modifica acero y no cambia el dictamen del resultado que se guarda.

`elements/muros_verificaciones.json` conserva la verificación completa.
Los CSV por piso y los reportes provienen de ese mismo resultado.
`CUMPLE`, `NO CUMPLE` y `SIN VERIFICAR` distinguen aprobación, falla demostrada
y datos pendientes. `diseno_ok` solo es verdadero para un resultado aprobado.
No se certifican automáticamente el detallado de los bordes, anclajes ni la norma
de un diagrama externo; deben corresponder a los datos del proyecto.

Las combinaciones configuradas se mantienen; la importación comprueba Top y Bottom
y declara cobertura incompleta. Un paso Max/Min de envolvente no se trata como un
vector simultáneo ni se le inventan variantes de signos espectrales. Debe exportarse
una demanda de diseño con la correlación y combinaciones de signos apropiadas.

## Unidades y pruebas

- Exportaciones de diagramas y fuerzas: tf y tf·m.
- Motor rectangular: cm, kgf, kgf/cm² y kgf·cm.
- No se ejecutan análisis ni escrituras en ETABS durante las pruebas.
- Las pruebas incluyen una superficie asimétrica con capacidad conocida, todos los
  signos, cambios de origen, carga axial pura, controles fallidos, datos faltantes
  y un flujo completo con CSV, PNG, Markdown y Word en un directorio temporal.

Referencia de criterios: [E.060, publicación SENCICO](https://educa.costosperu.com/wp-content/uploads/2024/08/Norma-E.060-Concreto-armado.pdf).
El flujo de geometría general, CAD y fibras está disponible mediante `cas muros` (`cas placas` sigue siendo un alias);
véase [flujo-placas.md](flujo-placas.md). Los comandos históricos conservan este contrato.
