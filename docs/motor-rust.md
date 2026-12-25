# Motor numérico Rust

CAS conserva sus comandos, cálculos E.060 y formatos de reporte. La extensión
opcional `cas-fibers-native` acelera integración Whitney de las mismas fibras,
equilibrio axial, búsqueda angular completa de capacidad, consultas sobre la malla
PMM y sondas independientes de refinamiento. Opera con cm, kgf/cm², tf y tf·m;
P negativo es compresión, x corresponde a +2 e y a +3.

## Compilar e instalar

Requiere Rust estable con herramientas de enlace para Windows y el entorno Python
del proyecto. La distribución actual usa ABI estable para CPython 3.9 o posterior.

```powershell
.venv\Scripts\python.exe -m pip install "maturin>=1.9,<2"
.venv\Scripts\python.exe -B scripts/build_native.py
```

El script compila en modo `release` usando `Cargo.lock` e instala el wheel en el
mismo intérprete que lo ejecutó. Los ejecutables y wheels quedan en
`native/fibers/target/`, excluido de Git. No es necesario recompilar al cambiar
aceros, geometrías, materiales o demandas; se recompila al modificar el código Rust.

El motor se selecciona automáticamente al construir una sección o superficie.
Si la extensión no está instalada se utiliza Python. Una extensión incompatible
o un error numérico no se ocultan mediante una sustitución silenciosa. Para
comparaciones desde Python se dispone de `use_backend("python"|"rust"|"auto")`
en `axis.sections.backend`, o del argumento `backend` de `FiberSection` e
`InteractionSurface`. Las consultas numéricas se ejecutan sin acceder al intérprete;
los lotes de capacidades se distribuyen mediante Rayon y conservan su orden.

## Reutilización y progreso

Columnas guarda la caché en `proyecto/results/.surface-cache/`; muros, en
`directorio_de_resultados/.surface-cache/`. Cada entrada incorpora huella y checksum.
Se relee y valida el CAD antes de restaurar una superficie. Cambiar concreto,
barras, materiales, precisión, algoritmo o backend invalida la entrada anterior.
Una entrada corrupta se reconstruye; no se aceptan superficies sin convergencia.
La caché contiene capacidades y su convergencia, nunca una aprobación del elemento.

```text
cas columna diseno --progreso
cas columna diseno --cad columnas.json --progreso
cas columna report nombre
```

`--progreso` muestra etapas, segundos y comprobaciones completadas por stderr.
No reduce estaciones, combinaciones, controles de precisión ni cotas Max/Min.
Las consultas idénticas se evalúan una vez y cada fila conserva su procedencia.
El reporte sigue consumiendo exclusivamente el resultado final guardado.

## Verificación y medición

```powershell
.venv\Scripts\python.exe -B scripts/verify.py
.venv\Scripts\python.exe -B scripts/benchmark_fibers.py --output results/benchmark.json
.venv\Scripts\python.exe -B scripts/benchmark_fibers.py --snapshot ruta\proyecto --output results/benchmark.json
.venv\Scripts\python.exe -B scripts/validate_native_snapshot.py ruta\proyecto --output results/validacion.json
```

Las pruebas comparan ambos motores, signos, huecos, secciones cóncavas/asimétricas,
equilibrio, eje neutro, reducción φ y límites axiales. CI verifica el programa antes
y después de instalar Rust. El benchmark usa datos sintéticos y, opcionalmente,
una copia temporal de `elements/` de un proyecto guardado. Sus referencias CAD
deben apuntar a archivos existentes; no conecta, analiza ni modifica ETABS/AutoCAD.
Informa por separado generación inicial, reutilización en una segunda ejecución,
consultas por lotes y errores frente a Python. Los tiempos dependen del equipo y
de las entradas: no se extrapola la aceleración de una consulta al flujo completo.
El validador adicional compara todos los puntos de superficies previamente guardadas
y resuelve de manera independiente una muestra de sus ejes neutros y factores φ.
