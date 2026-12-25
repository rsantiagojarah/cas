# Revisión de columnas CAS frente a RNE E.060

Fecha: 24/12/2026. Rama: perf/motor-rust. Commit revisado: ec3af9c.

La implementación está parcialmente alineada. La resistencia calculada y el detallado normativo completo son alcances diferentes. El estado CUMPLE actual no demuestra por sí solo cumplimiento integral de la E.060.

Se revisaron los cálculos y contratos de flexocompresión por fibras, propiedades y referencias CAD/ETABS, estabilidad, magnificación y cortante. Las reproducciones son sintéticas y aisladas: no describen solicitaciones reales ni certifican columnas del modelo. No se modificó código fuente ni se conectó, analizó, guardó o alteró ETABS/AutoCAD.

## Hallazgos

### 1. Descarte de torsión en envolventes Max/Min — problema de cálculo

Ubicación: axis/columnas/shear_strength.py, torsion_screen, líneas 46–59; integración en axis/columnas/shear.py:38.

La comprobación toma P y T de cada fila como una pareja. En una envolvente Max/Min esos extremos no acreditan simultaneidad. Ejemplo: sección 30 × 40 cm, f'c=210 kgf/cm², P entre -100 y 0 tf, T entre -0.594545 y 0 tf·m. El código descarta la torsión y devuelve CUMPLE. El límite que calcula con P=-100 es 0.853290 tf·m, pero con P=0 es 0.335800 tf·m. El extremo de T supera este último límite.

Esto no demuestra que el vértice cruzado ocurra físicamente. Demuestra que la envolvente disponible no permite descartar esa posibilidad. Se requiere una comprobación conservadora de cotas compatibles por combinación/estación o datos simultáneos adicionales. Artículo 11.6.1(c).

### 2. Cm sin distinguir cargas transversales entre apoyos — problema condicionado a las cargas

Ubicación: axis/columnas/cm.py:22 y :115. No hay una entrada ni una rama para reconocer esas cargas.

En un caso estático con extremos M1=-5 y M2=10, el programa obtiene Cm=0.4. Esa expresión corresponde a elementos sin cargas transversales intermedias; con dichas cargas corresponde Cm=1. Una reproducción con Pu/Pc=0.6 da delta=2 frente a delta=5. No se afirma incidencia sobre columnas reales sin comprobar sus cargas. Artículo 10.12.3.1.

### 3. Condiciones geométricas sísmicas sin verificar

Ubicación: axis/columnas/shear_geometry.py:22; conjunto de controles en axis/columnas/shear.py:90.

El módulo de cortante aprueba una sección de 20 × 40 cm bajo la regla 21.6, con Pu de compresión por encima de 0.1 f'c Ag, sin controlar el mínimo de 25 cm. Tampoco controla la relación mínima entre dimensiones. Artículos 21.6.1.2 y 21.6.1.3. El ejemplo emplea una superficie analítica sintética: prueba la ausencia del control geométrico, no una capacidad física real.

### 4. Requisitos de materiales para responsabilidad sísmica incompletos

Ubicación: axis/sections/models.py:29 y axis/columnas/shear_strength.py:11.

El motor genérico admite concreto desde 17 MPa, pero el flujo de columnas no añade el requisito específico del capítulo sísmico. Una sección con f'c=180 kgf/cm² (17.65197 MPa) se acepta en fibras y su cortante en pórticos devuelve CUMPLE. Falta comprobar el intervalo sísmico de f'c y acreditar los requisitos del acero. Artículos 21.3.2 y 21.3.3. La solución pertenece al flujo de columnas según su sistema, sin imponer restricciones de columna al motor compartido con muros.

### 5. Acero longitudinal sin límites normativos en el dictamen

Ubicación: axis/application/column_design.py:84 y axis/columnas/fiber_properties.py:7.

Se contrastan propiedades y capacidad, pero no Ast/Ag, cantidad mínima de barras ni separación reglamentaria. La aceptación de cuatro barras de 6 mm en una sección de 30 × 40 cm por el motor compartido confirma que la capacidad no impone automáticamente la cuantía normativa: Ast/Ag=0.00094248. Esa aceptación del motor no equivale a una corrida completa aprobada. Los controles deben añadirse en el flujo de columnas. Artículos 10.9.1, 10.9.2, 7.6.3 y 21.6.3.1.

### 6. Resistencia relativa viga-columna y alternativa de confinamiento completo

Ubicación: axis/columnas/shear_detailing.py:16 y axis/columnas/shear.py:89.

No se verifica la relación de resistencias en el nudo ni se incorpora su alternativa de confinamiento en toda la altura. El programa concentra el confinamiento en Lo y aplica condiciones diferentes al tramo central sin una comprobación de ese requisito. En el caso sintético base propone 7 cm en extremos y 12 cm en el centro; si no se satisface la condición del nudo, ese tramo central no acredita las exigencias correspondientes. Artículos 21.6.2.2 y 21.6.2.3. Es un control de las columnas conectado con las capacidades del nudo, aunque no se implemente el diseño íntegro del nudo.

## Comprobaciones satisfactorias y alcance

Las 17 comprobaciones independientes guardadas contrastan P0, límite axial de diseño, tracción pura, interpolación de phi, EI, Pc, delta, Vc, Vs máximo, acero mínimo transversal, Vs requerido, phiVn y excentricidades mínimas por eje. Coincidieron numéricamente. Las fórmulas verificadas no resuelven los requisitos de detallado ausentes.

Están implementados el momento mínimo en el método de magnificación, el límite de esbeltez 100, las referencias y signos CAD/ETABS, el cortante por capacidad según sistema y los controles numéricos de estribos. La ruta con traslación lateral y la torsión significativa quedan sin verificar; no se sustituyen por una aprobación.

La suite completa terminó con arquitectura correcta y 602 pruebas aprobadas en 339.17 s. Estas pruebas no cubrían todos los hallazgos de esta revisión.

Los resultados de esta auditoría no permiten concluir que las columnas reales fallen ni ratificar un dictamen integral previo. Para ello deben incorporarse los controles aplicables y volver a evaluar los datos reales.

## Evidencia y fuentes

- [Reproducciones y comprobaciones numéricas](reproducciones.json).
- [Salida de la verificación completa](verificacion_regresiones.txt).
- [RNE E.060, DS 010-2009-VIVIENDA, texto oficial](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf).
- [Publicación del proyecto de modificación, RM 452-2026-VIVIENDA](https://busquedas.elperuano.pe/dispositivo/NL/2584226-1). Es una consulta pública; no se utilizó el proyecto como sustituto del texto aprobado.
