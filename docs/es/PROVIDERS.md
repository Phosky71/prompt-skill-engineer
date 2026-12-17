# Proveedores de IA y almacén de credenciales

[English](../PROVIDERS.md) | **Español**


PSE selecciona el proveedor con `PSE_AI_PROVIDER`. Hay tres proveedores
registrados:

| Proveedor | Uso | Red | Clave |
|---|---|---|---|
| `fake` | Pruebas y uso local determinista (por defecto) | Ninguna | No usa clave |
| `reflection` | Reflection Beam (`https://api.reflection.ai/openai/v1`) | Solo cuando una acción del usuario lo requiere | `PSE_AI_API_KEY` o almacén seguro |
| `openai_compatible` | Cualquier servicio compatible con OpenAI Chat Completions | Solo cuando una acción del usuario lo requiere | `PSE_AI_API_KEY` o almacén seguro |

`pse context` no usa ninguno de estos proveedores, no lee la configuración
`PSE_*` y no abre conexiones de red.

## Proveedor `openai_compatible`

Implementa únicamente Chat Completions sin streaming (`POST /chat/completions`)
y la consulta opcional `GET /models` para la verificación. No usa la API
Responses, streaming SSE, tool calling, `response_format` ni otras extensiones.
Los parámetros estándar que admite son `model`, `messages`, `temperature`,
`max_completion_tokens` y `reasoning_effort` cuando el llamador los indica.
`reasoning_content` de mensajes assistant no se reenvía porque no forma parte
del contrato estándar de Chat Completions.

Configuración no secreta:

| Variable | Campo | Obligatoria con `openai_compatible` |
|---|---|---|
| `PSE_AI_PROVIDER=openai_compatible` | `ai_provider` | Sí |
| `PSE_AI_BASE_URL` | `ai_base_url` | Sí (URL base, normalmente acabada en `/v1`) |
| `PSE_AI_MODEL` | `ai_model` | Sí |
| `PSE_AI_API_KEY` | `ai_api_key` | No en el archivo; se resuelve como indica la sección de claves |
| `PSE_AI_TIMEOUT_SECONDS` | `ai_timeout_seconds` | No (60 s; rango 1–600 s) |
| `PSE_AI_MAX_COMPLETION_TOKENS` | `ai_max_completion_tokens` | No |

Ejemplo nominal:

```powershell
$env:PSE_AI_PROVIDER = "openai_compatible"
$env:PSE_AI_BASE_URL = "https://proveedor.example/v1"
$env:PSE_AI_MODEL = "mi-modelo"
$env:PSE_AI_API_KEY = "<clave>"   # alternativa al almacén seguro
pse doctor --verify-provider
```

### Validación de la URL base

Toda URL base se valida en `Settings`, al construir el proveedor y al ejecutar
`pse provider set`; no hay un camino que la omita:

