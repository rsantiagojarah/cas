# Flujo de muros: AutoCAD, ETABS, fibras y Word

## Instalación y etapas

Instalar con Python 3.9 o superior:

```powershell
python -m pip install -e ".[test,wall-workflow]"
cas muros iniciar muros.json
```

1. Predimensionar dimensiones en AutoCAD y modelar/analizar en ETABS como habitualmente.
2. Completar el asistente de `cas muros iniciar muros.json`: seleccionar muros/pisos,
   tipos, materiales, dimensiones efectivas de almas, combinaciones y referencia de ejes.
   Para modificar después un grupo de tipos, muros o pisos: `cas muros editar muros.json`.
3. Ejecutar `cas muros predimensionar muros.json`. Entrega CSV y Word con As por
   núcleo, diámetro propuesto, número de barras, altura restante y combinación gobernante.
   Incluye todas las placas/pisos declarados. El número es una propuesta inicial por
   dirección, basada en Mu/(phi fy z); no incluye una comprobación final biaxial.
4. Dibujar el refuerzo adoptado en CAD con las capas de la sección correspondiente.
5. Ejecutar `cas muros verificar muros.json`. Importa geometría/barras, genera los
   diagramas nominal y de diseño, obtiene c y verifica cada combinación/extremo.
6. Revisar `reporte_placas.docx` y los anexos de la corrida. Para regenerar solo el Word:
   `cas muros reporte ruta/results.json`. No vuelve a consultar modelos ni cambia estados.

El grupo de comandos se llama `muros`; `placas` se conserva como alias compatible.
Los comandos históricos `cas muro ...` siguen disponibles. El nombre del JSON es libre:
puede usar `muros.json` o continuar con `placas.json`. Los JSON existentes, capas CAD,
rutas de salida y archivos de resultados conservan su formato y no necesitan migración.

### Asistente de terminal

En una terminal interactiva, `iniciar` pregunta por los datos y escribe el JSON al
terminar. Puede leer nombres de piers, pisos reales de cada pier, alturas, elevaciones,
casos y combinaciones del ETABS abierto; no analiza ni guarda el modelo, cambia unidades
o altera la selección de tablas. Las dimensiones nativas se ofrecen como referencia
para que el usuario confirme las almas efectivas. Si ETABS no está disponible, permite
introducir los nombres y alturas manualmente, sin simular una captura correcta.

Se ingresa una vez el material común y un CAD común. Cada tipo puede usar otro archivo,
material, unidades o capas. Las capas CAS se proponen automáticamente y pueden editarse.
Se seleccionan índices o rangos como `1,3-5`, nombres exactos separados por comas o
`todos`. `ninguno` se admite en selecciones opcionales. Los nombres de piso no se
interpretan como números de nivel. Para un mismo tipo, el dibujo se reutiliza por piso.

Rx/Ry, μ y las combinaciones correspondientes a cada dirección se confirman explícitamente.
Las combinaciones restantes quedan fuera de la amplificación sísmica por capacidad.
El asistente no exige ingresar un acero horizontal adoptado para el modo de cantidades.
Los ejes manuales permanecen pendientes hasta confirmarlos; al cambiar un tipo asignado,
su referencia CAD o refrescar el catálogo, sus referencias manuales requieren revisión.
Section Designer y CAD global conservan las comprobaciones nativas del flujo de cálculo.

`editar` abre un menú para materiales por tipos, combinaciones/factores, tipos CAD,
asignaciones por grupos, ejes, catálogo o título/carpeta de salida. Conserva campos
avanzados existentes que no se hayan modificado. Guardar muestra el resumen y crea un
respaldo `muros.json.bak-...` del original; detecta cambios concurrentes y no los pisa.
`/cancelar`, Ctrl+C o fin de entrada salen sin guardar cambios.

Para automatizaciones o uso sin terminal interactiva, `iniciar` conserva la creación de
plantilla sin preguntas. Las variantes explícitas son:

