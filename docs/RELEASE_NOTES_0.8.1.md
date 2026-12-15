# PSE 0.8.1 — Notas de versión (borrador)

**Estado:** borrador para revisión. La versión 0.8.1 **no está publicada** en
PyPI ni en GitHub Releases; el repositorio remoto es privado. Este documento
resume únicamente comportamiento documentado y verificado en el repositorio.

## Qué es PSE

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para convertir ideas incompletas en prompts, skills y suites de skills, y para
conservar conocimiento persistente por proyecto. El estado vive en SQLite y los
artefactos son archivos normales, legibles y portables. No es un servicio web ni
necesita un agente externo para arrancar; con el proveedor `fake` funciona sin
red.

- **Versión:** 0.8.1
- **Esquema SQLite:** 8
- **Lenguaje:** Python 3.11–3.14
- **Interfaz:** Textual 8.2.8 (`>=8.2.8,<9.0`)
- **Licencia:** MIT

## Funcionalidades

- **Prompt Architect:** entrevista adaptativa, especificación viva con estados
  confirmado/inferido/pendiente, generación de prompt, linter determinista,
  revisión asistida, propuestas con diff, aplicación atómica, adopción de
  ediciones manuales, exportación e historial.
- **Skill Architect:** entrevista propia de skills, generación de `SKILL.md` y
  recursos, linter, revisión, propuestas, manifiesto con hashes y exportación
  OpenCode. Los scripts se tratan como datos inertes y nunca se ejecutan.
- **Skill Optimizer:** importación segura de directorios o `SKILL.md` suelto
  con límites de tamaño, profundidad, archivos y rechazo de traversal, binarios
  y symlinks; copia versionada inmutable, análisis determinista y asistido,
  propuestas con diff, revalidación de regresiones, comparación y exportación.
- **Skill Suite Architect:** suites versionadas con miembros anclados a
  versiones, grafo de dependencias, detección de ciclos, contratos, interfaces y
  convenciones, validación conjunta, análisis de impacto, change sets
  todo-o-nada con rollback compensado, exportación con manifiesto y
  verificación SHA-256, e historial.
- **Project Knowledge:** proyectos, entradas Markdown versionadas con
  historial/diff/reversión, enlaces y relaciones, búsqueda FTS5 con alternativa
  determinista, importación segura de documentos, vigencia, análisis
  determinista y asistido, propuestas, exportación y paquetes de contexto.
- **History & Versions:** navegación de solo lectura por artefactos, versiones,
  contenido verificado y diff; la reversión crea una versión nueva.
- **Settings:** resumen de configuración efectiva con la clave de API
  enmascarada.
- **CLI de operación:** `pse doctor` (diagnóstico de solo lectura; `--repair` y
  `--verify-provider` opt-in), `pse backup` (ZIP portable completo con base,
  artefactos y manifiesto con SHA-256; `--db-only` parcial explícito) y
  `pse restore` (validación previa, copia `pre-restore`, journal de recuperación
  y reconciliación).

## Requisitos

- Python **3.11–3.14**.
- Terminal compatible con la TUI; Textual 8.2.8 dentro del rango declarado.
- Dependencias de ejecución instaladas desde los metadatos del paquete
  (`textual`, `pydantic`, `pydantic-settings`, `httpx`, `aiosqlite`,
  `platformdirs`, `rich`).
- Datos locales en el directorio de usuario de `platformdirs` por defecto,
  configurables con `PSE_DATA_DIR`, `--data-dir` o `pse.toml`/entorno.
- No requiere red para arrancar ni para los flujos con el proveedor `fake`.

## Instalación

Mientras no se autorice la publicación en un índice, la instalación se realiza
desde artefactos construidos localmente o desde el repositorio:

```powershell
uv build
uv venv .venv-pse --python 3.12
uv pip install --python .venv-pse\Scripts\python.exe dist\prompt_skill_engineer-0.8.1-py3-none-any.whl
.\.venv-pse\Scripts\pse.exe --version
.\.venv-pse\Scripts\pse.exe doctor
```

