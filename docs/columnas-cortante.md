# Cortante y estribos de columnas — RNE E.060

El diseño transversal se integra al flujo de columnas existente. Los resultados de
flexocompresión conservan su contrato. Al activar el cortante se guardan además
`cortante`, `resumen_cortante` y `resumen_diseno`; el dictamen general exige ambos
controles. Sin configuración transversal, los proyectos anteriores conservan su
alcance de estabilidad/flexocompresión; no se les atribuye una comprobación de corte.

## Comandos

```text
cas columna etabs-import 7 3 --cortante --bd auto --fraccion-viva 0.25
cas columna cortante iniciar cortante.json
cas columna diseno --cad columnas.json --cortante cortante.json --progreso
cas columna report
```

Los R y la fracción viva anteriores son ejemplos de entrada. No determinan el
sistema estructural de cortante. El asistente pide expresamente el sistema global
X/Y y permite asignar armado por grupos de columnas y pisos, sin editar JSON.

Para un proyecto ya importado, `cas columna cortante importar` actualiza V2/V3/T,
casos base y alturas libres desde el mismo modelo, sin volver a definir sus
propiedades. Rechaza otro archivo ETABS o un cambio en las referencias de ejes.
`columna etabs-import --cortante` obtiene esos datos durante la importación normal;
también se capturan automáticamente si el proyecto ya tiene cortante activado.

`columna cortante editar cortante.json` vuelve a abrir el asistente, conserva un
respaldo y activa los cambios. Para ediciones externas, ejecutar `columna cortante
usar cortante.json` o pasar `--cortante cortante.json` al diseño. El archivo activo
se guarda en `elements/col_cortante.json` y participa en la huella de resultados.
`columna cortante verificar` ejecuta el flujo vigente y muestra sus resultados.

## Datos y alcance

- Secciones rectangulares prismáticas de concreto de peso normal, confirmadas.
  Ag debe coincidir con h2×h3. Cuando existe CAD, se comprueban contorno, ausencia
  de huecos, alineación local, diámetros y espacio para el estribo/recubrimiento.
  No se sustituye una sección especial por un rectángulo equivalente.
- Los peraltes efectivos d2/d3 son adopciones explícitas para ambos sentidos de
  flexión. El asistente muestra 0,8h como propuesta editable que el usuario adopta;
  el motor nunca sustituye un peralte ausente por esa propuesta ni por h−recubrimiento.
- Se declaran recubrimiento libre al estribo, fyt, diámetro transversal, ramas
  efectivas paralelas a +2/+3 y separación máxima entre ramas hx. Sin CAD se
  requieren también los diámetros longitudinales mínimo y máximo.
- La altura libre proviene de coordenadas y offsets I/J de ETABS, o se adopta
  expresamente. No se confunde con la altura del piso ni con lu de esbeltez.
- El cortante isostático por cargas transversales gravitatorias se declara por
  plano como magnitud en tf. Cero corresponde a una adopción expresa de ausencia
  de esa componente; no se obtiene multiplicando el cortante total de ETABS.
- En modo `design` se calculan separaciones comunes a ambos planos con el
  diámetro y disposición de ramas declarados, en múltiplos inferiores del paso
  constructivo. Si el armado no permite una separación realizable, no se aprueba.
- En modo `verify` se declaran separaciones extremas/centrales, Lo y confirmación
  de anclaje, apoyo lateral de barras y ramas efectivas. Se verifica el armado
  adoptado; no se reemplaza silenciosamente por el requerido.

El alcance comprende resistencia a cortante y controles numéricos del estribado:
no sustituye el diseño de nudos, columna fuerte–viga débil, empalmes, anclajes ni
una revisión geométrica de ganchos y apoyo lateral en el plano de armado.

## Demanda, signos y ejes

Se importan V2/V3 en tf y T en tf·m. P conserva compresión negativa y las filas
originales mantienen combinación, estación, paso y procedencia. V2 se asocia a M3;
V3 se asocia a M2. La matriz nativa relaciona esos planos con X/Y globales. Si un
plano oblicuo proyecta sobre sistemas con reglas distintas, queda SIN VERIFICAR.

Los puntos nominales se llevan de la referencia CAD al origen/ejes ETABS mediante
la transformación inversa del mismo contrato empleado por flexocompresión.
`InteractionSurface.moment_component_range` obtiene la máxima componente M2/M3
de la malla recortada por el intervalo completo de P; considera máximos interiores,
ambos sentidos y los extremos del intervalo, sin generar nuevas fibras. Incluye
estados biaxiales: no subestima una sección asimétrica imponiendo momento ortogonal
nulo. Es una envolvente conservadora de la resistencia por plano, calculada mediante
operaciones vectorizadas. Las superficies se reutilizan entre columnas del mismo tipo.

