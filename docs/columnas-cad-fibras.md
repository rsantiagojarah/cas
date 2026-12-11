# Columnas desde CAD: el mismo motor por fibras de muros

Se mantienen el diseño, los comandos históricos y el reporte de columnas. La nueva
entrada cambia la procedencia de las superficies nominal y de diseño. Las capacidades
y sus controles de precisión usan los mismos cálculos de muros, con la convención
de corte horizontal: **+2 a la derecha y +3 hacia arriba en la hoja**.

## Procedimiento de terminal

Con un proyecto CAS activo:

```text
cas columna etabs-import 7 3 --bd auto --fraccion-viva 0.25
cas columna iniciar columnas.json
cas columna superficies columnas.json
cas columna diseno
cas columna report
```

El asistente reutiliza los elementos y pisos ya importados o con propiedades definidas.
Pide materiales comunes, archivo/unidades CAD, tipos y asignaciones por grupos.
No requiere escribir JSON. `columna editar columnas.json` permite cambiar materiales,
tipos, asignaciones, ejes, prefijo y precisión. Crea respaldo al editar y no guarda
cambios al cancelar. Sin terminal interactiva, agregue `--asistente`; `--plantilla`
crea únicamente una configuración inicial sin asignaciones inventadas.

El usuario dibuja un corte por cada tipo de dimensiones/armado. Puede reunir todos los
tipos en un único CAD o utilizar archivos separados, como en muros. El asistente no dibuja.
El identificador C1 no es obligatorio: el tipo, las capas y el nombre del archivo son libres.

`superficies` lee los detalles, genera ambas superficies, conserva procedencia y
asigna los tipos a los Unique_Name indicados. Muestra Ag, I22 e I33 para contrastar con
las propiedades importadas de ETABS. k y longitud no arriostrada se leen por dirección
cuando la tabla nativa los entrega resueltos. Bd se calcula por demanda a partir de
los casos y factores de ETABS. La fracción viva sostenida 0.25 del ejemplo es una
hipótesis ilustrativa: el usuario define el valor al ejecutar y queda guardado.
Se mantienen `columna props` y `props-bulk`; `--actualizar` completa campos sin repetir
la geometría. Véase [propiedades desde ETABS](columnas-propiedades-etabs.md).
El procedimiento de [Bd automático](columnas-bd-automatico.md) conserva la alternativa
de un Bd adoptado mediante `--bd valor`.

También puede activar la configuración y ejecutar el procedimiento existente directamente:

```text
cas columna diseno --cad columnas.json
cas columna etabs-diseno 7 3 --cad columnas.json
```

Una vez activa, `diseno` vuelve a leer el CAD antes de generar capacidades. Si cambian
las barras se regenera la superficie; si cambia la geometría del concreto, hay que
reconfirmar su referencia en el asistente. No se restauran confirmaciones automáticamente
en una ejecución posterior. El reporte consume el diseño guardado sin releer CAD/ETABS
ni recalcular; para incorporar cambios del dibujo primero debe ejecutar el diseño.

## Convención CAD y ejes

Se reutiliza el lector DXF/DWG de muros, incluidas sus validaciones de geometría y unidades.

| Papel | Capa inicial para C1 | Entidades |
|---|---|---|
| Concreto | CAS_CONCRETE_C1 | Perímetro como polilínea cerrada |
| Huecos | CAS_HOLES_C1 | Polilíneas cerradas interiores |
| Acero longitudinal | CAS_BARS_C1 | Un círculo por barra con diámetro geométrico real |
| Acero distribuido, si existe | CAS_WEB_BARS_C1 | Círculos longitudinales adicionales |

Los rótulos +2/+3, cotas y estribos van en otras capas. No se interpretan textos como
“8 Ø5/8” ni se deduce la orientación de un nombre. El usuario declara mm/cm/m.
DWG debe estar abierto para el lector COM existente; DXF se lee directamente del archivo.
No se mueve, modifica, analiza ni guarda el modelo de ETABS o AutoCAD.

La posición del detalle en la lámina no representa una excentricidad. Cada dibujo se
centra en su centroide de concreto, igual que en muros. La relación con la base local del
elemento y el origen de los esfuerzos se confirma por grupo. Los campos de giro/origen
tienen el mismo significado que `columna asignar ... EJES`: refieren a la base final
de cálculo del diagrama, después del giro propio CAD que se haya configurado.
Para la convención habitual de dibujo no se necesita giro propio: es cero.

El programa conserva los signos ETABS, con compresión P negativa, y transforma momentos
y origen conforme a esa referencia. Las superficies no se giran ni reflejan para mejorar
un ratio. La matriz nativa de cada columna sigue relacionando la estabilidad global con
sus ejes locales; un giro global del elemento no exige duplicar un tipo definido en su base local.

Se comprueba que Ag, I22/I33, f'c y fy de esbeltez concuerden con el CAD, llevando las
inercias a los ejes del elemento. Una discrepancia queda SIN VERIFICAR hasta corregir
las propiedades. Si I23 no es despreciable en esa base, la superficie general sigue siendo
válida, pero el método actual de esbeltez requiere una verificación en ejes principales.

## Resultados y compatibilidad

Los nombres generados tienen prefijo `COL_` por defecto, por ejemplo `COL_C1`.
Puede cambiarlos en el asistente. Un diagrama externo con ese nombre no se sobrescribe.
Si un tipo queda inválido o sin convergencia, se retiran sus capacidades anteriores;
los demás tipos y los diagramas externos se conservan.

`columna diagrama COL_C1` muestra los puntos de esfuerzos del diseño guardado cuando
hay una referencia verificada. `diagrama plot COL_C1 ultimo` permite ver la superficie
sin demandas. El reporte mantiene las tablas existentes y agrupa sus imágenes por diagrama.

Se guardan el origen del dibujo, entidades/capas, hashes, definición geométrica y barras,
materiales, firma de sección y registro de precisión en `col_fibers.json` y en la
instantánea del diseño. Cada demanda CAD se contrasta con compatibilidad directa y
con el control de intersección radial empleado por muros. Se conserva también su
c nominal y dirección normal; no se obtiene c leyendo etiquetas angulares de la malla.

Las superficies importadas anteriormente siguen disponibles. Solo los tipos asignados
a la nueva configuración CAD utilizan el motor por fibras. El núcleo compartido está en
`sections/` y el constructor en `application/section_surfaces.py`; el módulo histórico
`plate_sections.py` conserva su contrato como fachada de compatibilidad.
