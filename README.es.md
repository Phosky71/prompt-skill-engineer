# Prompt & Skill Engineer (PSE)

[English](README.md) | **Español**

[![CI](https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Phosky71/prompt-skill-engineer/actions/workflows/ci.yml)

La CI automática se ejecuta fuera de GitHub; el workflow de GitHub Actions es solo manual (`Actions → CI → Run workflow`).

**PSE es un orquestador local-first de prompts para la terminal**: una TUI
manejada con teclado que convierte ideas incompletas en prompts versionados,
skills portables y suites de skills coordinadas, manteniendo el conocimiento
persistente del proyecto cerca del trabajo. El estado vive en SQLite y los
artefactos son archivos normales y editables en tu máquina. Sin servicio web,
sin agente externo obligatorio y sin necesidad de red para arrancar.

Está pensado para desarrolladores, redactores técnicos y autores de prompts o
skills que quieren activos de instrucciones de IA reproducibles y revisables sin
un servicio alojado.

- Versión **0.11.0**, esquema SQLite **9**, Python **3.11–3.14**, licencia MIT.
- Inglés por defecto con español completo seleccionable (`--language en|es`,
  `PSE_LANGUAGE` y `pse language show|set`).
- Proveedores: `fake` offline (por defecto), `reflection` opcional y
  `openai_compatible` para cualquier servidor compatible con OpenAI Chat
  Completions.
- El contenido importado o almacenado se trata como **datos** y nunca se ejecuta.
- El conocimiento del proyecto solo llega a un proveedor mediante un paquete de
  contexto previsualizado y aprobado por hash.

## Qué hace PSE

### Ingeniería y orquestación de prompts

PSE realiza una entrevista adaptativa para construir una especificación viva y
trazable y después genera un prompt estructurado a partir de ella. Un linter
determinista y una revisión opcional del modelo muestran hallazgos y propuestas
revisables; los cambios aceptados se aplican de forma atómica y se versionan.
Cada sección del prompt se traza a elementos de la especificación y cada hallazgo
conserva su origen (determinista o modelo).

### Skills, optimización de skills y suites de skills

El mismo flujo se extiende más allá de los prompts:

1. **Skill Creation** construye un directorio de skill portable con `SKILL.md` y
   recursos de apoyo, lo valida, lo revisa y versiona cada cambio.
2. **Skill Optimization** importa una skill existente de forma segura como copia
   versionada, ejecuta análisis determinista y opcional de IA, propone mejoras
   con diffs, las aplica de forma atómica y compara el resultado con el original.
3. **Skill Suite Management** compone skills con miembros anclados a versiones,
   dependencias, contratos, interfaces y convenciones; valida la suite completa;
   analiza el impacto; y aplica conjuntos de cambios coordinados con rollback
   compensado.

Las skills exportadas usan el formato de directorios soportado por clientes
compatibles con OpenCode. La exportación es una función existente y no implica
afiliación ni respaldo. Los scripts exportados son inertes: PSE nunca los
ejecuta.

### Conocimiento persistente del proyecto y exportación de contexto

**Project Knowledge** guarda objetivos, requisitos, restricciones, decisiones de
arquitectura, documentación, glosario y riesgos por proyecto como entradas
Markdown versionadas con etiquetas y relaciones. Admite importación, búsqueda de
texto completo, revisión de vigencia, propuestas de análisis y un paquete de
contexto con presupuesto estricto de caracteres/tokens y registro auditable de
envíos. Los secretos se enmascaran en la UI, logs, índice, paquetes y contexto
enviado.

Para una instantánea de solo lectura más rápida de un repositorio, `pse context`
escribe Markdown determinista con árbol de directorios, motivos de omisión,
secretos enmascarados y contenidos de archivos. Pégalo en un chat, guárdalo con
`--output`, o indica una carpeta local de proyecto en la pantalla de paquete de
contexto de **Project Knowledge** (`P`): `B` la escanea en solo lectura con el
mismo escáner y muestra una vista previa con presupuesto y hash sin fecha; `A`
aprueba ese hash exacto; `S` lo envía para analizarlo. Después, los IDs de
paquete aprobados se pueden adjuntar a entrevistas, generación y revisión de
prompts y skills, y optimización de skills: el texto del paquete solo llega al
proveedor como datos no confiables delimitados y cada llamada queda registrada
en el historial de envíos solo con metadatos.

### Las siete secciones de la interfaz de terminal

| Sección | Propósito |
|---|---|
| **Prompt Engineering** | Entrevista de especificación viva, linter, revisión, propuestas, versionado y exportación |
| **Skill Creation** | Entrevista de skill, `SKILL.md` y recursos, linter, revisión, propuestas y exportación |
| **Skill Optimization** | Importación segura de una skill existente, análisis, propuestas, aplicación atómica y comparación |
| **Skill Suite Management** | Composición de suites, dependencias y contratos, análisis de impacto y cambios coordinados |
| **Project Knowledge** | Conocimiento versionado, búsqueda, paquetes de contexto aprobados, envíos y exportación |
| **History & Versions** | Navegación de solo lectura por artefactos, contenido verificado, diffs e historial |
| **Settings** | Configuración activa con credenciales enmascaradas, rutas, idioma y estado del esquema |

### Interfaz de terminal, SQLite y diseño local-first

PSE es una interfaz de terminal (TUI) hecha con Textual respaldada por metadatos
SQLite y archivos canónicos en un directorio de datos local. No hay servidor,
cuenta ni telemetría. Los datos, logs y respaldos viven en `<data_dir>/`; `pse
doctor` informa de integridad de base de datos, hashes de artefactos, respaldos,
estado de credenciales y detalles de almacenamiento local sin revelar valores
secretos.

## Instalación en una línea

PSE no está publicado en PyPI. Instálalo desde el repositorio Git, o construye
un wheel/sdist local a partir de un clon e instala ese artefacto como se describe
en [`docs/es/CLI.md`](docs/es/CLI.md).

```powershell
uv tool install "git+https://github.com/Phosky71/prompt-skill-engineer.git"
```

Para desarrollar desde un clon (Python 3.11–3.14 y [uv](https://docs.astral.sh/uv/)):

```powershell
uv sync --frozen --extra dev
.\.venv\Scripts\pse.exe --help
```

En Linux o macOS usa `.venv/bin/pse --help`. Para instalar un wheel o sdist desde
un clon local, ejecuta `uv build` e instala el artefacto de `dist/` con
`uv tool install dist\prompt_skill_engineer-0.11.0-py3-none-any.whl`. Los detalles
completos de CLI e instalación están en [`docs/es/CLI.md`](docs/es/CLI.md) y
[`docs/es/USAGE_GUIDE.md`](docs/es/USAGE_GUIDE.md).

## Ejemplo rápido

Para el recorrido completo, consulta [`docs/es/USER_GUIDE.md`](docs/es/USER_GUIDE.md).

Arranca la interfaz de terminal:

```powershell
pse
```

Usa las flechas para moverte por las listas y pulsa `Enter` para abrir una
sección. Una primera sesión típica:

1. Abre **Prompt Engineering**, crea una entrevista nueva con `N`, describe el
   prompt que necesitas y responde las preguntas adaptativas.
2. Confirma o rechaza elementos inferidos, guarda la especificación y abre el
   workspace del prompt con `F5`.
3. Genera el prompt con `G`, revisa hallazgos deterministas y de IA con `V`,
   acepta o rechaza propuestas y exporta el resultado.

O usa la CLI directamente desde cualquier directorio:

```powershell
pse --version
pse doctor
pse provider show
pse --language es
pse context --no-date --output context.md .
```

## Capturas

Pantallas genéricas de ejemplo generadas con la exportación SVG de capturas de
Textual usando datos de marcador de posición y el proveedor offline `fake`:

![Menú principal de PSE](docs/assets/main-menu.svg)

*Menú principal con los siete espacios de trabajo de terminal.*

![Pantalla Project Knowledge de PSE](docs/assets/project-knowledge.svg)

*Workspace Project Knowledge con un proyecto de ejemplo.*

## Uso de PSE desde la terminal

### Referencia rápida de la CLI

```powershell
pse                                   # abrir la TUI
pse --language es                     # ejecutar esta invocación en español
pse --data-dir C:\path\data           # usar otro directorio de datos local
pse doctor                            # diagnóstico de solo lectura
pse doctor --verify-provider          # verificación opcional del proveedor
pse backup                            # respaldo portable completo (base + artefactos)
pse backup --db-only                  # respaldo solo de base de datos
pse restore <backup.zip>              # restaurar tras validar (pide confirmación)
pse context                           # contexto Markdown de solo lectura del directorio actual
pse context --no-date --tree-only .   # contexto determinista solo con árbol
```

La CLI está disponible en inglés y español; el idioma activo también se puede
fijar con `PSE_LANGUAGE` o persistir con `pse language set es` y consultar con
`pse language show`. Los errores y confirmaciones usan códigos de salida
estables, mensajes cortos legibles y nunca imprimen claves de API ni valores
secretos.

### Proveedores y credenciales seguras

PSE funciona offline por defecto con el proveedor determinista `fake`. Para
modelos reales, elige `reflection` u `openai_compatible`:

- **`openai_compatible`** habla con cualquier servidor compatible con OpenAI Chat
  Completions mediante una URL base validada. Implementa Chat Completions sin
  streaming y una comprobación opcional `GET /models` para diagnósticos; no sigue
  redirecciones, verifica siempre TLS, acota timeouts y respuestas, y nunca lee
  cuerpos de respuesta en mensajes de error. Es una integración independiente de
  proveedor y no implica afiliación ni respaldo de ningún fabricante.
- **`reflection`** es un adaptador opcional para la API de Reflection Beam con su
  propio manejo de razonamiento/errores y valores por defecto verificados.
- **`fake`** es determinista, offline e ideal para probar el flujo y ejecutar la
  suite de tests.

Configura e inspecciona proveedores con:

```powershell
pse provider set      # proveedor, URL base, modelo y clave con entrada oculta
pse provider show     # proveedor, host, modelo, origen de la clave y backend
pse provider clear    # borrar la clave guardada (pide confirmación; --yes)
```

La clave de API se resuelve desde `PSE_AI_API_KEY` en el entorno/configuración,
después desde el almacén de credenciales del sistema operativo mediante `keyring`
(`pse provider set`) y, si no existe, se trata como ausente. Nunca se escribe en
SQLite, archivos de perfil, logs, mensajes de error ni informes. Un host de
destino nuevo distinto del predeterminado exige confirmación explícita y se
guarda solo como host aprobado en el perfil no secreto `provider.json`.

### Privacidad y seguridad

- **Datos, nunca órdenes:** prompts, skills, documentos importados y conocimiento
  son datos inertes. PSE nunca ejecuta contenido importado, no usa `eval`/`exec`
  sobre él ni lanza subprocesos desde él.
- **Local-first:** por defecto el estado, artefactos, logs y respaldos quedan en
  tu directorio local. El proveedor `fake` no realiza llamadas de red.
- **Acciones explícitas con modelos:** entrevista, generación, revisión,
  análisis y envío de conocimiento solo ocurren cuando tú los inicias.
- **Contexto de conocimiento aprobado:** Project Knowledge llega a un proveedor
  solo mediante un paquete de contexto previsualizado con límites de
  presupuesto, aprobación por hash, política `never_send` y registro auditable de
  envíos. Los paquetes de escaneo de proyecto reutilizan el escáner de
  `pse context`, guardan un hash de escaneo determinista sin fecha junto con su
  proyecto y etiqueta, y pueden alimentar entrevistas, generación y revisión de
  prompts, generación y revisión de skills y optimización de skills solo tras
  aprobarse. Los secretos se enmascaran antes de salir de la máquina y no hay
  opción de incluir secretos detectados.
- **`pse context` seguro:** solo lectura, sin ejecución de código del proyecto,
  sin red ni proveedor de IA, sin seguir symlinks/junctions, archivos sensibles
  excluidos, secretos enmascarados y sin escrituras salvo la ruta explícita de
  `--output`. `pse context` por sí mismo nunca crea un paquete ni inicia un
  proveedor.
- **Credenciales y respaldos:** las claves de API viven en el entorno o en el
  almacén seguro del sistema, nunca en perfiles ni artefactos. Los respaldos son
  archivos locales completos y no están cifrados; guárdalos con permisos
  restrictivos.

## Documentación

- [`docs/es/USER_GUIDE.md`](docs/es/USER_GUIDE.md): guía de usuario completa con
  instalación limpia, recorrido de cinco minutos, conceptos básicos, referencia
  de comandos y TUI, respaldos, configuración de Reflection, configuración y
  solución de problemas.
- [`docs/es/USAGE_GUIDE.md`](docs/es/USAGE_GUIDE.md): guía práctica de uso diario
  en Windows con ejemplos de CMD/PowerShell y recorridos de `pse context`.
- [`docs/es/CLI.md`](docs/es/CLI.md): referencia de CLI, opciones, variables de
  entorno, salida real de `--help` y códigos de salida.
- [`docs/es/CONFIGURATION.md`](docs/es/CONFIGURATION.md): precedencia de ajustes,
  variables `PSE_*`, `.env`, `pse.toml` y secretos.
- [`docs/es/PROVIDERS.md`](docs/es/PROVIDERS.md): configuración de proveedores,
  validación de URL, comandos `pse provider`, backends de credenciales y
  verificación.
- [`docs/es/ARCHITECTURE.md`](docs/es/ARCHITECTURE.md): capas, arranque,
  persistencia y fronteras de seguridad.
- [`docs/es/PROJECT_KNOWLEDGE.md`](docs/es/PROJECT_KNOWLEDGE.md) y
  [`docs/es/SKILL_SUITE.md`](docs/es/SKILL_SUITE.md): contexto de conocimiento y
  suites de skills coordinadas.
- [`docs/es/CHANGELOG.md`](docs/es/CHANGELOG.md) y
  [`docs/es/RELEASE_NOTES_0.11.0.md`](docs/es/RELEASE_NOTES_0.11.0.md):
  historial de versiones y novedades de 0.11.0.
- Documentación en inglés: [`README.md`](README.md) y [`docs/`](docs/).

## Contribuir

Las contribuciones son bienvenidas. Lee [`CONTRIBUTING.md`](CONTRIBUTING.md)
(inglés) para el entorno de desarrollo, el flujo con `uv`, pruebas, estilo,
sincronización de documentación y expectativas de pull requests. Todas las
personas participantes deben seguir [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
Informa de problemas de seguridad en privado según [`SECURITY.md`](SECURITY.md),
nunca en una issue pública.

## Licencia

PSE se distribuye bajo la **Licencia MIT**. Copyright (c) 2026 **Antonio Juan
González-Conde Abril**. Consulta [`LICENSE`](LICENSE) para el texto completo; la
licencia viaja dentro de los metadatos del wheel y de los sdist.