```powershell
cas muros iniciar muros.json --asistente
cas muros iniciar muros.json --plantilla
cas muros editar muros.json --asistente
```

El primer comando y el segundo son alternativas para crear un archivo nuevo. `editar`
necesita entrada interactiva o `--asistente`. El asistente no modifica CAD ni calcula
capacidades: prepara la misma configuración que consumen `predimensionar` y `verificar`.

El programa captura resultados existentes; no ejecuta el análisis de ETABS ni escribe
en el modelo ETABS/AutoCAD. Conserva las unidades actuales. Para leer las combinaciones
configuradas ajusta temporalmente la selección de tablas y restaura la selección original,
también cuando falla la lectura. Los cambios de CAD se incorporan en una nueva corrida
explícita, conservando los resultados anteriores.
La conexión y cada lectura del flujo `muros` solicitan conservar las unidades actuales;
los comandos históricos mantienen su contrato previo de conexión.

## Convención CAD

Se recomienda **un único DXF con un dibujo por tipo**, sin exportar un detalle por
placa o piso. También se conservan los archivos individuales. El nombre del archivo
y los identificadores de tipo son libres: `S1`, `S2` son ejemplos, no nombres obligatorios.
El asistente permite elegir los tipos y su CAD común, con capas independientes.
La opción `--plantilla` prepara dos tipos de ejemplo con la misma ruta `placas.dxf`.
El usuario dibuja las secciones adoptadas. En la plantilla, elimine los tipos o
asignaciones de ejemplo que no correspondan, o complete los datos con `editar`.

Cada sección tiene capas únicas, configurables en `sections.<id>.cad.layers`:

| Rol | Capa del ejemplo | Entidad y significado |
|---|---|---|
| `concrete` | `CAS_CONCRETE_S1` | Perímetro real como polilínea cerrada |
| `holes` | `CAS_HOLES_S1` | Polilíneas cerradas de vacíos, interiores y sin superposición |
| `bars` | `CAS_BARS_S1` | Un círculo por barra longitudinal de núcleo |
| `web_bars` | `CAS_WEB_BARS_S1` | Un círculo por barra longitudinal distribuida del alma |

Se usa el diámetro geométrico de cada círculo; no se interpreta texto como «10 Ø5/8».
No dibujar estribos, ejes, cotas o textos en esas capas. Para S2, S3, etc., usar otras
capas y entradas en `sections`. Una sección puede asignarse a muchos pisos/placas.

Para colocar S1 y S2 en la misma lámina, ambas entradas `cad.path` apuntan al mismo
archivo. S2 utiliza, por ejemplo, `CAS_CONCRETE_S2`, `CAS_HOLES_S2`, `CAS_BARS_S2`
y `CAS_WEB_BARS_S2`. Los nombres de capas son configurables y no distinguen mayúsculas.
No se identifica el tipo por proximidad a un texto, posición en la hoja ni nombre del archivo.
El programa detecta selecciones parcialmente compartidas entre tipos en un mismo archivo
y deja esos tipos sin verificar, continuando con los independientes. Una selección
exactamente igual puede reutilizarse para el mismo detalle con otros materiales.

El dibujo es un **corte horizontal**: +2 a la derecha y +3 hacia arriba en la hoja.
Los rótulos de ejes van en otra capa; son referencias visuales, no instrucciones que
el lector interprete automáticamente. La relación con los ejes y el origen del pier
ETABS se configura por placa/piso según la sección siguiente. Un giro en planta puede
reutilizar el mismo tipo con su correspondencia; una reflexión no se supone como giro.

- Unidades `mm`, `cm` o `m` explícitas; el motor trabaja en cm y kgf/cm².
- Secciones planas XY. DXF soporta bloques transformados, polilíneas con arcos
  discretizados y círculos. Círculos escalados no uniformemente se rechazan.
