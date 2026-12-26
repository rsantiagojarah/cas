# Patrones estáticos derivados del espectro

`cas sismo 2026 estaticos generar` implementa la opción 1: un patrón estático adoptado
que reproduce una envolvente de cortantes espectrales por piso, ajustada al mínimo basal.
No recupera las fuerzas de inercia simultáneas ni acredita equivalencia de los esfuerzos
internos con el análisis modal. Su adopción para diseño requiere evaluar su representatividad.

## Procedimiento

1. Analizar y guardar el modelo real en ETABS. Se requieren resultados terminados de
   `SPX`, `SPY`, `SISMOX` y `SISMOY`. SPX/SPY deben contener, respectivamente, una sola
   componente global U1/U2, sin giro ni excentricidad accidental incluida en el caso.
2. Ejecutar el análisis sísmico CAS en X y en Y con los parámetros del proyecto:
   `cas sismo 2026 X Z U perfil R Ia Ip Material` y el equivalente para Y.
   Los nuevos registros guardan la identidad del modelo y el control numérico de cortante mínimo.
   Los registros anteriores siguen siendo consultables; para este comando deben repetirse,
   porque carecen de procedencia y datos numéricos suficientes.
3. Revisar la propuesta: `cas sismo 2026 estaticos generar`.
4. Para escribirla en el mismo modelo, con respaldo previo:

   ```text
   cas sismo 2026 estaticos generar --aplicar --aceptar-tablas-pendientes
   ```

5. Para escribir, analizar y contrastar los cortantes obtenidos:

   ```text
   cas sismo 2026 estaticos generar --aplicar --aceptar-tablas-pendientes --analizar
   ```

La API `ApplyEditedTables` de CSI aplica toda la cola tabular pendiente, incluidas
ediciones previas del usuario. La opción explícita reconoce este alcance. CAS no cancela
ediciones ajenas ni presenta una importación parcial como una transacción exitosa.
Desbloquear invalida los resultados previos: sin `--analizar`, el estado final es
`APLICADO_SIN_ANALIZAR` y debe analizarse el modelo antes de diseñar elementos.

## Cálculo y referencia

Los pisos se ordenan por elevación física y se toman los resultados Bottom. Para cada dirección:

\[
V_{\mathrm{obj}}=\max(V_{\mathrm{din,base}},V_{\min}),\qquad
\gamma=V_{\mathrm{obj}}/V_{\mathrm{din,base}},\qquad
F_i=\gamma(V_i-V_{i+1}),\quad V_{n+1}=0.
\]

El control de mínimo reutiliza `sismico/cortante_minima.py`: 0,80 de la referencia
estática en estructuras regulares y 0,90 en irregulares, con el redondeo contractual
existente de dos decimales en tf. Se captura de nuevo la respuesta actual de ETABS;
no se reutiliza como multiplicador el factor de una corrida anterior. El ajuste nunca reduce
el cortante dinámico capturado. Si el usuario ya lo escaló en ETABS, no se escala dos veces.

Una envolvente no monótona produce diferencias negativas. El comando la rechaza;
no toma valores absolutos de esas diferencias ni inventa una redistribución.
La falta de pisos, resultados, mínimo o correspondencia con el modelo detiene el flujo.

## Ejes, torsión y combinaciones

Las fuerzas se aplican en ejes globales y en el centro de masa del diafragma de cada piso.
Por defecto se crean seis patrones User Loads y seis casos estáticos lineales:

| Nombres | Acción |
|---|---|
| `CAS_ES_X_E0`, `CAS_ES_Y_E0` | Fuerza principal en el centro de masa |
| `CAS_ES_X_EP`, `CAS_ES_X_EM` | Fuerza X con excentricidad ±Y |
| `CAS_ES_Y_EP`, `CAS_ES_Y_EM` | Fuerza Y con excentricidad ±X |

El valor inicial es 0,05 de la dimensión perpendicular en planta, calculada con las
coordenadas de los puntos del piso. Se escribe explícitamente Mz = r × F: una
excentricidad +Y con Fx positivo produce Mz negativo; +X con Fy positivo produce
Mz positivo. La excentricidad adicional automática de la tabla se fija en cero.
Cada patrón contiene un solo conjunto de cargas; los sentidos sísmicos opuestos se
generan con factores firmados en las combinaciones, conservando los factores gravitacionales.

