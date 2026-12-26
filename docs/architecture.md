# Arquitectura de CAS

CAS es un monolito modular: conserva un proceso, un paquete y una interfaz de comandos.
Cada funcionalidad posee un contrato pequeño y puede cambiar internamente sin alterar
los contratos públicos de las demás. Los componentes compartidos requieren compatibilidad.

## Responsabilidades y dependencias

| Área | Responsabilidad | Dependencias permitidas |
|---|---|---|
| `core` | Contratos, errores, registro y servicios básicos de proyecto | Biblioteca estándar y su propia área |
| `engine` | Ejecución de operaciones registradas | `core` |
| `muros`, `columnas`, cálculo sísmico | Reglas y cálculos estructurales | Contratos y cálculo compartido; sin CLI/COM/archivos |
| `application` | Casos de uso y coordinación | Contratos, cálculos y adaptadores mediante puertos explícitos |
| `data` y adaptadores | Entrada/salida de ETABS, CAD y archivos | Contratos; implementación externa encapsulada |
| `reportes` y presentación sísmica | Generar texto, figuras y documentos | Resultados ya calculados y utilidades de presentación |
| `cli` | Parsear comandos y presentar respuestas | Casos de uso, contratos y composición |

El paquete sísmico conserva coordinadores históricos (`flujo_sismo*`, `etapa3_analisis`,
`etapa4_validacion*`, `irregularidades_etabs`, `sistema_estructural`) y persistencia.
Se distinguen de las tablas y funciones de cálculo puro. El control impide que estas
últimas, los cálculos de muros/columnas y los auxiliares `*_calculos` importen adaptadores
o ejecuten operaciones habituales de archivos. Los paquetes exportan sus APIs con carga diferida.

Las fachadas históricas conservan imports públicos cuando se mueve una implementación.
No deben convertirse en dependencias de retorno para los nuevos módulos. Los ciclos
internos que correspondan a compatibilidad deben documentarse y reducirse, no ampliarse.
Los helpers privados pueden compartirse entre archivos internos de una misma funcionalidad;
las fronteras entre funcionalidades usan nombres públicos y contratos explícitos.

## Funciones opcionales

El catálogo describe nombre, comandos y operaciones mediante rutas de importación.
Leer el catálogo o iniciar CAS no importa implementaciones estructurales ni sus
dependencias de Word, gráficas o COM. Cada comando carga únicamente lo necesario.

`CAS_DISABLED_FEATURES` permite deshabilitar funciones por nombre, separadas por coma.
Un comando deshabilitado o una implementación retirada produce un error específico;
los comandos esenciales y las demás funciones siguen disponibles. Los errores de
cálculo se conservan como tales y no se ocultan como una función ausente.

El módulo de operaciones conserva el decorador `register(scope, operation)` y el motor
`run(scope, operation, data)`. Las claves duplicadas se rechazan; no se reemplaza un
cálculo silenciosamente. Los descriptores y los contratos no importan implementaciones.
El comando `cas modules` muestra el inventario y los errores de descriptores. Deshabilitar
una función no borra sus datos. Las dependencias declaradas mediante `requires` se
comprueban de forma transitiva; una dependencia ausente o deshabilitada impide ejecutar
la función que la necesita, con un mensaje concreto.

Para añadir una funcionalidad: crear su implementación y un archivo `*_feature.py`
en `axis/features/` con un `FeatureSpec` que declare comandos y operaciones como
`axis.modulo:funcion`. No editar el núcleo ni importar la implementación desde el descriptor.
Al retirarla, retirar también su descriptor y conservar los componentes compartidos.
Para cambiarla, conservar o migrar explícitamente sus contratos y ejecutar la verificación.

## SOLID, DRY y KISS

- Una responsabilidad principal por archivo; separar cuando cambia por una razón distinta.
- Añadir funcionalidades mediante composición y registro, conservando el núcleo estable.
- Sustituir adaptadores mediante contratos comprobables con simuladores.
- Contratos pequeños; evitar interfaces generales con métodos que un consumidor no usa.
- Compartir datos y reglas estables, sin depender de una fachada CLI ni de detalles COM.
- Una sola implementación para cada cálculo o criterio; reutilizar antes de duplicar.
- Resolver el problema actual con la estructura más sencilla que permita probarlo y extenderlo.

## Tamaño y excepciones

El máximo es de 250 líneas físicas por archivo propio. Las tablas normativas, plantillas
o una unidad de comportamiento inseparable pueden justificar una excepción concreta;
el límite no se amplía por comodidad ni por acumulación de funciones distintas.

Toda excepción debe declarar ruta, máximo, motivo y alternativa evaluada en
`architecture-exceptions.json`. El verificador rechaza excepciones innecesarias,
rutas inexistentes, límites excedidos y archivos nuevos que incumplen las reglas.