- DWG: debe estar abierto; lectura COM de polilíneas sin bulges y círculos en ModelSpace,
  normal +Z. Para bloques/arcos usar DXF, sin necesidad de controlar la pantalla.
- Formas cóncavas y huecos se admiten. Contornos cruzados, barras fuera del concreto,
  círculos duplicados y polígonos superpuestos se rechazan.
- Los contornos disjuntos requieren `cad.compatible_disconnected: true`, declaración
  de acción compuesta y compatibilidad de deformaciones; por defecto no se supone.
- `curve_tolerance_cm` controla aproximaciones de curvas (por defecto 0.02 cm).
  El reporte conserva tolerancia, handles, capas, unidades y hash del snapshot.

El importador centra el dibujo en su centroide de concreto. `cad.rotation_deg` gira la
base CAD para expresar la geometría en los ejes de la sección. La traslación del dibujo
en la lámina no se interpreta como excentricidad del modelo estructural.

## Fuerzas y correspondencias

`source.kind = "etabs"` lee una sola captura de Pier Forces y Story Definitions del
modelo analizado/bloqueado. Lee las unidades actuales CSI y convierte fuerzas a tf,
momentos a tf m y alturas a cm; no las modifica en ETABS.

Alternativamente:

```json
{"kind":"csv", "path":"forces.csv", "force_unit":"tf", "length_unit":"m"}
```

El CSV debe incluir Story, Pier, Output Case, Location, P, V2, V3, T, M2 y M3.
Step Type y Step Number se conservan. Declarar `combinations` con los nombres exactos
de las combinaciones del proyecto y exportar Top y Bottom de cada piso.

No se infieren direcciones de «MEX/MEY» ni pisos a partir de dígitos. CSV requiere
`height_cm` y `elevation_cm`; ETABS aporta esos valores y rechaza contradicciones con
la configuración. Las placas/pisos de la captura sin asignación quedan identificados
y no permiten afirmar que se verificó la edificación completa.

Por placa o piso se exige `axes` con `confirmed: true`, `rotation_deg`, `d2_m`, `d3_m`:
estos desplazamientos son **centroide de la sección menos origen de las fuerzas ETABS**,
expresados en los ejes ETABS 2/3. Cero solo es correcto si ambos orígenes coinciden.

- P conserva compresión negativa y tracción positiva.
- x de la sección corresponde al eje 2; y, al eje 3. M2 = suma(y P), M3 = -suma(x P).
- Primero: M2'=M2-d3 P; M3'=M3+d2 P; T'=T-d2 V3+d3 V2.
- Después se gira la base de M2/M3 y V2/V3 con el giro declarado.
- Se guardan los valores originales y transformados. No se combinan máximos de filas
  diferentes para atribuirles simultaneidad física. En diseño por cantidades, los
  extremos Max/Min completos generan subcombinaciones de diseño; véase el alcance siguiente.

### Correspondencia automática y puntos en las superficies

`axes` admite tres modos compatibles con el formato manual existente:

- `manual` (predeterminado): conserva `confirmed`, `rotation_deg`, `d2_m` y `d3_m`.
- `section_designer`: declarar `{"mode":"section_designer","section_name":"MEX1_DETALLE_4200"}`.
  La captura ETABS lee el ángulo del pier, centroides Top/Bottom, asignaciones de sección
  y geometría SD con precisión de edición. Para piers, X de SD es local 2 e Y es local 3;
  no se usa la convención de columnas. El CAD debe estar dibujado en esos ejes de SD.
  La sección CAD, centrada, se compara con el contorno y cada barra de la sección SD
  asignada al pier/piso/extremo. Solo entonces se acepta la correspondencia: el giro es
  `cad.rotation_deg` más la colocación física declarada (cero por defecto), y el centroide de diseño se coloca en el origen de las resultantes
  del pier, como sección de diseño asignada. La ubicación del dibujo en la lámina no
  genera excentricidad. No se gira la sección para mejorar un D/C. En predimensionamiento
  se usa la referencia SD asignada, sin afirmar que ya se comprobó el acero CAD final.