- `muros` / `dual_I`: E.060 21.2.4 y 21.4.3. Se determina el cortante por Mn en
  los extremos. Si las definiciones y casos base son compatibles, se compara con
  las combinaciones cuya componente sísmica se amplifica por 2,5 y se usa el menor.
  Si (b) no puede reconstruirse, se utiliza íntegramente (a), una elección
  conservadora que satisface Vu≥min(a,b), sin inventar una reducción por (b).
- `porticos` / `dual_II`: 21.2.5 y 21.6.5.1; Mpr=1,25Mn. No se utiliza la
  reducción opcional por capacidad de vigas que concurren al nudo.
- `gravedad`: capítulo 11, por declaración del usuario sobre el alcance del
  elemento; no se deduce de la cantidad de sismo o del valor de R.

En todos los casos se conserva como mínimo el máximo cortante amplificado del
análisis. Se toma la menor Vc de las filas importadas: la envolvente conservadora
de Vu y Vc queda identificada con sus fuentes por separado, sin presentarlas como
una misma hipótesis física simultánea.

Las combinaciones de tipo LinearAdd se expanden con el contrato ya existente.
Se distingue sismo de gravedad/viento mediante los tipos CSI de casos/patrones,
no por sus nombres. Para Max/Min espectral se conserva la componente estática y
se escala solo el residual sísmico de cada componente; las combinaciones estáticas
deben reproducir la suma firmada de los casos antes de poder aplicar 2,5.

## Resistencia y detallado

Las ecuaciones se evalúan en MPa/mm/N y se convierten a las unidades públicas:
1 kgf/cm²=0,0980665 MPa; 1 tf=9806,65 N.

- φ=0,85 (9.3.2.3); Vn=Vc+Vs y φVn≥Vu (11.1).
- Compresión: Vc=0,17√f'c·(1+Nu/(14Ag))·bw·d, con Nu positivo en N,
  Ag en mm² y resultado N (11.3.1.2). Tracción axial: Vc=0 (11.3.1.3),
  opción conservadora. También puede adoptarse Vc=0 explícitamente.
- √f'c≤8,3 MPa^0,5 y fyt≤420 MPa para estos cálculos (11.1.2 y 11.5.2).
- Vs=Av·fyt·d/s; Vs acreditado≤0,66√f'c·bw·d (11.5.7.2 y 11.5.7.9).
- Mínimo Av/s=max(0,062√f'c,0,35)·bw/fyt, cuando aplica 11.5.6.
- Separación≤min(d/2,600 mm), reducida a la mitad cuando Vs supera
  0,33√f'c·bw·d (11.5.5); se compara el Vs requerido por la demanda, no el acero
  sobrante colocado. También se aplican los límites de 7.10.5.
- 21.4: diámetro mínimo, separación extrema, central y Lo de 21.4.5.
- 21.6: Ash/s≥max[0,3(Ag/Ach−1),0,09]·bc·f'c/fyt; separación, hx y Lo de
  21.6.4. Se exige la cuantía completa: no se adopta la excepción del núcleo
  resistente de 21.6.4.1(d). Ach se mide al exterior del estribo y bc a su eje.

Un armado con acero sobrante no aumenta Vs por encima del máximo acreditable.
Si Vu exige superar ese límite, la sección NO CUMPLE. Los datos ausentes no se
sustituyen por ceros ni generan una aprobación. Un incumplimiento comprobado
prevalece sobre controles que aún no pueden verificarse en el resultado conjunto.

Se comprueba 11.6.1(c) con T y P. Si la torsión es significativa, el diseño
independiente por cortante queda SIN VERIFICAR y requiere el diseño conjunto V–T;
el módulo no afirma haber realizado ese diseño adicional.

## Reporte y comprobación

La memoria Word/Markdown y la salida de terminal consumen exclusivamente resultados
persistidos. El Word mantiene hojas verticales, tablas justificadas, ecuaciones
editables y leyendas. Incluye casos gobernantes, Vc/Vs/φVn, estribos por piso y
dictamen conjunto. CSV/JSON y anexos conservan cada control, fuente y estado.
Cambiar el armado, la captura o los casos invalida el resultado previo.

Las pruebas automáticas usan superficies analíticas y dobles de ETABS; nunca
conectan modelos reales. Ejecutar `python scripts/verify.py`.

Referencia: [RNE E.060, DS N.° 010-2009-VIVIENDA](https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf).