## Verificación y evolución

La verificación automática comprueba tamaños, sintaxis, límites de dependencias,
ciclos, contratos de carga y operación con funciones opcionales deshabilitadas o ausentes.
Las regresiones usan proyectos temporales y exportaciones simuladas, sin modelos reales.

Ejecutar `python scripts/verify.py` con las dependencias de desarrollo instaladas:
`python -m pip install -e ".[test]"`. El control cubre `axis/`, `tests/`, `scripts/`
y `main.py`. Los imports COM están bloqueados durante las regresiones.

La implementación se reorganiza por responsabilidades conservando comandos y resultados.
Los cálculos independientes de ETABS, las demandas originales y los estados de cada
control permiten comparar antes/después de cada migración.

El flujo CAD, fibras, procesamiento masivo y Word se ejecuta con `cas muros`.
El descriptor opcional conserva el identificador interno `placas` y el alias `cas placas`
para compatibilidad; véase [flujo-placas.md](flujo-placas.md). `sections` contiene cálculo
puro, `data/cad_*` y `plate_forces` son adaptadores, `application/plate_*` coordina,
`muros/plate_*` verifica y `reportes/plate_*` presenta resultados persistidos.

Las secciones CAD de muros y columnas comparten el constructor público
`application/section_surfaces.py`, el lector `data/cad_sections.py` y el motor `sections/`.
`plate_sections.py` mantiene su API histórica. La precisión por consulta se verifica en
`sections/precision.py`; cada funcionalidad presenta sus controles con su contrato propio.
Los asistentes reutilizan `cli/setup_prompts.py`, `cli/section_setup.py` y `data/config_store.py`.
El flujo de columnas conserva `columna diseno` y `columna report`; su nueva entrada CAD
se documenta en [columnas-cad-fibras.md](columnas-cad-fibras.md).

La captura de propiedades de columnas reside en `data/column_property_reader.py` y
`column_property_factors.py`; usa la misma sesión y unidades de la captura de fuerzas.
`application/column_properties.py` coordina su completitud y adopciones manuales.
Los cálculos consumen k/lu por eje mediante el contrato de `columnas/validation.py`,
con compatibilidad para las entradas comunes anteriores y sin dependencias COM.

`column_bd_capture.py` encapsula combinaciones y casos base de ETABS para Bd.
La expansión firmada y las reglas están en `columnas/load_combinations.py` y
`columnas/sustained.py`. La magnificación por demanda reutiliza las funciones únicas
de `columnas/magnification.py`, manteniendo el contrato de magnificación histórica.
`col_bd.json` y `col_casos_bd.csv` forman parte de la instantánea y de su huella;
el reporte presenta Bd y contribuciones guardadas, sin reconstruir fuerzas ni EI.

## Acelerador numérico opcional

El programa sigue siendo un monolito modular coordinado por Python. `native/fibers/`
contiene una extensión Rust de cálculo puro, cargada de forma diferida mediante
`sections/backend.py`. No conecta COM, accede a archivos ni genera reportes. Comparte
los contratos numéricos, unidades, signos y ejes de `sections` e `interaction`.
La implementación Python se conserva como referencia comprobable y alternativa
cuando no está instalada la extensión. Las reglas E.060 no varían por backend;
su equivalencia se verifica con casos independientes y comparaciones entre motores.

El diseño transversal de columnas reside en `columnas/shear*`: contratos, geometría,
demanda, resistencia y detallado son cálculos puros. Reutiliza los contratos de ejes,
combinaciones y la superficie nominal. `data/column_shear_capture.py` captura V2/V3/T,
casos y luces libres; `application/column_shear.py` activa/publica esas entradas.
`column_design.py` coordina su ejecución opcional junto con flexocompresión y guarda
el dictamen conjunto. La presentación consume esas tablas sin calcular resistencias.
Véase [columnas-cortante.md](columnas-cortante.md).

`data/section_cache.py` persiste superficies verificadas. El caso de uso relee CAD
antes de consultar la caché y la huella incluye geometría, barras, materiales,
precisión, versión del algoritmo y backend. No se reutilizan dictámenes estructurales.
Los resultados y reportes públicos mantienen sus formatos. Véase [motor-rust.md](motor-rust.md).

La generación `sismo 2026 estaticos generar` reutiliza el control puro de cortante mínimo.
`sismico/estaticos_calculos.py` y `estaticos_combinaciones.py` calculan el patrón adoptado;
`application/seismic_statics.py` coordina captura, persistencia, aplicación y análisis explícitos.
Los adaptadores `data/seismic_*` preservan procedencia, unidades, definiciones ajenas y
selecciones CSI. `reportes/seismic_statics.py` presenta únicamente resultados calculados.
El comando se carga mediante el descriptor sísmico existente; véase [sismo-estaticos-2026.md](sismo-estaticos-2026.md).
