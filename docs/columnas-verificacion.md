# Columnas: entradas, ejes y verificación

El flujo mantiene los comandos `cas columna ...` y las tablas 1 y pasos 1–9 del reporte.
El cálculo se coordina en `application/column_design.py`, con funciones puras en
`columnas/`, adaptadores en `data/column_*.py` y presentación desde resultados guardados.

Para generar las superficies desde AutoCAD con el mismo método por fibras de muros,
consulte [Columnas CAD/fibras](columnas-cad-fibras.md). Esta entrada usa los comandos
existentes de diseño y reporte; no necesita duplicar el procedimiento estructural.

## Procedimiento

1. `cas columna etabs-import 7 3` lee una captura del modelo analizado/bloqueado.
   `--combinaciones U1,U2` permite elegir nombres exactos. Por defecto utiliza las
   combinaciones convencionales existentes; si no hay ninguna, captura las definidas.
   Conserva unidades y estado; restaura la selección tabular. No ejecuta ni guarda modelos.
2. Revisar las propiedades importadas con `cas columna props-list`; completar datos
   pendientes con `--actualizar`. Para Bd automático, declarar `--fraccion-viva` al
   importar; véase [criterio y cálculo](columnas-bd-automatico.md). La alternativa
   manual es `cas columna props C1 --actualizar --bd 0.5` (adopción de ejemplo).
   Véase [lectura automática y valores por dirección](columnas-propiedades-etabs.md).
   Se conserva la definición manual completa, por ejemplo:
   `cas columna props C1 --dos-inercias 1 300 5e6 2e6 1500 0.5`.
   Para grupos: `cas columna props-bulk C1 C2 -- --dos-inercias 1 300 5e6 2e6 1500 0.5`.
3. Cargar ambas superficies con `diagrama add` y asignarlas:
   `cas columna asignar C1 SEC EJES 0 0 0`, si esos ejes y orígenes coinciden.
   Para grupos: `cas columna asignar-bulk C1 C2 -- SEC EJES 0 0 0`.
4. `cas columna diseno` verifica todas las estaciones importadas.
5. `cas columna resumen` consulta el resumen; `cas columna report` genera Markdown/Word
   sin recalcular ni consultar ETABS.

La importación de una tabla vacía o inválida cancela la publicación completa. Los archivos
anteriores se conservan. Una falla al publicar archivos revierte las sustituciones ya
realizadas. El bloqueo de escritura impide consumir una actualización parcial.
La selección actual del modelo y sus unidades no se consideran instrucciones de diseño.

## Migración de propiedades

El ingreso individual y por grupos utiliza un parser común. Los modos explícitos son:

- `--dos-inercias k lu Ix Iy Ag Bd [fc fy]`.
- `--una-inercia k lu I Ag Bd [fc fy]`.
- Pares `--k --lu --ix --iy --ag --bd`, con sus valores y `--fc --fy` opcionales.

Sin indicador, cinco valores conservan la forma antigua con una inercia y materiales
predeterminados; ocho conservan la forma con dos inercias y ambos materiales.
Seis o siete valores coinciden con dos formatos distintos: se rechazan con un mensaje
que pide el modo explícito, sin intentar adivinar según el tamaño de los números.
Se conserva el prefijo histórico Story/UN para identificadores no numéricos.
`--story NombreExacto` permite resolver cualquier ambigüedad del piso.

`Ix` corresponde a I22 e `Iy` a I33 de la columna. Las unidades son cm, cm² y cm⁴;
`k` y `Bd` son adimensionales; f'c/fy/Ec se expresan en kgf/cm².
Los esfuerzos conservan P negativo en compresión, momentos en tf m y Station en m.
La tracción no se convierte en compresión para calcular pandeo.

## Ejes y origen

ETABS aporta la matriz local/global de cada elemento. La estabilidad se clasifica en X/Y
globales y se relaciona con cada dirección local mediante esa matriz. Una dirección local
oblicua requiere datos de ambas direcciones globales; no se identifica el sentido por nombres.
Los rótulos X/Y históricos de esbeltez/delta se conservan: X corresponde a flexión en
local 2 (M3/I33), Y a flexión en local 3 (M2/I22).

Para entradas manuales, `cas columna ejes C1 90` declara una columna vertical con +1
hacia arriba y +2 a 90° antihorarios de X global. `--todas` aplica esa misma declaración
explícita al grupo completo. Los elementos inclinados o sin base válida quedan pendientes.

`EJES giro d2_m d3_m` en la asignación confirma la base de la superficie y su origen
respecto al elemento. d2/d3 son nuevo origen menos origen ETABS, en ejes locales ETABS.
Se trasladan los momentos y después se gira la base. Las demandas originales y las
transformadas se guardan separadas. Los puntos graficados usan la referencia de la superficie.
Sin confirmación no se superponen demandas sin correspondencia como si fueran verificadas.

Un nombre de diagrama inválido genera error. Nunca se utiliza el primero disponible
como sustituto. El argumento histórico `diagrama_default` de `etabs-diseno` solo actúa
si el usuario lo indica expresamente y existen sus superficies nominal/de diseño:
asigna únicamente las columnas faltantes y deja la referencia pendiente de confirmación.
Las asignaciones existentes no se reparan silenciosamente ni se reemplazan por ese nombre.