- `global_cad`: el dibujo debe usar las coordenadas globales reales XY del modelo.
  Se usa el centroide CAD global, el centroide nativo de cada extremo y el ángulo del pier
  para obtener giro y excentricidades. No corresponde a un detalle trasladado en una lámina.

La referencia automática requiere piers verticales y datos nativos completos. En un CSV
puede conservarse la captura mediante `source.references_path`, un JSON de referencias
nativas que queda identificado por su hash. No se deducen ejes de MEX/MEY ni de la forma.
Cada fila guarda su referencia resuelta y su fuerza transformada; el CSV de demandas
incluye fuente, giro y desplazamientos. Las convenciones de fuerza y signo no cambian.

Además se leen los contornos de las áreas analíticas del pier. Para un pier planar,
se comprueba que las direcciones larga/corta de la sección no estén intercambiadas
respecto al modelo. Una referencia SD que coincide consigo misma no basta para pasar
ese control. Sin prueba de orientación, el control permanece SIN VERIFICAR.

Si se necesita colocar en CAS una copia de SD con orientación física distinta, debe
declararse `axes.placement_rotation_deg` (positivo antihorario) y su justificación en
`placement_source`; no se elige a partir de un D/C. Con colocación alpha y giro CAD beta,
la geometría CAD se expresa mediante el giro -beta y las fuerzas del pier mediante
-(alpha+beta). Por ejemplo, alpha=-90 y beta=90 colocan la geometría en los ejes del
pier y conservan exactamente sus P/M2/M3. La sección guardada en ETABS no se modifica;
esta colocación y su procedencia quedan en el resultado y en el pie del gráfico.

Todas las filas válidas capturadas se conservan aun si falla la verificación de ejes,
sección u otro dato. Las superficies muestran los puntos por piso; Max/Min usa cruces.
Si existen giro/desplazamientos numéricos todavía no confirmados, se muestran solo como
referencia provisional, señalada en la figura, y el diseño permanece SIN VERIFICAR.
Si no hay correspondencia numérica, las demandas aparecen en un panel independiente
con sus ejes ETABS, sin superponer coordenadas incompatibles. Mostrar puntos no aprueba
una demanda ni hace simultáneas las filas Max/Min.

Los resultados antiguos que no guardaron demandas por caso requieren ejecutar `verificar`
de nuevo. Regenerar un reporte no consulta archivos externos para inventar esas filas.

