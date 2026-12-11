# Propiedades de columnas directamente desde ETABS

`columna etabs-import` conserva su comando y ahora importa propiedades, además de
esfuerzos, alturas, derivas y matrices locales. Lee la misma sesión analizada/bloqueada
y conserva sus unidades. No desbloquea, diseña, analiza, modifica ni guarda el modelo.

```text
cas columna etabs-import 7 3 --bd auto --fraccion-viva 0.25
cas columna props-list
cas columna iniciar columnas.json
cas columna superficies columnas.json
cas columna diseno
cas columna report
```

Rx, Ry y la fracción viva del ejemplo son datos adoptados por el usuario. La fracción
se define al ejecutar, sin valor impuesto. Bd no se deduce de la forma: se calcula con
las fuerzas y coeficientes reales de los casos, y alimenta la magnificación de cada
demanda. Las opciones también están disponibles en `columna etabs-diseno`.
Véase [Bd automático](columnas-bd-automatico.md). `--bd valor` conserva la adopción manual.

| Dato | Fuente y significado |
|---|---|
| Ag, Ix=I22, Iy=I33 | `PropFrame.GetSectProps` de la sección asignada al objeto; propiedades geométricas brutas |
| f'c, Ec | Material efectivo de concreto, incluida sobrescritura del objeto; no sustituye Ec por una fórmula empírica |
| fy | Material del acero longitudinal de `GetRebarColumn` y `GetORebar_1`; no usa el acero de estribos |
| k2, k3 | KMinor y KMajor de `Concrete Column Overwrites - <código activo>` |
| lu2, lu3 | LMinor y LMajor de esa tabla, multiplicados por la distancia entre los extremos del objeto |
| Bd | Calculado por combinación/estación con el criterio sostenido declarado; `--bd valor` permite adoptarlo |

La [API de secciones de CSI](https://docs.csiamerica.com/help-files/etabs-api-2016/html/7e0e26e6-6e25-6b5a-c523-003da72307e8.htm)
expone área e inercias. Las razones no arriostradas multiplican la longitud del objeto,
como describe el [manual de CSI, apéndice B](https://docs.csiamerica.com/manuals/etabs/Concrete%20Frame%20Design/CFD-CP-65-99.pdf).
La información de diseño de ETABS incluye estos factores por dirección; la aplicación
no cambia el código activo ni inicia el diseño nativo para producir datos faltantes.

Se normaliza a cm, cm², cm⁴ y kgf/cm². No se multiplican Ag/Ig por modificadores de
análisis ni se aplica la reducción de rigidez dos veces: el cálculo existente de EI
conserva su expresión con Ec, Ig y Bd. La sección CAD de interacción se contrasta con
las propiedades brutas, los materiales y los ejes del elemento.

## Datos automáticos o incompletos

Un factor cero o no numérico es Automático/no resuelto, no un k efectivo igual a uno.
Una tabla ausente, duplicada, sin correspondencia de piso/Unique_Name o una longitud
no disponible deja el dato pendiente. No se reemplaza lu con la altura del piso ni
con la longitud entre caras inferida. La procedencia y las incidencias se guardan
por columna en `col_import.json`, dentro de la instantánea que consume el reporte.

`GetRebarColumn` no cubre todas las clases de sección: por ejemplo, puede faltar fy
en una sección de Section Designer. No se inventa un material por defecto. Las
secciones no prismáticas/automáticas sin propiedades únicas quedan pendientes.
Un fallo al releer una propiedad elimina su valor anterior de la nueva captura.

Para completar valores sin reescribir Ag, inercias o materiales:

```text
cas columna props 15 --actualizar --bd 0.5
cas columna props-bulk 15 27 38 --actualizar --k2 0.8 --k3 1.0 --lu2 240 --lu3 270
cas columna props-bulk --todas --actualizar --bd 0.5
```

Los números son ejemplos de sintaxis, no valores recomendados para un modelo.
`--story Piso1` limita la actualización a un piso. Solo se recalcula la completitud
de los campos; no se recalcula Ec al editar f'c mediante `--actualizar`.
Los overrides manuales quedan registrados. Una importación nueva vuelve a leer las
propiedades del modelo; Bd adoptado se conserva automáticamente si el modelo es el
mismo, salvo que se indique `--bd auto` para restablecer el cálculo. Las propiedades
manuales de elementos fuera de la captura se conservan.

## Compatibilidad y cálculo por dirección

Los comandos y CSV anteriores con k/lu comunes siguen funcionando. El CSV admite
adicionalmente k2, k3, lu2 y lu3; cada valor direccional tiene prioridad sobre el común.
Un valor direccional explícito inválido no se reemplaza por el común.
El parser completo también admite `--k2 --k3 --lu2 --lu3` y un `--ec` explícito.

El procedimiento histórico etiqueta X a la flexión con M3/I33 y Y a M2/I22: el
cálculo utiliza k3/lu3 para la primera y k2/lu2 para la segunda. Estas etiquetas no
sustituyen la matriz local/global de ETABS. Se conserva el formato de tablas del
reporte, añadiendo los valores direccionales a la tabla de propiedades cuando existen.
