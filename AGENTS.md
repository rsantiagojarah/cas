# CAS: reglas de arquitectura y desarrollo

Aplican a todo este repositorio. La especificación vigente está en
[`docs/architecture.md`](docs/architecture.md).

- Mantener un **monolito modular** Python: un programa, responsabilidades delimitadas.
- Aplicar SOLID, DRY y KISS. Crear abstracciones cuando exista una dependencia real;
  preferir funciones y contratos pequeños frente a jerarquías o capas innecesarias.
- Separar cálculos, casos de uso, presentación y adaptadores ETABS/CAD/archivos/Word.
- Los cálculos no importan CLI, COM, acceso a archivos ni generadores de reportes.
- El núcleo y el motor no dependen de módulos estructurales ni adaptadores externos.
- Comunicar funcionalidades mediante contratos públicos y datos explícitos. Los helpers
  privados se limitan a su funcionalidad; no importar detalles privados entre funcionalidades
  ni usar una fachada CLI como localizador de servicios.
- Registrar funciones opcionales mediante descriptores; cargar su implementación al
  ejecutarlas. Deshabilitar o retirar una función opcional no debe impedir usar las demás.
- Conservar los comandos y formatos públicos existentes, o proporcionar compatibilidad
  y documentar las migraciones. Cambios compartidos deben mantener contratos compatibles.
- Máximo **250 líneas físicas por archivo Python propio**, incluidos comentarios y blancos.
  Las excepciones solo se admiten por legibilidad o funcionamiento justificados en
  `docs/architecture-exceptions.json`: ruta exacta, máximo, motivo y alternativa descartada.
  No dividir arbitrariamente ni comprimir código para cumplir el límite.
- Máximo 150 caracteres por línea; usar nombres claros y archivos organizados por responsabilidad.
- Mantener una única fuente para cada cálculo, estado y configuración. Los reportes
  consumen resultados: no recalculan capacidades ni cambian el dictamen guardado.
- Preservar unidades, signos, ejes y procedencia de las demandas. No inventar datos ni
  aprobar controles sin información suficiente. Separar falla de falta de verificación.
- Añadir pruebas de comportamiento y contratos cuando cambie el funcionamiento.
- Ejecutar `python scripts/verify.py`: arquitectura, regresiones y aislamiento de funciones.
- Las pruebas automáticas no conectan, analizan, modifican, guardan ni cierran modelos
  reales de ETABS/AutoCAD. Usar simuladores y proyectos temporales; cualquier comprobación
  real requiere autorización y debe declarar su alcance.
- Conservar cambios ajenos. Mantener la implementación en una rama y respaldar el
  estado previo antes de reorganizaciones extensas. No hacer push sin una solicitud.