Referencias de ejes: [CSI, GetSectionProperties](https://docs.csiamerica.com/help-files/etabs-api-2016/html/04d412b6-b2d0-4600-11c8-0ee456497919.htm)
y [CSI, Section Designer Manual, capítulos 2 y 3 (copia del manual)](https://studylib.net/doc/14374205/section-designer-manual).

## Método por fibras y significados de c

`axis.sections` admite polígonos generales con huecos y barras discretas. El concreto
se divide en fibras triangulares. Cada estado integra exactamente la fracción de fibra
dentro del bloque comprimido y descuenta los segmentos circulares ocupados por barras.
Se conserva el área incluso en bordes oblicuos o cóncavos. Secciones planas permanecen
planas y el acero es elástico perfectamente plástico.

Para resistencia se aplica E.060 2009: epsilon_cu=0.003; bloque Whitney 0.85 f'c;
beta1=0.85 hasta 28 MPa, 0.65 desde 56 MPa e interpolación intermedia. Phi corresponde
a 9.3.2.2 (0.70 en compresión con estribos, con incremento permitido hasta 0.90),
resolviendo su dependencia de phi Pn y Pb. El límite axial de diseño es 0.80*0.70*P0.
La entrada de f'c exige al menos 17 MPa y fy/Es debe ser menor que 0.003.

- `c_nominal`: eje neutro al alcanzar resistencia nominal al **P aplicado** y en la
  dirección vectorial M2/M3. Se obtiene por equilibrio, no interpolando etiquetas
  de ángulos ni usando la dirección del momento como orientación del eje neutro.
  Se usa en los controles de borde.
- `neutral_at_demand`: equilibrio de las fuerzas aplicadas con una ley parabólica
  de meseta de 0.85 f'c desde epsilon=0.002, concreto sin tracción. Incluye plano,
  dirección, deformación y residuo. Es una estimación constitutiva independiente;
  no sustituye el c nominal ni un análisis de servicio/fisuración calibrado.
- En deformación uniforme no existe c finito. Una solución no convergente o más allá
  de epsilon_c=0.003 se informa como pendiente, sin inventar un valor.

`analysis.fiber_size_cm` controla la discretización del estado a la demanda. `angles`
y `stations` son las cantidades **iniciales** de orientaciones y niveles axiales. La
malla se refina con nuevos estados de compatibilidad a mitad de los intervalos y de
las facetas, hasta alcanzar `analysis.surface_tolerance` (por defecto 0.01 = 1 %).
El estimador compara capacidades de los cortes, sin penalizar cambios tangenciales
que no modifican su contorno. No es una cota analítica de error para cualquier carga.

Se guardan las cantidades finales, historial de refinamiento, error estimado y estado
de convergencia por sección y por superficie. Cada demanda se contrasta adicionalmente
con compatibilidad directa a P constante y en la intersección radial PMM. Un acuerdo
en «cumple/no cumple» no sustituye la comprobación numérica de precisión.

Los límites de trabajo son `analysis.max_angles` (192), `max_stations` (201) y
`max_refinements` (12). Si se agotan antes de cumplir la tolerancia, el resultado
queda SIN VERIFICAR. Aumentar el límite debe ser una decisión explícita; nunca se
declara convergente una malla por el solo hecho de haber terminado el cálculo.

Los gráficos usan la misma conectividad que las consultas PMM: caras triangulares,
contornos transversales y cierre del límite axial. Se añaden los cortes M3=0 (P–M2)
y M2=0 (P–M3); no son curvas obtenidas fijando el ángulo del eje neutro. Se conserva
P negativo a compresión y se invierte únicamente el sentido visual del eje vertical
para mostrar la compresión arriba. Las demandas biaxiales se muestran en la vista 3D.

Los resultados anteriores sin registro de convergencia requieren una nueva corrida
`cas muros verificar muros.json`. Regenerar únicamente el Word consume los datos
archivados y no corrige sus capacidades; la figura los identifica como no verificados.

## Diseño de cantidades y verificación del detalle

Se conserva el flujo anterior de muros: solicitaciones, interacción, cortante por
capacidad, Vc, Vs, acero horizontal y vertical, juntas/deslizamiento, carga axial,
espesor, bordes y agrietamiento. La superficie y c proceden ahora del CAD por fibras.

`checks.reinforcement_mode` distingue dos contratos:

- `design`: dimensiona cantidades de acero horizontal, vertical y de junta, como
  el flujo original. No exige diámetro ni separación horizontal previos. Guarda
  cuantías, cm²/m y Av de junta; el diámetro, separación, cortinas y anclajes se
  detallan después. La cantidad propuesta no sustituye las barras del CAD dentro
  de PMM: una insuficiencia del distribuido dibujado exige actualizar el detalle y
  repetir la corrida. `cas muros iniciar` prepara este modo.
  Los bordes se dimensionan en longitud y altura; no se exige adoptar previamente
  esas dimensiones, estribos ni anclajes para calcular la propuesta original.
  Conserva el filtro original `Location=Bottom`. Los extremos Top capturados se
  guardan como `reference_only`, con estado REFERENCIA y sin aprobarlos ni usarlos
  para cambiar el dictamen. `checks.design_locations=["Bottom","Top"]` permite
  solicitar explícitamente ambos extremos. La cobertura se exige para los extremos
  incluidos en ese filtro; no se inventan resultados Bottom ausentes.
- `verify`: compara el armado adoptado sin aumentarlo. Se mantiene como valor
  predeterminado para configuraciones anteriores que no declaran el modo.

`R_by_combination` permite factores explícitos por nombre exacto de combinación,
por ejemplo Rx=7 para las combinaciones SX y Ry=3 para SY. `R` es la alternativa
común. `capacity_combinations` limita la amplificación a las combinaciones sísmicas
declaradas; las otras utilizan el cortante de análisis.

`source.joint_contact_cases` declara los casos permanentes que se capturan por
separado, restaurando la selección ETABS. Se conserva el criterio conservador del
flujo corregido: factor 0,9 sobre la mínima compresión disponible entre filas
Bottom de esos casos, sin sumar máximos. Se guardan las filas y su procedencia;
con información incompleta se dimensiona sin acreditar compresión de contacto.
`joint_normal_kg` explícito tiene precedencia y `joint_mu` define la fricción.
Una resultante de tracción no acredita compresión de contacto.

En `design`, Max/Min completos se procesan con las permutaciones de los extremos
P, M2 y M3: cuatro en el caso plano y ocho en el biaxial. Son subcombinaciones de
diseño, no estados físicos simultáneos. Cada una consulta la superficie por fibras
y proporciona Mn, capacidad de diseño y c nominal al procedimiento original.
Se conservan las filas ETABS y se exporta `subcombinaciones_diseno.csv`. El gráfico
del reporte muestra solo las filas ETABS del filtro de diseño, con un color por piso;
no agrega subcombinaciones auxiliares ni extremos fuera del filtro. Un extremo incompleto permanece
SIN VERIFICAR. Véase [CSI, diseño de muros, 1.3.5](https://docs.csiamerica.com/manuals/etabs/Shear%20Wall%20Design/SWD-AS-3600-09.pdf#page=17).

El corte reutiliza `design_shear` y la altura crítica de `critical_height`:
Mn/Mua limitado por R dentro de esa altura, y Vua por encima. `verify` conserva
el tratamiento estricto de falta de correspondencia y las cotas conservadoras;
una cota R·máx|V| no se sustituye por una evaluación real Mn/Mua.

El Word recupera las tablas 1–9, 5A/5B, 8C/8D y 9A/9B del reporte original, con
desarrollo de cantidades y anexos CSV por cortante, acero, junta, axial, bordes y
agrietamiento. Reutiliza el generador original: A4, márgenes de una pulgada,
títulos Arial Narrow de 14/12 pt y cuerpo Consolas de 9 pt, separadores de 70 signos
`=` y tablas de texto centradas con bordes `+---+` y `|`. Conserva el orden
1, 2, 3, 4, 5, 5A, 5B, 6, 7, 8, 9A, 9B, 8C, 8D, 9; las superficies y demandas
se incluyen al final. También guarda `reporte_placas.txt` y `reporte_placas.md`.
Las etiquetas, títulos y columnas se recuperaron de `1a4c296`, no se reconstruyen
en cada adaptador. Se conservan en `axis/reportes/wall_layout.py`; su procedencia
figura en `docs/reportes-muros-origen.json`. Las tablas anchas se ajustan
horizontalmente para mantener sus bordes dentro de los márgenes y Consolas 9 pt.
El Word conserva únicamente el encabezado original, las quince tablas y la imagen
de superficie nominal/de diseño por tipo. No agrega «Datos de la corrida», resúmenes,
anexos, hashes, fechas UTC, diagramas auxiliares ni explicaciones del funcionamiento
interno. La procedencia, precisión, cantidades detalladas y ejes neutros permanecen
en `results.json` y CSV; regenerar el Word no los modifica. `SV` significa SIN VERIFICAR.

`sections.<id>.checks`, `walls[].checks` y `stories[].checks` se combinan en ese orden;
el último reemplaza la propiedad completa del anterior. Las dimensiones y el refuerzo
de un alma efectiva se declaran mediante `webs`:

```json
{"axis":2, "length_cm":120, "thickness_cm":25,
 "horizontal":{"diameter_mm":9.525,"spacing_cm":15,"layers":2}}
```

La interacción usa toda la geometría real. Corte y mínimos se comprueban por alma
efectiva declarada, sin convertir una sección L/T en un rectángulo para flexión.
V3 exige definir también un alma efectiva en dirección 3. Para varias direcciones,
`vertical_bar_handles` por alma identifica qué barras distribuidas le corresponden;
no se cuenta automáticamente el mismo acero en ambas. Con una sola alma se usa
la capa `web_bars`. El acero de núcleo no sustituye automáticamente al distribuido.

Se comprueban PMM, agrietamiento con inercias reales, espesor, cuantías y espaciamientos,
dos cortinas, corte amplificado por capacidad limitado por R, límite Vn, junta,
compresión auxiliar centrada y requisitos/extensión de borde. Se informa requerido
y adoptado o dimensionado: **el cálculo no modifica el acero dibujado para lograr que cumpla**.

Otros datos: R, fyt, k_buckling, basement; `joint_Av_cm2` debe ser el acero continuo
que cruza la junta; `joint_normal_kg` es compresión positiva de contacto (cero es una
hipótesis conservadora explícita). `boundary_method` es ESFUERZO o DEFORMACION;
este último requiere `delta_u_cm` global. `boundary.length_cm` y `boundary.height_cm`
son las provisiones adoptadas para `verify`. En `design`, se guarda la longitud y
altura requerida, y la banda 0.15..0.20 f'c conserva la continuidad entre pisos del
procedimiento original. El mismo criterio de activación se comparte con el motor anterior.

El diseño original dimensiona cantidades y bordes; el detallado de anclajes,
empalmes y estribos es posterior. `verify` mantiene pendientes esos controles
cuando faltan datos. La torsión está fuera del diseño original: si es relevante,
se conserva como control adicional SIN VERIFICAR en Word y CSV, sin atribuirle una
aprobación. Valores de |T| inferiores a 10^-6 Tn·m se tratan como ruido numérico.
Las demandas deben incluir los efectos de segundo orden definidos en ETABS.

## Resultados y demostración

Cada corrida crea una carpeta nueva: results.json (fuente del informe), fuerzas
originales y normalizadas, predimensionamiento, curvas nominales/de diseño, controles,
ejes neutros, figuras y un Word consolidado con todas las placas/pisos y demandas.
Errores de una sección o placa se registran y permiten continuar con las demás.
El estado diferencia CUMPLE, NO CUMPLE y SIN VERIFICAR.

```powershell
cas muros ejemplo demostracion
cas muros predimensionar demostracion/placas.json
cas muros verificar demostracion/placas.json
python scripts/verify.py
```

El comando de ejemplo crea un solo DXF con dos detalles asimétricos de 120 cm,
capas independientes y rótulos +2/+3 en `CAS_REFERENCE`. S1 tiene barras de núcleo
de 5/8 pulg y S2 de 1/2 pulg; ambos tienen 26 barras incluyendo el alma. La configuración
asigna S1 a Story 1 y S2 a Azotea, con dos combinaciones simultáneas y ambos extremos.
Es sintético: no representa un modelo real ni verifica la edificación del usuario.
Las pruebas bloquean COM y usan directorios temporales.

Referencias: [E.060 oficial, capítulos 9, 10, 11 y 21](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf),
[unidades CSI](https://docs.csiamerica.com/help-files/etabs-api-2015/html/2ba176ce-ae79-6580-3f07-a96885e73d11.htm).
