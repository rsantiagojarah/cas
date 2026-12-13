# Reportes de columnas compactos y completos

`cas columna report [nombre]` genera ahora una memoria compacta por defecto.
`--compacto` es explícito; `--completo` conserva el reporte exhaustivo anterior.
Los nueve pasos, sus títulos y el dictamen calculado se conservan. La presentación
consume `results/columnas/diseno.json`; no ejecuta ETABS ni recalcula capacidades.

La memoria incluye combinaciones codificadas, una matriz por columna/piso, propiedades
agrupadas por coincidencia exacta de geometría y materiales, las filas gobernantes de
cada paso, desarrollo de casos críticos y una superficie por sección.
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
