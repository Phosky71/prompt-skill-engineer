# Guía de usuario

Esta guía recorre los flujos de PSE tal como aparecen en la TUI. Los fragmentos
son transcripciones de texto de pantallas reales, no capturas de imagen.

Convenciones: `↑/↓` navega, `Enter` abre, `Esc` vuelve y `Q` sale. Cada pantalla
muestra sus atajos en la barra inferior.

## Arranque

```text
┌ Prompt & Skill Engineer ─────────────────────────────────────────────┐
│ Iniciando configuración, logging y base de datos.                    │
└──────────────────────────────────────────────────────────────────────┘
```

Al terminar aparece el menú principal con siete secciones:

```text
Prompt Engineering · disponible
Skill Creation · disponible
Skill Optimization · disponible
Skill Suite Management · disponible
Project Knowledge · disponible
History & Versions · disponible
Settings · disponible
```

Si el arranque falla, se abre una pantalla de error con un mensaje comprensible
y la ruta del log. `Esc` vuelve cuando es seguro.

## Prompt Engineering

### Entrevista

1. `Enter` sobre **Prompt Engineering**.
2. `N` crea una entrevista; escribe el nombre del proyecto y la idea inicial.
3. `Ctrl+S` envía el turno. La entrevista hace preguntas, registra respuestas,
   contradicciones y elementos confirmados/inferidos/pendientes.
4. `Ctrl+G` confirma todas las inferencias; `Ctrl+R` las rechaza.
5. `F2` versiona la especificación; `F3` cierra con pendientes; `F5` abre el
   workspace de prompt.

```text
Proyecto: Revisión de propuestas
Idea inicial: Quiero un prompt para revisar propuestas técnicas.
Pregunta: ¿Qué formato de salida debe tener la revisión?
```

La suficiencia es determinista: el modelo puede sugerir, pero el código decide.
Los elementos inferidos nunca se convierten en hechos sin confirmación.

### Workspace de prompt

| Tecla | Acción |
|---|---|
| `G` | Generar el prompt |
| `V` | Revisión determinista + IA |
| `O` | Crear propuestas desde hallazgos |
| `A` / `D` | Aceptar / rechazar la propuesta seleccionada |
| `Ctrl+A` / `Ctrl+D` | Aceptar / rechazar todas |
| `Ctrl+S` | Aplicar propuestas aceptadas |
| `E` | Exportar (vacío = `exports/`) |
| `M` | Adoptar una edición manual como versión nueva |
| `H` | Historial |
| `Ctrl+X` | Cancelar la actividad en curso |

La generación valida JSON, repara como máximo el número configurado de veces y
traza cada sección a la especificación. El linter detecta placeholders,
sentencias, secretos y órdenes destructivas. Las propuestas obsoletas o
solapadas se rechazan al aplicar.

## Skill Creation

1. `Enter` sobre **Skill Creation**.
2. `N` inicia la entrevista de skill (dimensiones propias: propósito, activación,
   entradas, salidas, restricciones, recursos, verificación y seguridad).
3. `F5` genera la skill y abre el workspace.
4. `V` revisa, `O` crea propuestas, `A/D` decide, `Ctrl+S` aplica.
5. `E` exporta `SKILL.md` y recursos; `Ctrl+E` confirma sobrescritura.

```text
Skill: revision-propuestas
Descripción: Revisa propuestas técnicas con una lista de comprobación.
Archivos: SKILL.md, references/checklist.md
```

Los scripts de una skill se exportan como texto inerte. PSE no los ejecuta en
ningún momento.

## Skill Optimization

1. `N` abre el importador; indica el directorio de una skill existente.
2. `Ctrl+I` muestra la vista previa (archivos aceptados, omitidos y motivos).
3. `Ctrl+S` importa una copia versionada.
4. `V` analiza; `O` crea propuestas; `A/D` decide; `Ctrl+S` aplica.
5. `T` compara con el original; `E` exporta la versión nueva.