## Cálculo y cobertura

La magnificación sin traslación sigue E.060 10.12.3:
δns = max(1, Cm / (1 − Pu/(0.75 Pc))), con Pc = π²EI/(k lu)².
Un denominador no positivo, propiedades inválidas o falta de estabilidad/ejes produce
SIN VERIFICAR; no se fuerza delta=1. Un pórtico clasificado con traslación requiere el
análisis correspondiente de E.060 10.13; esta ruta no supone que ETABS ya lo incorporó.
Referencia: [E.060 2009, 10.12.3](https://www.servilex.pe/documents/seguridad/ds010-2009-vivenda-e60.pdf).

Se conserva el procedimiento Q basado en las derivas SPX/X y SPY/Y y fuerzas SX/SY,
con Drift_R = 0.75 R Drift; los nombres no encontrados producen pendientes.
Para el criterio de ignorar esbeltez se utiliza el umbral más restrictivo entre
combinaciones. En envolventes sin curvatura simultánea se usa el límite conservador
M1/M2=1 y Cm=1; sus extremos no se interpretan como un estado físico único.

Cada demanda conserva columna, piso, estación, combinación y Step Type/Number.
Max/Min completos generan hasta ocho hipótesis de cotas P/M2/M3; se guarda su significado
como hipótesis de diseño, sin atribuir simultaneidad física a los extremos.
Envolventes incompletas, asignaciones/propiedades ausentes y fallos de capacidad quedan
visibles como SIN VERIFICAR, con motivo. La superficie nominal no sustituye a la de diseño.
La demanda axial fuera del dominio falla; no se recorta para aprobarla.
Los estados Mn del paso 8 son resistencias informativas y nunca sustituyen a las demandas.

El resumen identifica estación y combinación gobernantes, y separa CUMPLE, NO CUMPLE
y SIN VERIFICAR. `--station0` ofrece el filtro histórico como alcance parcial explícito:
una estación que cumple no acredita la columna completa.

## Resultados y pruebas

Se conservan los CSV históricos bajo `results/columnas/` y se agrega `diseno.json`,
que guarda entradas, huella, alcance, tablas y dictamen. Los comandos por etapas
recalculan sus dependencias a partir de entradas actuales; no consumen CSV derivados
antiguos. Cambios de propiedades, fuerzas, factores, superficies o ejes invalidan la
lectura del diseño guardado hasta calcular otra vez. El reporte consume esa misma
instantánea, incluso para ubicar los puntos en las superficies, sin cambiar el dictamen.

Las regresiones automáticas usan archivos temporales y dobles de ETABS con COM bloqueado.
Incluyen fórmula/dominio de δ, parser común, propiedades inválidas, ejes girados,
envolventes, extremo superior gobernante, columnas omitidas, rollback de importación,
datos desactualizados y reporte sin recálculo.
# Correcciones normativas de mínimos y esbeltez

El cálculo de columnas incorpora E.060 10.12.3.2 en el procedimiento de magnificación
de elementos a compresión cuya esbeltez no se puede ignorar. Para cada eje se aplica
`Mmin = Pu*(0.015 + 0.03*h)`, con Pu en tf, h en m y Mmin en tf·m, antes de multiplicar
por el delta correspondiente. Se conservan los momentos mayores y el signo conocido.
Si un momento es cero se comprueban ambos sentidos como hipótesis de diseño; no se
atribuye un signo nuevo a la fila importada. Con ambos momentos nulos se comprueban
las cuatro combinaciones de signos. Cm=1 cuando ambos extremos del eje tienen momento nulo.

`h2` y `h3` son dimensiones en cm paralelas a los ejes locales +2 y +3 de ETABS:
M2 utiliza h3, y M3 utiliza h2. El contorno CAD confirmado se gira a esos ejes para
obtenerlas. Sin CAD, la importación rectangular usa GetRectangle (t3 paralelo a +2,
t2 paralelo a +3); para otras formas se pueden declarar con
`cas columna props <UN> --actualizar --h2 <cm> --h3 <cm>`.
No se infieren dimensiones rectangulares a partir de Ag o las inercias. Si una dimensión
necesaria no está disponible, el resultado queda SIN VERIFICAR.

Las envolventes Max/Min mantienen sus límites firmados importados y aplican el mínimo
al axial de cada hipótesis de diseño, utilizando la cota común de magnificación.
El resultado guarda los momentos originales ETABS, los mínimos magnificados y los casos
comprobados. Los reportes presentan esos resultados sin recalcularlos.

E.060 10.11.5 se comprueba por eje: un elemento sometido a compresión con `klu/r > 100`
queda NO CUMPLE, incluso si su demanda P-M es pequeña. El incumplimiento conserva su
motivo en magnificación, verificación y resumen; no se transforma en falta de datos.
El valor 100 se admite. Los resultados anteriores a esta corrección requieren ejecutar
`cas columna diseno` de nuevo antes de emitir un reporte verificable.

Referencias: [E.060, 10.12.3.2 y 10.11.5](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf#page=82).
