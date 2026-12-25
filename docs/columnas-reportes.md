# Reportes de columnas compactos y completos

`cas columna report [nombre]` genera ahora una memoria compacta por defecto.
`--compacto` es explícito; `--completo` conserva el reporte exhaustivo anterior.
Los nueve pasos, sus títulos y el dictamen calculado se conservan. La presentación
consume `results/columnas/diseno.json`; no ejecuta ETABS ni recalcula capacidades.

Cuando está activo el [diseño transversal](columnas-cortante.md), la memoria añade
un capítulo de cortante/estribos y el resultado conjunto de flexocompresión y corte.
Las matrices P–M conservan su dictamen propio; el resultado general requiere ambos
controles. Los reportes de proyectos anteriores mantienen su alcance original.

La memoria predeterminada es autónoma: contiene alcance y conteos de demandas,
criterios, fichas de sección con armado y coordenadas CAD, desarrollo de controles
gobernantes y una cadena completa del caso P–M2–M3 gobernante de cada sección.
Cada ficha presenta el contorno, barras, diámetros, As, materiales, inercias, centroide
y distancia libre al acero longitudinal. Esta distancia no representa recubrimiento
al estribo: el CAD de entrada contiene barras longitudinales. Los datos no registrados
se indican como tales; no se inventan barras, recubrimientos ni resultados.

Las sustituciones de βd, r, esbeltez, Cm, EI, Pc, δ y momento mínimo usan valores del
resultado persistido. Las envolventes muestran ambos extremos originales, el extremo
usado en magnificación y la hipótesis P–M2–M3 gobernante en ejes CAD, con giro y traslación.
La intersección radial se expresa por despeje del ratio ya calculado: t=1/η y B=D/η.
Este despeje no consulta la superficie ni resuelve una nueva capacidad. El momento a
Pu constante se presenta separado del ratio radial. Se incluyen el método de fibras,
reducción de resistencia y controles numéricos de superficies y consultas.

La matriz contiene todos los elementos y pisos: solicitación P–M2–M3 gobernante,
combinación, estación, ratio y dictamen, junto con esbeltez y δ gobernante por eje.
La correspondencia ETABS–CAD identifica todos los elementos de cada tipo, su giro,
traslación del origen y vectores locales +2/+3 en coordenadas globales. Se agrupan
únicamente correspondencias idénticas; la matriz P–M2–M3 declara sus ejes CAD.
Los nueve pasos del cálculo siguen disponibles en el modelo de presentación y en
`--completo`; el cuerpo autónomo sustituye las tablas intermedias repetidas por
desarrollos comprobables y matrices. Los anexos mantienen el detalle íntegro.
Los máximos por eje mantienen filas distintas cuando gobiernan combinaciones diferentes.
Pu, M2 y M3 de P-M proceden de una misma hipótesis de diseño guardada; no se combinan
máximos independientes. Los estados sísmicos y Mn mantienen su carácter informativo.

Las tablas Word son nativas, con encabezados repetidos y todas las hojas verticales.
Las tablas anchas se dividen por responsabilidad (parámetros/verificación, ejes,
solicitaciones/capacidades), manteniendo las mismas claves de elemento, caso y estación.
Las propiedades se separan en geometría y materiales/inercias. El cuerpo no muestra
columnas de referencia; los identificadores se conservan en los anexos.
El cuerpo tiene presentación formal: datos del modelo, criterios de diseño, tablas,
desarrollo de cálculo y figuras. No imprime notas operativas, comentarios de software,
secciones de observaciones ni categorías de resultado con conteo cero. Las ecuaciones
y convenciones se presentan como criterios técnicos. El dictamen real permanece en la
matriz y el resumen: un incumplimiento o una falta de verificación no se convierte en conformidad.
Los resultados se redondean solo al mostrarlos; el dictamen se conserva sin deducirlo
de valores impresos. Las incidencias detalladas y errores de figuras se conservan en
los anexos; los errores de figuras también se comunican en la salida del comando.