```text
Aceptados: 3 archivo(s)
Omitidos: 1 symlink (fuera del directorio)
```

Límites configurables: número de archivos, bytes por archivo, bytes totales y
profundidad. La exportación al directorio original exige `Ctrl+O` y confirmación.

## Skill Suite Management

1. `N` crea una suite; `A` añade miembros (skill + versión); `E` edita la
   definición como JSON validado (dependencias, contratos, interfaces,
   convenciones).
2. `V` valida el conjunto de forma determinista.
3. `I` analiza el impacto de un cambio; `C` prepara el change set con las
   propuestas aceptadas.
4. `Ctrl+S` aplica el change set tras confirmar impacto y regresión.

```text
Suite: entrega-segura · v1 · 3 miembro(s)
Validación: READY
Miembros: 3, dependencias: 2, contratos: 1
```

La aplicación es todo-o-nada: si un miembro falla, se compensan los cambios ya
aplicados y se reconcilia el almacén. La exportación crea directorios OpenCode y
`pse-suite.json` fuera de las skills.

## Project Knowledge

### Crear y editar

1. `Enter` sobre **Project Knowledge**; `N` crea un proyecto.
2. Dentro del workspace, `N` crea una entrada (tipo, título, estado, contenido).
3. `E` edita; `D` elimina lógicamente (doble pulsación); `A` archiva.
4. `H` muestra el historial; editar o revertir crea una versión nueva.

Tipos disponibles: objetivo, requisito, restricción, decisión de arquitectura,
documentación, glosario y riesgo. Los tipos sensibles se enmascaran en la UI.

### Importar documentación

`I` abre el importador. Se previsualizan archivos aceptados/omitidos y los
motivos (tamaño, profundidad, symlink, extensión). Nada se escribe hasta
confirmar. Las importaciones interrumpidas se recuperan al arrancar.

### Buscar y analizar

`Ctrl+R` actualiza; el campo de búsqueda filtra por texto y tipo/estado. `Ctrl+A`
ejecuta el análisis determinista. `G` muestra propuestas de la IA, que requieren
un paquete de contexto aprobado y no escriben nada sin aceptación.

### Paquete de contexto

`P` construye un paquete:

1. Elige tarea, propósito, tipos permitidos y presupuesto.
2. Revisa el texto completo y los elementos omitidos.
3. Aprueba el hash exacto del paquete.
4. Confirma el envío. El registro (`S`) guarda proveedor, modelo, hash, tamaños y
   estado, nunca la clave ni el contenido.

`O` cambia la política. Con `never_send` activo no se envía nada, ni siquiera un
paquete previamente aprobado. `X` exporta el proyecto a Markdown.

## History & Versions

`H` desde un workspace o `Enter` desde el menú. `↑/↓` selecciona, `Enter` abre
versiones, `D` muestra el diff con la versión anterior, `N/P` pagina y `Esc`
vuelve. Es una pantalla de solo lectura; la reversión se hace desde el workspace
del flujo y crea una versión nueva.

## Settings

Muestra la configuración efectiva con la clave enmascarada (`Clave de API: ***`),
proveedor, modelo, rutas, límites y esquema SQLite. No permite editar secretos
desde la TUI.

## Copia de seguridad y restauración

```powershell
pse backup
pse restore <ruta>\pse-...sqlite3
```

`backup` usa la API online de SQLite, verifica `integrity_check` y rota las
copias según `PSE_BACKUP_KEEP`. `restore` verifica el origen, crea una copia de
seguridad del estado actual y restaura la base; detén PSE antes. Los artefactos
se respaldan copiando `artifacts/` junto con la base.

## Diagnóstico

```powershell
pse doctor
pse doctor --verify-provider
pse doctor --repair
```

`doctor` es de solo lectura por defecto. La reparación pide escribir `REPARAR`.
`--verify-provider` solo se ejecuta si hay credencial y hace tres peticiones
mínimas; nunca forma parte de la suite de tests.