- Esquema `https` obligatorio. `http` solo se admite en loopback (`localhost`,
  `127.0.0.0/8`, `::1`) y direcciones de red privada (`10.0.0.0/8`,
  `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `fc00::/7`,
  `fe80::/10`). En ese caso se muestra un aviso explícito de que el tráfico y
  la clave pueden observarse en la red local.
- Se rechazan credenciales embebidas (`usuario:clave@`), parámetros de consulta
  (`?`) y fragmentos (`#`), esquemas distintos de `http`/`https`, puertos
  inválidos y espacios o caracteres de control.
- Se rechazan las URLs que ya incluyen un endpoint: terminan en
  `/chat/completions`, `/responses` o `/models` (con o sin barra final). Debe
  indicarse la **URL base**, por ejemplo la que termina en `/v1`.
- La barra final se normaliza: `https://proveedor.example/v1/` se guarda y usa
  como `https://proveedor.example/v1`.
- TLS se verifica siempre (`verify=True`); no existe opción de configuración
  para desactivarlo. Las redirecciones HTTP no se siguen (`follow_redirects=False`)
  para no filtrar la cabecera `Authorization` a otro host.
- Cada petición tiene timeout acotado (`PSE_AI_TIMEOUT_SECONDS`, 1–600 s) y el
  cuerpo de respuesta se lee con un máximo de 2 MiB. Los cuerpos de error no se
  leen ni se reproducen.

### Errores HTTP

Los errores se traducen a mensajes legibles sin incluir cuerpos de respuesta ni
cabeceras:

| HTTP | Excepción | Mensaje de usuario |
|---|---|---|
| 401/403 | `ProviderAuthenticationError` | Autenticación rechazada; revisa la clave |
| 404 | `ProviderRequestError` | Recurso inexistente; revisa URL base y modelo |
| 429 | `ProviderRateLimitError` | Límite de solicitudes; reintenta más tarde (con `Retry-After` numérico en el atributo) |
| 5xx | `ProviderResponseError` | Error interno del proveedor |
| 3xx | `ProviderResponseError` | Redirección no permitida; no se siguen redirecciones |
| Otros 4xx | `ProviderRequestError` | Solicitud rechazada; revisa URL base, modelo y parámetros |

Timeout, fallo de red, JSON inválido, ausencia de `choices` y respuestas que
superan el tamaño máximo se traducen a `ProviderTimeoutError`,
`ProviderNetworkError` o `ProviderResponseError` sin exponer la clave.

## Configuración no secreta persistida

`pse provider set` guarda proveedor, URL base, modelo y hosts autorizados en
`<data_dir>/provider.json` (por defecto el directorio de datos de `platformdirs`;
puede cambiarse con `--data-dir` o `PSE_DATA_DIR`). El archivo contiene:

```json
{
  "version": 1,
  "provider": "openai_compatible",
  "base_url": "https://proveedor.example/v1",
  "model": "mi-modelo",
  "approved_hosts": ["proveedor.example"]
}
```

Nunca contiene la clave. La precedencia de configuración es la actual:
constructor > entorno `PSE_*` > `.env` > TOML (`PSE_CONFIG_FILE` o `./pse.toml`)
> `provider.json` > valores por defecto. Por tanto, una variable de entorno o
un TOML explícito prevalecen sobre el perfil guardado.

## Clave de API y almacén de credenciales

Dependencia: `keyring>=25.7,<26.0` (licencia MIT). Se usa el servicio `pse` y
un nombre de usuario estable por perfil de proveedor:
`<proveedor>@<host>[:<puerto>]`, por ejemplo
`openai_compatible@proveedor.example` o `openai_compatible@127.0.0.1:8765`.
Las lecturas siempre usan `get_password(service, username)` explícito; no se
usan credenciales ambiguas.

### Orden de resolución

1. `PSE_AI_API_KEY` (entorno o configuración cargada; máxima prioridad).
2. Clave guardada en el almacén de credenciales del sistema para el perfil
   `proveedor@host`.
3. Ninguna: el proveedor informa de clave ausente y `pse doctor --verify-provider`
   avisa sin hacer peticiones de red.

Los informes (`pse provider show`, `pse doctor` y `doctor --verify-provider`)
muestran el **origen** de la clave y el backend, nunca su valor. La clave se
enmascara en logs, excepciones, `repr`, informes, SQLite y archivos; nunca se
escribe en `.env`, `provider.json`, logs ni argumentos de línea de comandos.

### Backends admitidos y rechazados

Solo se aceptan almacenes seguros del sistema:

- Windows Credential Manager (`keyring.backends.Windows.WinVaultKeyring`).
- macOS Keychain (`keyring.backends.macOS.Keyring`).
- Secret Service (`keyring.backends.SecretService.Keyring`) y libsecret
  (`keyring.backends.libsecret.Keyring`).
- KWallet (`keyring.backends.kwallet.DBusKeyring` y
  `DBusKeyringKWallet4`).
- Una cadena `ChainerBackend` solo si todos sus backends son seguros.

Se rechazan expresamente, sin guardar nada en claro: `keyrings.alt` (backend
en claro o de respaldo), `keyring.backends.fail.Keyring` (sin backend), el
backend nulo (`keyring.backends.null.Keyring`) y cualquier backend desconocido.
Si no hay backend utilizable (habitual en Linux sin sesión gráfica o D-Bus), el
mensaje indica el motivo y `PSE_AI_API_KEY` sigue funcionando como alternativa
sin persistir la clave.

## Comandos `pse provider`

### `pse provider set`

Interactivo: pregunta proveedor, URL base y modelo (o los recibe con
`--provider`, `--base-url` y `--model`) y pide la clave con entrada oculta. La
clave también puede canalizarse con `--key-stdin`; nunca se acepta como
argumento de línea de comandos (`--key`, `--api-key`, `--token`, etc. se
rechazan sin reproducir su valor).

La primera vez que se configura un host distinto de Reflection
(`api.reflection.ai`), muestra el host de destino, avisa de que el contenido
aprobado se enviará a ese servicio y exige escribir `CONFIRMAR` exactamente. El
host autorizado se conserva en `approved_hosts`; las configuraciones posteriores
del mismo host no vuelven a preguntar. Si el host cambia, vuelve a exigir
confirmación. Elegir `fake` guarda solo el proveedor y no pide URL ni clave.

```powershell
pse provider set
pse provider set --provider openai_compatible --base-url https://proveedor.example/v1 --model mi-modelo
# --key-stdin lee una línea de stdin desde una fuente segura que elijas; no la
# guardes en archivos .env ni en argumentos.
pse provider set --provider openai_compatible --base-url https://proveedor.example/v1 --model mi-modelo --key-stdin
```

No uses `--key` ni similares: no existen y el valor se rechazaría. Si el
backend no es seguro o falla, el comando termina con código 1, explica el motivo
y no guarda la clave ni el perfil.

### `pse provider show`

Muestra proveedor, URL base, host de destino, modelo, origen de la clave,
backend de credenciales y perfil (`servicio pse, usuario ...`). No muestra la
clave ni hace peticiones de red.

```powershell
pse provider show
```

### `pse provider clear`

Borra la clave del almacén para el perfil configurado; pide escribir `BORRAR`
(salvo `--yes`). No borra el perfil no secreto ni la variable de entorno. Si no
había clave guardada lo indica y termina con código 0.

```powershell
pse provider clear
pse provider clear --yes
```

Códigos de salida de `pse provider`: `0` correcto; `1` fallo del almacén o de
escritura; `2` argumentos/configuración inválidos o confirmación cancelada.

## Verificación con `pse doctor --verify-provider`

Con `openai_compatible`, el comando muestra host de destino, modelo, origen de
la clave y backend, y realiza las mismas **tres peticiones Chat Completions
mínimas** que con Reflection:

1. conectividad/autenticación con una respuesta breve;
2. generación estructurada JSON validada localmente;
3. petición con un modelo inválido para comprobar la traducción de errores.

Además, antes de esas tres, consulta opcionalmente `GET /models` para informar
del catálogo y si el modelo configurado aparece en él. Si el servidor no
implementa `/models` (404/405/501) se degrada con un mensaje claro y se continúa
con las tres peticiones. No se envían cuerpos de error ni cabeceras a la salida,
y la clave nunca aparece. Los códigos de salida se mantienen: `0` correcto o
aviso sin credencial; `1` fallo de verificación; `2` error de argumentos o
configuración.

## Reflection Beam

La documentación oficial de Reflection, reverificada el 2026-12-17, sigue
indicando la URL base `https://api.reflection.ai/openai/v1` para su endpoint
compatible con OpenAI. El proveedor `reflection` se mantiene intacto: conserva
su manejo específico de `reasoning_content`, `reasoning_effort`, cabeceras de
retención y detalles de error, por lo que no se reimplementa como una
configuración de `openai_compatible`. Detalle en
[`REFLECTION_BEAM.md`](REFLECTION_BEAM.md).

## Garantías y pruebas

La suite no usa red ni claves reales: los proveedores se prueban con
`httpx.MockTransport` y el almacén con un backend de keyring en memoria; una
fixture automática bloquea el almacén real en todos los tests. Se cubren
validación de URL, precedencia de clave, backends ausentes/inseguros,
`provider set/show/clear`, confirmación de host, redirecciones no seguidas,
errores 401/403/404/429/5xx, timeout, tamaño máximo, degradación de `/models`,
enmascarado y ausencia de la clave ficticia en salidas, logs, SQLite y archivos;
`fake`, `reflection` y `pse context` mantienen sus garantías.
