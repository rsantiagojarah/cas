# Inventario MCP de la plantilla ETABS

Fecha local: 24/12/2026. ETABS 19.1.0. Sesión inspeccionada: `(Untitled)`.
Revisión de solo lectura. No se ejecutó análisis ni diseño, ni se desbloqueó, editó o guardó el modelo.

El modelo activo al inicio y al final de esta revisión no tiene puntos, barras ni áreas. La configuración que se documenta aquí es la plantilla sin título; difiere del modelo Vivienda_Estevan_E030_2026 revisado en la consulta anterior.

## Inventario

| Definición | Contenido |
|---|---|
| Patrones | 11: CM, CV, CVT, PP, SISMOX, SISMOX+, SISMOX-, SISMOY, SISMOY+, SISMOY-, ~LLRF |
| Casos | 14: cuatro gravitatorios, seis sísmicos estáticos, Modal, SPX, SPY y ~LLRF |
| Combinaciones | 9: cinco de resistencia, tres de servicio y ENVOLVENTE |
| Materiales | 7: 4000Psi, A416Gr270, A615Gr60, A992Fy50, ALBAÑILERIA, ALIGERADOH20, CONC210 |
| Secciones de barra | 12 |
| Secciones de área | 7 |
| Fuente de masa | MsSrc1 |
| Diafragmas definidos | D1, rígido; no hay objetos a los que comprobar su asignación |
| Pisos | Base y Story1 a Story4; altura de cada piso 144 in = 3.6576 m |
| Section Designer | Sección de pier Pier1 |

## Cargas y masa

- CM: Live; multiplicador de peso propio 0.
- CV: Live; multiplicador de peso propio 0.
- CVT: Live; multiplicador de peso propio 0.
- PP: Dead; multiplicador de peso propio 1.
- SISMOX: Quake; multiplicador de peso propio 0.
- SISMOX+: Quake; multiplicador de peso propio 0.
- SISMOX-: Quake; multiplicador de peso propio 0.
- SISMOY: Quake; multiplicador de peso propio 0.
- SISMOY+: Quake; multiplicador de peso propio 0.
- SISMOY-: Quake; multiplicador de peso propio 0.
- ~LLRF: Other; multiplicador de peso propio 0.

La masa definida es PP + CM + 0.50 CV + 0.25 CVT. Incluye masa lateral y masa añadida; la opción de masa vertical está desactivada. La fracción de masa sísmica no define por sí sola la fracción de carga viva sostenida de Bd.

**Hallazgo:** CM está clasificado como Live. Si representa carga muerta adicional debe clasificarse como SuperDead/Dead. CAS utiliza el tipo del patrón para determinar la contribución sostenida; una clasificación como Live puede asignarle la fracción sostenida de carga viva, salvo criterio explícito que lo sustituya.

## Materiales y secciones

`CONC210` tiene f'c = 4000 psi = 27.579 MPa = 281.23 kgf/cm². Se comprobó por la API y por la tabla Material Properties - Concrete Data. Su nombre no coincide con una resistencia de 210 kgf/cm²; debe fijarse nombre y resistencia según lo realmente adoptado.

`ALIGERADOH20` también tiene f'c = 4000 psi y su densidad/peso volumétrico es cero. Puede ser una decisión de modelado del aligerado si su peso se ingresa mediante cargas; aquí no hay geometría ni asignaciones de carga con las que comprobarlo.

`A615Gr60` tiene fy = 60000 psi, aproximadamente 4218.42 kgf/cm². El fy usado en CAS/CAD debe ser consistente con la adopción de materiales, sin inferirlo solo del nombre.

| Sección de barra | Forma | Material |
|---|---|---|
| C50X25 | Rectangular | CONC210 |
| ConcBm | Rectangular | ALIGERADOH20 |
| ConcCol | Rectangular | ALIGERADOH20 |
| FSec1 | SD | 4000Psi |
| SteelBm | I | A992Fy50 |
| SteelCol | I | A992Fy50 |
| V15X65 | Rectangular | CONC210 |
| V20X25 | Rectangular | CONC210 |
| V25X40 | Rectangular | CONC210 |
| V25X50 | Rectangular | CONC210 |
| V25X65 | Rectangular | CONC210 |
| W8X31 | I | A992Fy50 |

ConcBm y ConcCol utilizan ALIGERADOH20, de peso volumétrico cero. Debe evitarse su uso accidental como vigas o columnas normales; actualmente no hay elementos que las utilicen.

| Sección de área | Familia | Comportamiento | Espesor de membrana [cm] | Material |
|---|---|---|---:|---|
| ALIGERADOH20 | Slab | Membrane | 20.00 | ALIGERADOH20 |
| Deck1 | Deck | Membrane | 8.89 | 4000Psi |
| MA25 | Wall | Membrane | 25.00 | ALBAÑILERIA |
| ME25 | Wall | Membrane | 25.00 | CONC210 |
| Plank1 | Slab | Membrane | 20.32 | 4000Psi |
| Slab1 | Slab | ShellThin | 20.32 | 4000Psi |
| Wall1 | Wall | ShellThin | 30.48 | 4000Psi |

ME25 y MA25 son Membrane: si el modelo debe representar flexión fuera del plano, el comportamiento de shell debe revisarse conforme al alcance adoptado.

## Casos sísmicos

