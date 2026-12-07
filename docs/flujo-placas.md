# Flujo de placas: AutoCAD, ETABS, fibras y Word

## Instalación y etapas

Instalar con Python 3.9 o superior:

```powershell
python -m pip install -e ".[test,wall-workflow]"
cas placas iniciar placas.json
```

1. Predimensionar dimensiones en AutoCAD y modelar/analizar en ETABS como habitualmente.
2. Completar la plantilla: placas, nombres físicos de pisos, secciones, materiales,
   dimensiones de almas efectivas, combinaciones y correspondencia de ejes/origen.
3. Ejecutar `cas placas predimensionar placas.json`. Entrega CSV y Word con As por
   núcleo, diámetro propuesto, número de barras, altura restante y combinación gobernante.
   Incluye todas las placas/pisos declarados. El número es una propuesta inicial por
   dirección, basada en Mu/(phi fy z); no incluye una comprobación final biaxial.
4. Dibujar el refuerzo adoptado en CAD con las capas de la sección correspondiente.
5. Ejecutar `cas placas verificar placas.json`. Importa geometría/barras, genera los
   diagramas nominal y de diseño, obtiene c y verifica cada combinación/extremo.
6. Revisar `reporte_placas.docx` y los anexos de la corrida. Para regenerar solo el Word:
   `cas placas reporte ruta/results.json`. No vuelve a consultar modelos ni cambia estados.

El programa captura resultados existentes; no ejecuta el análisis de ETABS, no cambia
unidades ni selecciones y no escribe en ETABS/AutoCAD. Los cambios de CAD se incorporan
en una nueva corrida explícita, conservando los resultados anteriores.

## Convención CAD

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
  diferentes para crear un vector PMM. Max/Min de envolvente permanece SIN VERIFICAR.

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

`analysis.fiber_size_cm` controla la discretización del estado a la demanda; `angles`
y `stations` controlan la superficie PMM exportada. El D/C radial 3D se contrasta con
la capacidad compatible a P constante antes de aprobar PMM. Si difieren en aprobación,
el control queda pendiente para refinar la superficie.

## Acero fijo y verificaciones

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
y adoptado: **el cálculo no modifica el acero dibujado para lograr que cumpla**.

Otros datos: R, fyt, k_buckling, basement; `joint_Av_cm2` debe ser el acero continuo
que cruza la junta; `joint_normal_kg` es compresión positiva de contacto (cero es una
hipótesis conservadora explícita). `boundary_method` es ESFUERZO o DEFORMACION;
este último requiere `delta_u_cm` global. `boundary.length_cm` y `boundary.height_cm`
son las provisiones adoptadas. La banda 0.15..0.20 f'c se trata conservadoramente
como requisito de borde cuando no se dispone de una historia de activación.

El corte transversal no demuestra anclajes, empalmes ni disposición vertical de
estribos. Si requiere borde, esos controles detallados quedan SIN VERIFICAR y se
identifican en Word. La torsión no nula queda igualmente pendiente: no existe un
verificador de torsión en el motor previo. Las demandas deben incluir los efectos
de segundo orden del modelo. Estas limitaciones no se convierten en aprobaciones.

## Resultados y demostración

Cada corrida crea una carpeta nueva: results.json (fuente del informe), fuerzas
originales y normalizadas, predimensionamiento, curvas nominales/de diseño, controles,
ejes neutros, figuras y un Word consolidado con todas las placas/pisos y demandas.
Errores de una sección o placa se registran y permiten continuar con las demás.
El estado diferencia CUMPLE, NO CUMPLE y SIN VERIFICAR.

```powershell
cas placas ejemplo demostracion
cas placas predimensionar demostracion/placas.json
cas placas verificar demostracion/placas.json
python scripts/verify.py
```

El ejemplo es sintético: placa asimétrica de 120 cm, dos pisos, 26 barras, dos
combinaciones simultáneas y ambos extremos. No representa un modelo real ni verifica
la edificación del usuario. Las pruebas bloquean COM y usan directorios temporales.

Referencias: [E.060 oficial, capítulos 9, 10, 11 y 21](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf),
[unidades CSI](https://docs.csiamerica.com/help-files/etabs-api-2015/html/2ba176ce-ae79-6580-3f07-a96885e73d11.htm).