La presentación Word adopta como referencia las memorias del proyecto de puente:
encabezado técnico, tablas de datos con cabecera gris y ecuaciones nativas editables
en Cambria Math. Los desarrollos gobernantes y sustituciones se presentan fuera de
las cuadrículas; fracciones, raíces, potencias y subíndices conservan su estructura.
La notación científica se imprime mediante potencias de diez y se reduce únicamente
la precisión visible, manteniendo diferencias pequeñas próximas a límites enteros.
No se redondean los datos persistidos ni se deduce un dictamen nuevo del texto impreso.
El formato no necesita archivos ni módulos del proyecto de puente para ejecutarse.

El formato de desarrollo se copia de `reporting/deck_docx.py` del proyecto
`DISEÑO_PUENTE_VIGA_1TRAMO`: `_calc`, `_configure_document`, `_format_run`,
`_enforce_uniform_typography` y la geometría de sus tablas. La copia local reside en
`bridge_report_style.py` y `column_calculation_blocks.py`; no necesita aquel repositorio
al ejecutar CAS. Usa Arial Narrow 11, interlineado 1,5, márgenes de 25,4 mm y una columna.
Cada cálculo presenta expresión general, «Donde:», sustituciones numéricas y «Por lo
tanto, …», con la referencia normativa correspondiente. Las sustituciones de ambos
ejes comparten la expresión general, conservando sus propios valores, casos y estaciones.
La leyenda acompaña la expresión general y no se repite después de cada asignación numérica.
Las tablas conservan letra de 11 puntos con interlineado sencillo, texto justificado
de manera uniforme en encabezados y datos, y encabezados repetidos. No se cambia la
alineación según el valor sea numérico, científico o textual. El texto mantiene el interlineado 1,5; cada
fórmula queda unida a su leyenda. El inicio identifica la hipótesis gobernante y su
fila se destaca en la matriz. Los identificadores se ordenan naturalmente dentro
de cada piso y la relación de miembros agrupa los nombres de piso repetidos.
Pu se distingue en kgf para magnificación y en tf para interacción y momento mínimo;
el M2 de momentos de extremo se diferencia del momento respecto del eje local 2.
El apartado del método de fibras separa prosa, expresiones y leyendas. Whitney,
acero, resultantes, reducción φ y límite axial se imprimen como ecuaciones Word
nativas, incluidas las fracciones de P0 y de φ y los subíndices de sus variables.
Word y Markdown consumen una misma definición de estas expresiones.

La memoria Word organiza el contenido en capítulos numerados y fichas de sección.
El caso de mayor utilización contiene el desarrollo numérico completo; los demás
tipos conservan la cadena ETABS–magnificación–CAD–interacción y presentan sus
parámetros guardados por eje, sin repetir todas las sustituciones. Los casos con
incumplimiento o sin verificación mantienen el desarrollo completo.
La matriz de flexocompresión reúne en una fila la demanda gobernante simultánea,
su capacidad a Pu constante, ratio radial y dictamen. La matriz de estabilidad
presenta ambos ejes en una fila por columna; cada δ conserva su propio caso y
estación. Los errores relativos se expresan en porcentaje. Estas proyecciones
de presentación no modifican resultados ni sus criterios de aceptación.

Cada reporte crea una carpeta `columnas_reporte_<nombre>_anexos` y su ZIP. Contienen:

- Instantánea JSON íntegra, idéntica en bytes al diseño exportado.
- CSV de todas las entradas tabulares y de todos los pasos, con cada fila original.
- Desglose de contribuciones de Bd e hipótesis P-M, enlazados mediante `Parent_Ref`.
- Controles numéricos, puntos de las superficies y todas las incidencias.
- Inventario `manifest.json`, unidades, conteos, huella del origen y SHA-256 de cada archivo.

Los CSV usan coma y UTF-8 con BOM para abrirlos en Excel. Conservan los valores
exportados sin el redondeo del Word; las estructuras anidadas se serializan como JSON.
El JSON íntegro conserva además tipos, geometrías, casos, ejes y procedencia.
Las referencias abreviadas (`PM-00001`, `DEL-00001`, etc.) se conservan en los CSV
para identificar las filas originales. Los hipervínculos relativos al ZIP, inventario e instantánea
funcionan conservando juntos el Word, el ZIP y la carpeta de anexos.

Las incidencias de igual motivo se agrupan solo por etapa, elemento, piso y estado;
se informa su número y se conservan todas las referencias en el anexo. Esto reduce
repetición sin ocultar fallas ni confundirlas con controles pendientes.