El sdist (`dist\prompt_skill_engineer-0.8.1.tar.gz`) se instala del mismo modo.
También puede instalarse como herramienta aislada con
`uv tool install dist\prompt_skill_engineer-0.8.1-py3-none-any.whl`.
En Linux/macOS se usan las rutas equivalentes del entorno virtual.

Verificación de esta versión: la matriz local y la CI remota ejecutaron 567
tests en Python 3.11–3.14 con cobertura 96,11 %; wheel y sdist se instalaron
limpiamente en las cuatro versiones con smoke headless y `pse doctor`. La CI
remota quedó en verde en Linux, Windows y macOS (runs `49540576898` y
`49541230024`). Solo Windows se ejecutó localmente; Linux y macOS se validaron
en la CI remota.

## Privacidad y seguridad

- **Local-first:** los datos, artefactos, logs y respaldos permanecen en la
  máquina del usuario salvo envío explícito al proveedor configurado.
- **Contenido no confiable como datos:** prompts, skills, scripts, documentos y
  entradas importadas nunca se ejecutan automáticamente.
- **Contexto acotado:** las entrevistas y revisiones envían solo el contexto
  definido por cada flujo; Project Knowledge solo envía conocimiento mediante un
  paquete de contexto previsualizado, aprobado por hash y sujeto a la política
  `never_send`.
- **Secretos:** las credenciales se leen del entorno o de un `.env` local no
  versionado, nunca se guardan en el repositorio, logs ni SQLite en claro, y se
  enmascaran en UI, logs, índice, paquetes y contexto enviado.
- **Respaldos:** `pse backup` crea ZIP con permisos restrictivos donde el
  sistema lo permite (0700/0600 en POSIX; Windows hereda ACL del perfil). Los
  respaldos contienen la base y los artefactos completos, incluidos posibles
  secretos embebidos en skills importadas, y **no están cifrados**: guárdalos
  fuera de ubicaciones compartidas. La restauración valida manifiesto, rutas,
  límites, hashes, integridad SQLite y coherencia base/artefactos antes de tocar
  nada.
- **Proveedor por defecto:** `fake`, determinista y offline. Reflection solo se
  activa explícitamente con `PSE_AI_PROVIDER=reflection` y una clave de entorno.

## Licencia

Proyecto distribuido bajo licencia **MIT**:

Copyright (c) 2026 **Antonio Juan González-Conde Abril**.

El archivo `LICENSE` viaja dentro del wheel (`.dist-info/licenses/LICENSE`) y
del sdist; los metadatos declaran `License-Expression: MIT` y
`License-File: LICENSE`. Las dependencias directas y transitivas bloqueadas son
compatibles con MIT (detalle en `docs/DEPENDENCIES.md`); el wheel no redistribuye
código de terceros.

## Límites conocidos

- **Reflection Beam no verificado en vivo:** no hay `PSE_AI_API_KEY` ni
  `REFLECTION_API_KEY` en el entorno de preparación; el adaptador está probado
  con dobles y el proveedor `fake`, pero no contra la API real. La verificación
  real queda pendiente con una cuenta y clave.
- **Respaldos sin cifrar:** `pse backup` no cifra los ZIP y no ofrece respaldo
  incremental ni en la nube. El cifrado está pendiente. Tampoco existe modo de
  salvamento si el estado actual ya es inconsistente: `restore` exige poder
  crear un `pre-restore` completo.
- **Plataformas:** solo Windows se probó localmente; Linux y macOS se validaron
  únicamente en la CI remota (runners explícitos Ubuntu 24.04, Windows 2025 y
  macOS 15). No hay pruebas de terminal físico/terminfo real más allá del pilot
  headless.
- **Estado de publicación:** 0.8.1 no está publicada en PyPI ni en GitHub
  Releases; el repositorio remoto es privado y no se ha cambiado su visibilidad.
  La publicación y la decisión sobre el correo de autoría en el historial
  (`ceo@operiasystems.com`) quedan pendientes de autorización/decisión.
- **Otras limitaciones documentadas:** las migraciones no llevan checksum de
  contenido; el bloqueo de escritura es por proceso; no hay firma de binarios ni
  instaladores nativos; la reimportación del Markdown exportado y de suites
  exportadas, y la edición masiva/visual del conocimiento, siguen pendientes.
