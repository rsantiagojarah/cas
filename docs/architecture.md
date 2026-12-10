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
