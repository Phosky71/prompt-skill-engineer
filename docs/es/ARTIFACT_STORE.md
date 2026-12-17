# Almacén de artefactos versionado

[English](../ARTIFACT_STORE.md) | **Español**


`ArtifactStore` vive en `src/pse/application/artifacts.py`. Es un servicio de aplicación independiente de SQLite y de Textual: recibe los puertos de repositorio, un `TransactionManager` y el directorio de artefactos.

## Layout en disco

```text
artifacts_dir/
├── prompts/demo.md                 # archivo canónico actual (texto normal)
├── skills/demo/SKILL.md
└── .pse/
    ├── history/<artifact_id>/v000001-<version_id>.md   # snapshots inmutables
    ├── tmp/                                           # temporales privados
    ├── pending/<version_id>.json                     # journals de escritura
    └── orphans/                                       # archivos no registrados, cuarentena
```

- El archivo canónico es el artefacto legible y exportable que ve el usuario.
- Cada versión conserva un snapshot inmutable; el historial nunca se reescribe.
- Los snapshots usan el hash y el identificador de versión en el nombre.
- `.pse/` está reservado; el validador de rutas de usuario lo rechaza.
- SQLite guarda `relative_path`, `content_hash`, `size_bytes`, `created_at`, `author`, `origin` y `note` (motivo).

## API de aplicación

| Operación | Comportamiento |
|---|---|
| `create_artifact(...)` | Crea artefacto y versión 1; rechaza una ruta ocupada |
| `save_version(...)` | Verifica la versión actual y el archivo canónico, y añade la siguiente versión |
| `read_version(...)` | Verifica snapshot, hash y tamaño antes de devolver el texto |
| `get_current(...)` | Verifica snapshot actual y archivo canónico |
| `list_versions(...)` | Página de versiones, sin mutaciones |
| `diff_versions(...)` | `difflib.unified_diff`, solo lectura |
| `revert_version(...)` | Lee la versión origen y **crea una nueva** con el mismo contenido; la nota indica la versión origen |
| `adopt_external_changes(...)` | Registra una edición externa explícita como nueva versión, conservando el historial |
| `verify_artifact(...)` | Verifica todos los snapshots y el archivo actual |
| `reconcile()` | Repara o deshace journals y limpia temporales; se ejecuta al arrancar |

## Escritura atómica

Orden de una escritura (`create` o `save_version`):

1. Se calcula SHA-256 y tamaño del contenido UTF-8.
2. Se escriben snapshot y archivo canónico en `.pse/tmp`, con `flush` y `fsync`.
3. Se escribe un journal en `.pse/pending`, también de forma atómica.
4. Se publica el snapshot inmutable con `os.replace`.
5. Se abre una transacción SQLite: se inserta la versión y se actualiza `current_version`/`updated_at` del artefacto.
6. Se publica el archivo canónico con `os.replace`.
7. Se elimina el journal.

Consecuencias:

- Si falla antes del commit, se eliminan snapshot, temporales y journal; el archivo canónico anterior **no se toca**.
- Si el proceso se interrumpe después del commit pero antes de publicar el canónico, el journal y el temporal permiten completar la publicación en `reconcile()`.
- Si el commit tiene éxito pero la publicación del canónico falla en el mismo proceso, el journal se conserva y la operación queda pendiente de recuperación; el siguiente arranque la completa o informa de un problema de integridad.
- Un snapshot publicado antes del commit sin fila en SQLite es eliminado si su hash coincide; un archivo no registrado en `.pse/history` se mueve a cuarentena (`orphans`) en lugar de borrarse silenciosamente.
- No se elimina un archivo canónico antiguo durante una reversión de fallo; la única publicación del canónico ocurre después del commit.

La transacción de SQLite y el journal no son una transacción distribuida perfecta, pero el protocolo garantiza un estado recuperable y comprobable al arrancar. La decisión está en ADR-014.

## Integridad

Cada lectura verifica:

- existencia del archivo;
- tamaño declarado;
- SHA-256 declarado;
- decodificación UTF-8 para el texto.

Una discrepancia lanza `ArtifactIntegrityError`, que se muestra en la TUI con un mensaje comprensible y se registra en el log. Nunca se sobrescribe un archivo modificado externamente: `save_version` verifica primero la versión actual y el archivo canónico.

## Seguridad de rutas

`ArtifactPathResolver` valida todos los segmentos y resuelve el resultado con `Path.resolve()` antes de comprobar que sigue dentro de la raíz. Se rechazan:

- rutas absolutas, `..`, barras invertidas y prefijos de unidad;
- `.pse` como primer segmento para rutas de usuario;
- caracteres de control y `< > : " | ? *`;
- segmentos que terminan en punto o espacio;
- nombres reservados de Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`…`LPT9`);
- enlaces simbólicos que resuelven fuera de la raíz.

Los tests cubren ruta relativa maliciosa, nombres reservados y escape mediante symlink.

## History & Versions en la TUI

`HistoryScreen` lista artefactos paginados (`N`/`P`); `ArtifactVersionsScreen` lista versiones; `VersionContentScreen` muestra el contenido verificado; `VersionDiffScreen` muestra el diff con la versión anterior. Es solo lectura y usa `Esc` para volver. Los errores de integridad abren `ErrorScreen` con opción de volver.

La reversión desde la UI no se implementó actualmente; la operación existe y está testeada en `ArtifactStore.revert_version`, y queda registrada como pendiente de UI. La adopción de una edición manual del prompt usa `adopt_external_changes`, que exige que el contenido difiera de la versión actual y crea una nueva versión de usuario.

## Limitaciones conocidas

- Solo texto UTF-8; binarios, adjuntos y archivos enormes no se optimizan todavía.
- El lock es de proceso; una edición concurrente desde otro proceso se detecta por hash/constraint, no se coordina con un lock distribuido.
- Los journals y snapshots internos no sustituyen un sistema de auditoría externo.
- La eliminación física de metadatos existe en repositorios de bajo nivel, pero `ArtifactStore` y la UI no borran versiones ni historial.