Los seis casos SISMOX/Y son LinearStatic con patrones Quake User Coefficient, no User Loads.

| Patrón | Dirección activa | Coeficiente C | K |
|---|---|---:|---:|
| SISMOX- | XDirMinusE | 0.2953 | 1 |
| SISMOX | XDir | 0.2953 | 1 |
| SISMOX+ | XDirPlusE | 0.2953 | 1 |
| SISMOY- | YDirMinusE | 0.5906 | 1 |
| SISMOY | YDir | 0.5906 | 1 |
| SISMOY+ | YDirPlusE | 0.5906 | 1 |

El rango vertical es Base–Story4 y la excentricidad es 0.05. Los sufijos + y - representan la excentricidad, no el sentido opuesto de la fuerza sísmica. Cada patrón tiene una sola dirección/variante activada.

SPX aplica U1 y SPY aplica U2. Ambos utilizan ME y un factor de aceleración equivalente a 9.81 m/s². Combinación modal CQC; direccional SRSS; excentricidad accidental declarada 0. No incluyen una segunda dirección de excitación ni componente vertical en estos casos.

Las funciones ALBAÑILERIA, DUAL y ME están registradas bajo Functions - Response Spectrum - Peru NTE E030 2014. Son zona 4, categoría A, suelo S2, Ia=Ip=1 y amortiguamiento 5%; sus R0 son 3, 7 y 6 respectivamente. Existe también UnifRS, definida por el usuario.

Para una plantilla E.030 2026 se deben actualizar/verificar las funciones, las acciones ortogonales, la torsión accidental y la acción vertical aplicable. La lectura del nombre de un caso no acredita que satisfaga esos requisitos.

El caso Modal es Eigen, máximo 12 modos, mínimo 1, fuente MsSrc1. La opción general de P-Delta es None. El campo StiffType del caso modal indica P-Delta, pero eso por sí solo no acredita que exista una configuración P-Delta activa.

## Combinaciones

| Nombre | Tipo | Definición efectiva |
|---|---|---|
| 0.9CM+SX | LinearAdditive | 0.9 × Dead + 0.9 × CM + 1 × SPX |
| 0.9CM+SY | LinearAdditive | 0.9 × Dead + 0.9 × CM + 1 × SPY |
| 1.25(CM+CV)+SX | LinearAdditive | 1.25 × Dead + 1.25 × CM + 1.25 × Live + 1.25 × CVT + 1 × SPX |
| 1.25(CM+CV)+SY | LinearAdditive | 1.25 × Dead + 1.25 × CM + 1.25 × Live + 1.25 × CVT + 1 × SPY |
| 1.4CM+1.7CV | LinearAdditive | 1.4 × Dead + 1.4 × CM + 1.7 × Live + 1.7 × CVT |
| CSERV | LinearAdditive | 1 × Dead + 1 × Live + 1 × CVT + 1 × CM |
| CSERVSX | LinearAdditive | 1 × Dead + 1 × Live + 1 × CVT + 1 × CM + 0.8 × SPX |
| CSERVSY | LinearAdditive | 1 × Dead + 1 × Live + 1 × CVT + 1 × CM + 0.8 × SPY |
| ENVOLVENTE | Envelope | 1 × 1.4CM+1.7CV + 1 × 1.25(CM+CV)+SX + 1 × 1.25(CM+CV)+SY + 1 × 0.9CM+SX + 1 × 0.9CM+SY |

Las combinaciones sísmicas de resistencia y servicio usan SPX/SPY. Ninguna combinación consultada utiliza los seis casos estáticos SISMOX/Y. Aunque varias combinaciones se llaman SX/SY, sus resultados siguen siendo espectrales.

Para el flujo planteado serían necesarias combinaciones de diseño estáticas explícitas. Si se opta por fuerzas por nivel derivadas del espectro, se requieren casos/patrones separados que apliquen esos vectores, preservando los estáticos normativos de referencia y justificando el procedimiento.

## Section Designer, diseño y resultados

Pier1 contiene un polígono de concreto y armado definido por grupos/contornos. El lector independiente del MCP no lo admite como sección de barras discretas; no se afirma que esté vacío de acero. No hay muros modelados ni asignaciones que comprobar.

El código interno de concreto de ETABS es ACI 318-14; el de acero es AISC 360-16. No hay resultados de diseño disponibles. La verificación E.060 de CAS es un procedimiento independiente.

La API informa Finished en los casos, pero la plantilla carece de elementos y está desbloqueada. Esa marca no constituye evidencia de un análisis válido de una edificación ni permite verificar derivas, esfuerzos o masa participante.

## Prioridad de preparación

1. Corregir la clasificación de CM y hacer consistentes el nombre y resistencia de CONC210 con la adopción del usuario.
2. Actualizar las definiciones sísmicas para la norma y parámetros del proyecto.
3. Preparar y seleccionar las combinaciones estáticas explícitas si se adopta ese flujo, con direcciones y excentricidades identificadas.
4. Revisar el uso de materiales de peso cero y el comportamiento Membrane según los elementos que se modelen.
5. Completar geometría, cargas, asignaciones de diafragma/piers/ejes y analizar el proyecto antes de verificar esfuerzos en CAS.

Los coeficientes, masas, alturas y número de modos se documentan como valores actuales de la plantilla, sin aprobar su aplicación a un proyecto concreto.

[Captura MCP de definiciones](inventario_mcp.json)
