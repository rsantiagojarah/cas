"""Help catalog: responsabilidad extraída del módulo help_text."""

from __future__ import annotations
from axis.cli.columnas_help import COLUMN_HELP

HELP_MAP = {
    "muros": (
        "cas muros iniciar|editar|predimensionar|verificar|reporte|ejemplo\n"
        "  Flujo CAD, fibras, verificaciones por pisos y Word. Detalle: cas muros help."
    ),
    "placas": "Alias compatible de cas muros. Consulte cas muros help.",
    "new": "cas new <project>\n  Crear y activar un nuevo proyecto.",
    "use": "cas use <project>\n  Activar un proyecto existente.",
    "sessions": "cas sessions ls\n  Listar todos los proyectos (sesiones disponibles).",
    "resume": "cas resume [project]\n  Reanudar sesión. Sin args: muestra la actual. Con proyecto: la activa.",
    "tree": "cas tree\n  Mostrar estructura del proyecto actual.",
    "info": "cas info\n  Información del proyecto activo.",
    "modules": "cas modules\n  Ver funcionalidades disponibles, deshabilitadas y errores de sus descriptores.",
    "add": "cas add viga <nombre> <fc> <fy> <b> <h> <rec> <Mu> [Vu]\n  Añadir una viga al proyecto activo.",
    "list": "cas list vigas\n  Ver todas las vigas (datos de entrada).",
    "edit": (
        "cas edit viga <i> <param> <valor>  - Editar un parámetro\n"
        "cas edit viga <i> <nombre> <fc> <fy> <b> <h> <rec> <Mu> [Vu]  - Editar toda la viga\n"
        "cas edit columna <param> <valor> [i1 i2 ...]  - Editar columna en varias vigas"
    ),
    "delete": "cas delete viga <i> [i2 i3 ...]\n  Eliminar viga(s) por índice.",
    "flexion": "cas flexion viga [viga|índice] | cas flexion losa\n  Diseño por flexión; opcional filtrar por viga (nombre o índice).",
    "losa": (
        "cas losa define [nombre] <fc> <fy> <b> <h> <rec>\n"
        "  Definir una losa (varias si les pone nombre; fc/fy kg/cm², b/h/rec cm).\n"
        "cas losa list\n"
        "  Listar losas definidas.\n"
        "cas losa delete <nombre|índice>\n"
        "  Borrar una losa (y sus momentos).\n"
        "cas losa momento add [nombre_losa] <nombre> <Mu>\n"
        "  Añadir momento a la losa.\n"
        "cas losa momento list [nombre_losa] | delete <i>\n"
        "  Listar momentos (opcional por losa) o eliminar uno por índice.\n"
        "cas losa cortante add [nombre_losa] <nombre> <Vu>  |  list [losa]  |  delete <i>\n"
        "  Añadir/listar/eliminar cortantes por losa (Vu en Tn). Luego: cas cortante losa."
    ),
    "viga": (
        "cas viga define [nombre] <fc> <fy> <b> <h> <rec>\n"
        "  Definir una viga (varias si les pone nombre; fc/fy kg/cm², b/h/rec cm).\n"
        "cas viga list\n"
        "  Listar vigas definidas.\n"
        "cas viga delete <nombre|índice>\n"
        "  Borrar una viga (y sus momentos/cortantes).\n"
        "cas viga momento add [nombre_viga|índice] <nombre> <Mu>\n"
        "  Añadir momento a la viga (índice = número de fila en cas viga list).\n"
        "cas viga momento list [nombre_viga] | delete <nº fila> | delete <viga> <nombre>\n"
        "  Listar momentos; eliminar por nº de fila (igual que en 'cas flexion viga') o por viga + nombre.\n"
        "cas viga cortante add [viga|i] <nombre> <Vu>  |  Vu1 Vu2...  |  T S M Vu...  |  list  |  delete <nº fila> | <viga> <nombre>\n"
        "  Igual que momento: solo Vu (V1,V2...), estructura T×S×M, o nombre+Vu. Delete por fila (cas cortante viga) o viga+nombre."
    ),
    "results": "cas results flexion [viga|losa] | cas results cortante\n  Ver resultados en tabla.",
    "cortante": (
        "cas cortante calc <Vu> <b> <h> <fc> <fy> [rec]\n"
        "  Diseño a cortante directo (vigas y columnas, E.060; rec default 4 cm).\n"
        "cas cortante viga [viga|i] | cas cortante losa\n"
        "  Cortante por proyecto: vigas (estribos) o losas (Vu vs phi*Vc)."
    ),
    "lambda": (
        "Factor λΔ deflexión diferida (E.060): λΔ = ξ/(1+50·ρ'), ρ'=As'/(b·d).\n"
        "  cas lambda <b> <d> <As'> <xi>  Cálculo directo (b,d cm; As' cm²).\n"
        "  cas lambda <elemento> <xi>  Usa b,d y As' de la sección centro (o apoyo si voladizo).\n"
        "  xi: 3meses|6meses|12meses|5anos (o 1.0, 1.2, 1.4, 2.0)."
    ),
    "inercia": (
        "Ie ponderado E.060 (deflexiones):\n"
        "  cas inercia define <nombre> <caso> <b> <h> <d> <d'> <fc>\n"
        "  cas inercia seccion add <elemento> <seccion> <As> <As'> <Ma>\n"
        "  As = acero en TRACCION, As' = acero en COMPRESION (para esa sección).\n"
        "  Apoyos: tracción arriba -> As=arriba, As'=abajo. Centro: tracción abajo -> As=abajo, As'=arriba.\n"
        "  cas inercia seccion list [elemento] | delete <i> | list | delete <nombre> | calcular [nombre]\n"
        "Verificación rápida: cas inercia fisurada <b> <d> <d'> <As> <As'> <n> [Ma Mcr Ig_m4]"
    ),
    "muro": (
        "cas muro nucleo <nombre_muro> <L> <fy> <nivel> <hm> <Mu> [phi]\n"
        "  Predimensionamiento de acero en núcleos de muros (ingreso manual).\n"
        "cas muro etabs <nombre_muro> <L> <fy> <pier_name> [phi]\n"
        "  Predimensiona leyendo M3 desde ETABS (Pier Forces).\n"
        "cas muro list          Lista muros predimensionados.\n"
        "cas muro delete <nm>   Elimina resultados predimensionamiento.\n"
        "\n"
        "DISEÑO COMPLETO RNE E.060:\n"
        "cas muro add <nombre> <hm> <lm> <t> <fc> <fy> <fyt> <Pu> <Vu> <Mu> [delta_u] [c] [Mn]\n"
        "  Agrega/actualiza datos de muro (hm/lm/t:cm, fc/fy/fyt:kg/cm²,\n"
        "  Pu:Tn, Vu:Tn, Mu:Tn-m, delta_u:cm, c:cm, Mn:Tn-m).\n"
        "cas muro data          Lista muros almacenados para diseño.\n"
        "cas muro remove <nm>   Elimina un muro de datos.\n"
        "cas muro diseno [nombre] [DEFORMACION|ESFUERZO] [R]\n"
        "  Ejecuta diseño completo: espesor, flexión, agrietamiento, corte,\n"
        "  elementos de borde (método auto o manual). R = factor de ductilidad E.030\n"
        "  para amplificación por capacidad min(Mn/Mua,R); default 6.\n"
        "cas muro results [nm]          Ver resumen de resultados de diseno.\n"
        "cas muro report [nm] [metodo] [du] [Av] [R]\n"
        "  Generar reporte Markdown/Word de diseno multipiso.\n"
        "cas muro results-delete <nm>   Borrar resultados de diseno (piso unico).\n"
        "\n"
        "DISENO MULTIPISO RNE E.060:\n"
        "cas muro def <nombre> <lm> <t> <fc> <fy> <fyt>\n"
        "  Definir muro (geometria + materiales) para diseno multipiso.\n"
        "cas muro piso <nombre> <N> <hm> <Pu> <Vu> <Mu> [Mn] [c]\n"
        "  Agregar piso (hm:cm, Pu:Tn, Vu:Tn, Mu:Tn-m, Mn:Tn-m, c:cm).\n"
        "cas muro pisos [nombre]   Listar pisos definidos.\n"
        "cas muro del-piso <nm> <N>  Eliminar un piso.\n"
        "cas muro multi <nombre> [DEFORMACION|ESFUERZO] [delta_u] [joint_Av] [R]\n"
        "  Diseno multipiso completo E.060 (borde global con H_total).\n"
        "  R = factor de ductilidad E.030 (default 6).\n"
        "cas muro multi-results [nm]  Ver resultados multipiso.\n"
        "cas muro etabs-diseno <nombre> <lm> <t> <fc> <fy> <fyt> <pier> [metodo] [du] [Av] [R] [SOTANO n_pisos]\n"
        "  Importar ETABS (Pier Forces + Story Definitions) y diseno multipiso.\n"
        "  R = factor de ductilidad E.030 (default 6). Si se indica SOTANO n_pisos,\n"
        "  en esos pisos se toma Vu_cap = Vu (cortante de analisis)."
    ),
    "sismo": (
        "cas sismo <sentido> Z U perfil R Ia Ip Material  - Análisis E.030\n"
        "  sentido=X|Y, Z=1-4, U=A-D, perfil=S0-S4, R=8|7|6|3, Material=concreto|acero|albañileria\n"
        "  Ej: cas sismo X 3 C S2 8 1 1 concreto.\n"
        "  Rapido: cas sismo rapido X 3 C S2 8 concreto rb,masa tors\n"
        "  Irregularidades: cas sismo irregularidades | cas sismo irregularidades calcular rb tors\n"
        "  Separacion legacy: cas sismo separacion <h> [da db]\n"
        "  Nuevo flujo: cas sismo 2026 <sentido> Z U perfil R Ia Ip Material\n"
        "  Exportar ETABS 2026: cas sismo 2026 <sentido> Z U perfil R Ia Ip Sa\n"
        "  Persistencia 2026: list | show [id] | delete <id> | edit <id> ... | report [nom]\n"
        "  Estaticos: cas sismo 2026 estaticos generar | cas sismo 2026 estaticos help\n"
        "  Espectro directo: cas espectro Z U S Tp Tl Ia Ip R"
    ),
    "irregular": (
        "cas irregular <tipo> X|Y <datos...>  - Verificacion E.030 (Tablas 8 y 9)\n"
        "  Sentido X o Y obligatorio. Tipos: rigidez, resistencia, discontinuidad, etc.\n"
        "  Persistencia: list | show [id] | delete <id> | edit <id> <tipo> X|Y datos...\n"
        "  Ej: cas irregular rigidez X 500 800 750 | cas irregular list\n"
        "  E.030 2026: cas irregular 2026 <tipo> ... (Tablas 11 y 12, store separado)\n"
        "  Ej: cas irregular 2026 rigidez X etabs | cas irregular 2026 report"
    ),
    "columna": COLUMN_HELP,
    "clear": "clear | cls\n  Limpiar la pantalla del REPL (solo en modo interactivo).",
}
