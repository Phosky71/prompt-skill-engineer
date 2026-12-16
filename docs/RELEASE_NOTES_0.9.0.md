# PSE 0.9.0 - Notas de versión

**Estado:** versión 0.9.0 preparada y etiquetada en el repositorio privado tras
la CI de Gitea en verde. No está publicada en PyPI ni en GitHub Releases; no hay
URL pública configurada. Este documento resume comportamiento verificado en el
repositorio.

## Qué es PSE

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para convertir ideas incompletas en prompts, skills y suites de skills, y para
conservar conocimiento persistente por proyecto. El estado vive en SQLite y los
artefactos son archivos normales, legibles y portables. No es un servicio web ni
necesita un agente externo para arrancar; con el proveedor `fake` funciona sin
red.

- **Versión:** 0.9.0
- **Esquema SQLite:** 8
- **Lenguaje:** Python 3.11-3.14
- **Interfaz:** Textual 8.2.8 (`>=8.2.8,<9.0`)
- **Licencia:** MIT

## Novedades de 0.9.0

### `pse context`: contexto de proyecto de solo lectura

Nuevo comando para abrir una terminal en cualquier directorio de proyecto y
generar un contexto Markdown en UTF-8, pensado para pegarlo en un chat o
guardarlo en un archivo:

```powershell
pse context
pse context "C:\ruta\proyecto" -o "C:\ruta\contexto.md"
pse context --force -o contexto.md --max-files 40 --max-depth 5
pse context --include "*.py" --exclude "tests/*" --tree-only --no-date
```

Incluye:

- Cabecera con ruta relativa del proyecto, fecha UTC (omitible con `--no-date`),
  contadores de incluidos/omitidos/truncados/enmascarados y límites aplicados.
- Árbol de directorios de los archivos incluidos.
- Lista de archivos y directorios omitidos con su motivo (`binario`,
  `demasiado grande`, `excluido`, `secreto`, `límite alcanzado`, `symlink`,
  errores de lectura o nombres no seguros).
- Sección de secretos enmascarados (solo rutas, nunca valores) y contenidos en
  bloques de código con ruta relativa, lenguaje por extensión y vallas más
  largas si el contenido contiene triple tilde.
- Orden determinista y prioridad para README, metadatos del proyecto,
  documentación principal y entrypoints cuando el presupuesto es limitado.
- Límites configurables: `--max-files` (100), `--max-bytes` (2.000.000),
  `--max-file-bytes` (200.000) y `--max-depth` (6); `--include`/`--exclude`
  repetibles, `--output`/`-o`, `--force`, `--tree-only`, `--no-tree` y
  `--no-date`.
- Truncado explícito al agotar el presupuesto de bytes y omisión clara del resto
  por límite alcanzado.

### Seguridad de `pse context`

- **Solo lectura:** no escribe nada en el proyecto; el único archivo que puede
  crear o sobrescribir es `--output`.
- **Sin ejecución:** no usa `eval`, `exec`, `subprocess` ni importa módulos del
  proyecto; el contenido es texto inerte.
- **Sin red ni proveedor:** no carga `PSE_*`/`pse.toml`, no construye
  proveedores de IA y no abre conexiones de red.
- **Secretos:** excluye siempre `.env*`, `.envrc`, claves privadas, `*.pem`,
  `*.key`, `id_rsa*`, credenciales conocidas y directorios sensibles; no existe
  opción para incluirlos. En texto enmascara secretos detectados con `***`
  (incluidos bloques PEM completos) mediante la utilidad existente de redacción.
- **Exclusiones por defecto:** `.git`, `node_modules`, `.venv*`, cachés, `dist`,
  `build`, logs y binarios; el `.gitignore` de la raíz se interpreta solo si usa
  el subconjunto seguro documentado y, si no, se marca como `no interpretado`.
- **Rutas y enlaces:** no sigue symlinks ni junctions; rechaza travesía, nombres
  reservados de Windows, caracteres prohibidos y rutas largas; se detiene ante
  bucles y continúa informando si algo no se puede leer.
- **Binarios y grandes:** detecta binarios por bytes nulos/controles y los
  omite; los archivos mayores que el límite por archivo no se leen; la lectura
  está acotada y UTF-8 inválido se sustituye sin fallar.
- **Códigos de salida:** 0 correcto; 2 argumentos; 3 ruta inexistente; 4 no es
  directorio; 5 permisos; 6 salida existente sin `--force`; 7 otro error de E/S,
  siempre sin traza de Python.

### Documentación de la CLI

Nuevo [`docs/CLI.md`](CLI.md) en español con la ayuda real de `pse --help` y de
cada subcomando, instalación global con `uv tool install` sobre el wheel,
`uv tool update-shell`, comprobación con `where pse`/`where.exe pse`,
actualización, desinstalación, `--editable`, uso desde CMD y PowerShell,
`--data-dir`, variables `PSE_*` (`set` frente a `setx`), `doctor`/`backup`/
`restore` con códigos de salida, ejemplos de `pse context` y solución de
problemas.

## Otras mejoras

- `resolve_inside_root` se comparte entre `ArtifactPathResolver` y el escáner
  de `pse context`.
- `redact_knowledge` enmascara el bloque completo de claves privadas PEM.
- La CI de Gitea ejecuta un smoke de `pse context` instalado desde otro
  directorio en el job `clean-install`.

## Instalación

Mientras no exista una publicación autorizada en un índice, la instalación se
realiza desde artefactos construidos localmente:

```powershell
uv build
uv tool install .\dist\prompt_skill_engineer-0.9.0-py3-none-any.whl
uv tool update-shell
where.exe pse
pse --version
pse context --help
```

El sdist (`dist\prompt_skill_engineer-0.9.0.tar.gz`) se instala del mismo modo.
La guía completa (CMD/PowerShell, `--editable`, actualización y desinstalación)
está en [`CLI.md`](CLI.md).

## Validación

- Matriz local en Python 3.11.18, 3.12.16, 3.13.18 y 3.14.10: **608 tests
  pasados** en cada versión, 0 fallos, 0 omitidos; cobertura global **96,30 %**
  (`pse/application/context.py` y `pse/interface/cli_context.py` al 100 %).
- `ruff check .`, `ruff format --check .`, `mypy src`, `uv lock --check` y
  `actionlint` en verde; wheel y sdist construidos, `twine check` efímero
  superado e instalación limpia de ambos en las cuatro versiones con smoke de
  `pse context` desde otro directorio.
- CI de Gitea en verde cuatro veces en `main` y en el tag `v0.9.0`, sin
  intermitencias.

## Pendientes conocidos

- Publicación en PyPI/GitHub Releases, URL pública y visibilidad pública:
  pendientes de autorización; el repositorio Gitea sigue privado.
- Verificación real de Reflection Beam: sin clave en el entorno.
- Runners Windows/macOS en Gitea: solo existe el runner Linux de instancia;
  Windows se prueba localmente y macOS no queda verificado en CI.
- Run `150` del tag histórico `v0.8.1` sigue en cola por limitación de la API de
  Gitea 1.27.3.
- Decisión sobre el correo de autoría en el historial antes de un eventual
  cambio de visibilidad.
- `pse context`: salida JSON/XML y `.gitignore` completo/anidado quedan como
  mejoras futuras; el subconjunto seguro actual está documentado en `CLI.md`.
