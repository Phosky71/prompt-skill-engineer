# PSE 0.10.0 - Notas de versión

[English](../RELEASE_NOTES_0.10.0.md) | **Español**


**Fecha:** 2026-12-17
**Versión:** 0.10.0
**Licencia:** MIT

## Resumen

PSE 0.10.0 añade el proveedor genérico `openai_compatible`, válido para
cualquier servicio que implemente OpenAI Chat Completions sin streaming, y
guarda la clave de API en el almacén seguro del sistema (`keyring`) en lugar de
en archivos. `fake`, `reflection` y `pse context` conservan su comportamiento.

## Novedades de 0.10.0

- **Proveedor `openai_compatible`:** Chat Completions sin streaming y
  `GET /models` opcional para verificación; sin API Responses, streaming, tools
  ni extensiones. Reutiliza `AIProvider`, límites y redacción existentes.
- **Configuración:** `PSE_AI_PROVIDER=openai_compatible`, `PSE_AI_BASE_URL` y
  `PSE_AI_MODEL`; `pse provider set` guarda el perfil no secreto en
  `<data_dir>/provider.json` bajo la precedencia actual.
- **Validación de URL base:** `https` obligatorio; `http` solo en loopback o
  red privada con aviso explícito; rechazo de credenciales embebidas, consultas,
  fragmentos y URLs terminadas en `/chat/completions`, `/responses` o `/models`;
  barra final normalizada.
- **Seguridad HTTP:** TLS siempre verificado sin opción para desactivarlo, sin
  seguir redirecciones, timeout acotado y respuesta máxima de 2 MiB; errores
  401/403/404/429/5xx traducidos sin reproducir cuerpos ni cabeceras.
- **Almacén de credenciales:** `keyring>=25.7,<26.0`, servicio `pse` y usuario
  estable `<proveedor>@<host>[:<puerto>]`; solo backends seguros del sistema
  (Windows Credential Manager, macOS Keychain, Secret Service/libsecret,
  KWallet; cadenas con todos sus miembros seguros); rechazo de `keyrings.alt`,
  `fail`, nulo y desconocidos. Orden de resolución: `PSE_AI_API_KEY`
  (entorno/configuración) > almacén > ninguna. Informes con origen y backend,
  nunca el valor.
- **Comandos:** `pse provider set` (interactivo con entrada oculta o
  `--key-stdin`, nunca clave como argumento), `pse provider show` y
  `pse provider clear` (`BORRAR` o `--yes`). Primera configuración de un host
  distinto de Reflection con host de destino visible y confirmación textual
  `CONFIRMAR`, persistida por host.
- **Diagnóstico:** `pse doctor` y `pse doctor --verify-provider` muestran host,
  modelo, origen de la clave y backend; con `openai_compatible` mantienen las
  tres peticiones Chat Completions mínimas y añaden `GET /models` opcional con
  degradación clara si el servidor no la implementa.
- **Documentación:** nueva [`PROVIDERS.md`](PROVIDERS.md); actualización de
  README, guía de uso, CLI, configuración, Reflection, dependencias, decisiones
  (ADR-050), pendientes, roadmap y estado del proyecto.
- **Versión:** 0.10.0 en la fuente única, `uv.lock`, documentación y tests.

## Verificación prevista

- Matriz local Python 3.11–3.14 con tests, cobertura ≥96 %, `ruff check`,
  `ruff format --check`, `mypy src`, `uv lock --check`, `pip-audit`, `actionlint`,
  `uv build`, `twine check` efímero e instalación limpia de wheel y sdist con
  smoke de `pse provider show` y `pse context`.
- Verificación manual en Windows con servidor simulado en loopback, entrada
  temporal en el Administrador de credenciales limpiada al terminar y estado
  previo de instalación de `pse` restaurado.
- CI en verde en `main` y tag anotado `v0.10.0` tras la CI en verde.
- Reflection en vivo: no verificada por ausencia de `PSE_AI_API_KEY` en el
  entorno (reverificado el 2026-12-17).
