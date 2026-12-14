"""Ayuda pública del flujo de columnas, incluidas las migraciones de argumentos ambiguos."""
COLUMN_HELP = """DISEÑO DE COLUMNAS DE CONCRETO ARMADO (E.060)
Flujo: importar -> propiedades -> ejes/asignaciones -> diseñar -> reporte.

CAD Y FIBRAS (mismo motor y convención que muros):
  cas columna iniciar columnas.json [--asistente|--plantilla]
  cas columna editar columnas.json [--asistente]
  cas columna superficies columnas.json
  cas columna diseno --cad columnas.json [--station0]
  Una sección por tipo, varios tipos en un CAD; +2 derecha y +3 arriba en el corte horizontal.
  Capas CAS_CONCRETE_<tipo>, CAS_HOLES_<tipo>, CAS_BARS_<tipo> y CAS_WEB_BARS_<tipo>.
  Concrete/huecos: polilíneas cerradas; barras: círculos con diámetro real.
  superficies genera nominal/diseño y asigna los tipos declarados, con ejes pendientes hasta confirmarlos.
  diseno relee el CAD activo, regenera lo que cambió y verifica esfuerzos en la misma referencia.
  Los nombres generados son COL_<tipo>; diagrama plot COL_C1 ultimo muestra la superficie.

CORTANTE Y ESTRIBOS:
  cas columna etabs-import [R_X R_Y] --cortante [--bd auto --fraccion-viva 0..1]
  cas columna cortante importar                 Actualiza V2/V3/T, casos y luces libres del mismo modelo.
  cas columna cortante iniciar cortante.json    Asistente: sistemas X/Y, grupos, d, recubrimiento y estribos.
  cas columna cortante editar cortante.json
  cas columna cortante usar cortante.json
  cas columna diseno --cortante cortante.json    Flexocompresión y cortante integrados; también relee el CAD activo.
  cas columna cortante verificar                Ejecuta el flujo y presenta el resultado transversal.
  El asistente diseña separaciones con diámetro/ramas declarados o verifica un armado adoptado.
  V2–M3 y V3–M2 en ejes ETABS; sistemas explícitos, sin deducirlos de R.
  21.4.3 para muros/dual I; 21.6.5.1 para pórticos/dual II; gravedad: capítulo 11.
  Comprueba Vc, Vs, φVn, acero mínimo, límites, separación, diámetro, Lo y cuantía de confinamiento.
  La geometría transversal automática se limita a rectángulos prismáticos confirmados.
  d2/d3, ramas/hx, recubrimiento, fyt y cortante isostático gravitatorio son adopciones explícitas.
  La altura libre usa coordenadas y offsets ETABS; no se sustituye por lu ni por la altura del piso.
  Torsión significativa exige diseño conjunto V–T y queda SIN VERIFICAR en este procedimiento.
  El reporte Word conserva el formato e incorpora desarrollo gobernante, estribos y resultado conjunto.

ATAJOS:
  cas columna etabs-import [R_X R_Y] [--combinaciones U1,U2] [--bd auto|valor] [--fraccion-viva 0..1]
  cas columna diseno [--station0] [--progreso]
  --progreso muestra etapas, tiempos y registros comprobados por stderr, sin cambiar el reporte.
  Rust se usa automáticamente si está instalado; las superficies sin cambios se reutilizan entre ejecuciones.
  cas columna etabs-diseno [R_X R_Y] [diagrama_default] [--combinaciones U1,U2] [--cad columnas.json]
      [--bd auto|valor] [--fraccion-viva 0..1] [--fraccion-caso CASO=fraccion,OTRO=fraccion]
  cas columna report [nombre] [--compacto|--completo]
  Predeterminado: Word compacto con nueve pasos, matriz, casos críticos y anexo íntegro CSV/JSON/ZIP.
  --completo conserva la presentación exhaustiva anterior; los cálculos y el dictamen guardado no cambian.

PREPARACIÓN:
  etabs-import lee Ag, I22/I33, fc, Ec y fy efectivos; k2/k3 y lu2/lu3 desde factores nativos por dirección.
  Los factores Automático=0, tablas ausentes o materiales no accesibles permanecen SIN VERIFICAR.
  lu2/lu3 = razón no arriostrada Minor/Major por longitud del objeto; no se usa la altura de piso como sustituto.
  Bd automático lee casos/factores y suma componentes firmadas por columna, piso, estación y combinación.
  Declare --fraccion-viva 0..1 al ejecutar: se guarda como criterio; no se impone 0%, 25% ni Bd=0.6.
  Dead/SuperDead=100% sostenido; Quake/Wind/espectro=0%; casos desconocidos requieren --fraccion-caso.
  Casos mixtos, condiciones iniciales, combinaciones no lineales o fuentes ausentes quedan pendientes.
  --fraccion-caso CASO=0.8,OTRO=0 permite una hipótesis explícita de duración para casos estáticos completos.
  --bd auto restablece cálculo automático; --bd valor adopta un escalar y conserva la compatibilidad anterior.
  Los overrides manuales por columna se conservan al reimportar el mismo modelo, salvo --bd auto.
  Bd alimenta EI y delta de la misma demanda; Max/Min usa una cota común de magnificación de la misma combinación.
  El reporte conserva las tablas y añade desarrollo/desglose de Bd desde resultados guardados.
  cas columna props <UN> --actualizar --bd <valor> [--k2 ... --k3 ... --lu2 ... --lu3 ...]
  cas columna props-bulk <UN...|--todas> --actualizar --bd <valor>
  --actualizar modifica solo los campos indicados, conserva Ec importado y permite completar datos pendientes.
  --h2 <cm> --h3 <cm> indican dimensiones paralelas a +2/+3 para el momento mínimo E.060 10.12.3.2.
  Se leen del CAD en ejes ETABS o de GetRectangle; no se deducen suponiendo una sección rectangular.
  El cálculo conserva signos y verifica ambos sentidos si el momento es cero; esbeltez >100: NO CUMPLE.
  cas columna props <UN> --k2 <k2> --k3 <k3> --lu2 <cm> --lu3 <cm> --ix <I22> --iy <I33> --ag <Ag> --bd <Bd>
  cas columna props <UN> --dos-inercias <k> <lu> <Ix> <Iy> <Ag> <Bd> [fc fy]
  cas columna props <UN> --una-inercia <k> <lu> <I> <Ag> <Bd> [fc fy]
  cas columna props <UN> --k <k> --lu <lu> --ix <I22> --iy <I33> --ag <Ag> --bd <Bd> [--fc <fc> --fy <fy>]
  --story <piso> permite declarar el piso; también se conserva Story UN ... para UN no numéricos.
  Ix=I22, Iy=I33 en ejes locales de la columna; k y Bd adimensionales; lu en cm,
  inercias en cm4, Ag en cm2 y materiales en kgf/cm2. Ec se lee del modelo; en altas manuales, Ec=15000*sqrt(fc).
  --ec permite declarar Ec manual; k/lu comunes siguen siendo compatibles con entradas anteriores.
  Sin modo explícito se conservan cinco valores (una I) u ocho (dos I y materiales).
  Seis o siete valores son ambiguos: indique --una-inercia o --dos-inercias.
  cas columna props-bulk <UN1 UN2 ...> -- --dos-inercias <k lu Ix Iy Ag Bd> [fc fy]
  cas columna props-bulk --todas|--faltantes --dos-inercias <k lu Ix Iy Ag Bd> [fc fy]
  cas columna props-list
  cas columna props-remove <UN>

  cas columna esfuerzos <Story> <UN> <Station> <OC> <ST> <P> <M2> <M3>
  cas columna esfuerzos-list [UN]
  P en tf, M2/M3 en tf m y Station en m; ST=Max/Min o '-'.
  cas columna story-forces <Story> <OC> <P> <VX> <VY>
  cas columna drifts <Story> <OC> <Drift>
  cas columna alturas <Story> <Height_m>
  cas columna factor-r <R_X> <R_Y>

REFERENCIAS Y DIAGRAMAS:
  La importación lee los ejes nativos; nunca supone M3 paralelo a X global.
  Para datos manuales: cas columna ejes <UN|--todas> <angulo_global_de_+2>
  Este comando declara columna vertical con +1 hacia arriba; ángulo antihorario desde X.
  cas diagrama add <nombre> <nominal|ultimo> [archivo]
  cas diagrama list
  cas diagrama plot <nombre> [nominal|ultimo] [combinaciones.csv]
  cas columna asignar <UN> <Nominal> [Ultimo] [EJES giro d2_m d3_m]
  cas columna asignar-bulk <UN...> -- <Nominal> [Ultimo] [EJES giro d2_m d3_m]
  cas columna asignar-bulk --todas|--faltantes <Nominal> [Ultimo] [EJES giro d2_m d3_m]
  EJES confirma giro y origen del diagrama respecto al elemento. Use 0 0 0 solo si coinciden.
  Sin EJES la asignación queda pendiente. No se sustituye un diagrama por el primero.
  cas columna diagrama [nombre] [--diag]

FASES:
  cas columna q                 Paso 1: estabilidad global
  cas columna esbeltez          Paso 2: momentos extremos
  cas columna segundo-orden     Paso 3: esbeltez local y estabilidad global
  cas columna cm                Paso 4: factor Cm
  cas columna delta             Paso 5: delta_ns=Cm/[1-Pu/(0.75Pc)]
  cas columna esfuerzos-fin     Paso 6: demandas de todas las estaciones importadas
  cas columna mn                Paso 7: capacidades nominales en extremos
  cas columna estados           Paso 8: estados de resistencias; no son demandas
  cas columna verificacion      Paso 9: P-M de cada estación/combinación
  cas columna resumen           Resumen completo y pendientes
  Los pasos recalculan sus dependencias desde las entradas actuales, sin leer CSV derivados antiguos.
  --station0 conserva un alcance parcial y no aprueba la columna completa.
  Max/Min completos generan cotas rectangulares de diseño, sin afirmar simultaneidad física.
  Un pórtico con traslación o un denominador inválido requiere un análisis apropiado:
  permanece SIN VERIFICAR; nunca se fuerza delta=1.
  report presenta el diseño guardado, sin recalcular. Cambios de entradas requieren nuevo diseno.
"""