Se crean combinaciones `CAS_ES_C…` para cada combinación lineal directa original con
SPX o SPY. Se consideran ambos signos y el factor ortogonal adoptado, inicialmente 0,30.
`plan.json` relaciona cada combinación nueva con su combinación original y sus miembros.
Una combinación fuente que ya incluya ambos espectros no recibe otra combinación
ortogonal silenciosamente: se rechaza esa entrada ambigua.

Las combinaciones originales, los casos espectrales y los estáticos normativos permanecen.
Al importar para el diseño de columnas o muros, seleccione las nuevas combinaciones
estáticas mediante las opciones habituales del módulo de diseño.

## Opciones y alcance

`--analisis-x <id>` y `--analisis-y <id>` eligen registros explícitos; por defecto se toma
el más reciente de cada sentido y se comprueba su procedencia. `--excentricidad <valor>`
y `--ortogonal <valor>` registran las adopciones explícitas. Cero omite, respectivamente,
las variantes de excentricidad o la componente ortogonal; no acredita por sí solo que
esa omisión sea reglamentaria. La ayuda está en `cas sismo 2026 estaticos help`.

Si SPX/SPY mezclan varias componentes, use casos auxiliares puros que conserven función,
factor, caso modal, amortiguamiento y combinación modal originales. Selecciónelos con
`--espectro-x CAS_RS_X --espectro-y CAS_RS_Y`. Las referencias originales SPX/SPY se
mantienen para identificar las combinaciones a duplicar. El flujo genera patrones
horizontales X/Y; no convierte la componente vertical en un patrón estático ni permite
considerar que las combinaciones nuevas sustituyen por sí solas todas las acciones 3D.

Esta primera implementación admite un único diafragma rígido por piso. Varios diafragmas,
pisos sin resultados, componentes espectrales mezcladas y esquemas CSI no reconocidos
se rechazan antes de modificar el modelo. No se reparte arbitrariamente la carga.

Los resultados se publican bajo `results/sismo_estaticos_2026/<fecha>/`: `plan.json`,
`resultado.json`, `resumen.md` y, al aplicar, propuesta de importación, registro CSI y respaldo EDB.
`propiedad.json` identifica las definiciones generadas y permite repeticiones sin duplicarlas.
Un nombre ajeno o una modificación manual de las definiciones propias detiene la escritura.
La identidad del modelo y las unidades se contrastan durante el proceso.

En ETABS 19 el adaptador lee las claves del esquema y escribe sus etiquetas de importación.
`NumberSets` se envía solamente en la primera fila de cada patrón: repetirlo reinicia el
conjunto y elimina las cargas anteriores. La lectura comprueba todos los pisos y expande
las cabeceras heredadas. Las coordenadas X/Y que CSI omite al aplicar en el centro de masa
se conservan como campos no aplicables. Los patrones nuevos se crean por API, con peso
propio cero; no se reimportan las definiciones de los patrones ajenos.

El análisis sísmico mediante `EtabsSource` selecciona el piso basal por elevación física,
sin depender de que se llame `Story1`. Los helpers históricos mantienen su parámetro
`story_name`, y los registros nuevos identifican el piso efectivamente utilizado.

Las pruebas automáticas emplean una sesión CSI simulada y proyectos temporales, sin COM.
La conexión con una sesión real y su esquema concreto requieren una comprobación independiente.

## Estado de la revisión del 25/12/2026

La prueba real autorizada terminó como `ANALIZADO_Y_CONTRASTADO`, con seis casos
estáticos, 216 combinaciones y un cortante objetivo de 62,76 tf en ambas direcciones.
La repetición se comprobó sin duplicados. La suite terminó con 658 pruebas aprobadas.
Esta evidencia verifica el flujo probado; no acredita el diseño integral de la edificación.

Quedan por resolver los aspectos discutidos después de esa prueba:

- Reducir la expansión de combinaciones en ETABS y evaluar su composición dentro de CAS.
- El ancho actual usa máximos y mínimos globales de todos los nudos del piso, sin
  comprobar su pertenencia al diafragma. No está generalizado para cualquier planta.
- Evaluar el uso de la excentricidad propia de ETABS, conservando la correspondencia
  de los esfuerzos de cada variante. Actualmente se ingresan Mz explícitos y razón adicional cero.

Estos cambios de simplificación y generalización todavía no están implementados.

## Referencias

- [CSI: User Seismic Loads on Diaphragms](https://docs.csiamerica.com/help-files/etabs/Menus/Define/Load_Patterns/User_Seismic_Wind_Loads_on_Diaphragms.htm).
- [E.030 2026, artículos 43 y 44, transcripción de consulta](https://www.construccionyvivienda.com/norma-tecnica-e-030-diseno-sismorresistente/).
