# Integración con Reflection Beam

[English](../REFLECTION_BEAM.md) | **Español**


## Estado

PSE incluye un **adaptador de solo Chat Completions, sin streaming**, sobre la API oficial de Reflection. No se ha realizado ninguna llamada real: en el entorno de desarrollo no hay credenciales configuradas (`PSE_AI_API_KEY` y `REFLECTION_API_KEY` ausentes; reverificado el 2026-12-17). La documentación oficial se revisó de nuevo el **17 de diciembre de 2026**: sigue vigente la base `https://api.reflection.ai/openai/v1`, `POST /chat/completions`, `Authorization: Bearer`, modelo `Beam-1.0-501B-A23B`, errores OpenAI, `x-request-id`, `Retry-After` y `x-should-retry`.

Desde la versión 0.10.0 existe además el proveedor genérico `openai_compatible` ([`PROVIDERS.md`](PROVIDERS.md)). El proveedor `reflection` se mantiene **intacto y separado**: conserva su manejo específico de `reasoning_content`/`reasoning_effort`, cabeceras de retención y traducción de errores; no se ha rehecho como configuración de `openai_compatible` para no arriesgar su comportamiento. Ambos resuelven la clave con el mismo orden: `PSE_AI_API_KEY` (entorno/configuración) > almacén de credenciales del sistema para el perfil `reflection@api.reflection.ai` > ninguna; el valor nunca aparece en informes ni logs.

El motor de entrevista usa ese adaptador a través de `ProviderInterviewModel` para la entrevista adaptativa. `ProviderPromptModel` cubre generación y revisión de prompts, el análisis de skills importadas lo reutiliza con contexto recortado y secretos enmascarados, y el análisis de conocimiento y propuestas siempre parte de un paquete de contexto aprobado y registrado; no se envía conocimiento por otra vía. Sigue sin haber una verificación en vivo: el proveedor por defecto es `fake` y los tests no usan red.

## Verificado en documentación oficial

Fuentes:

- <https://developers.reflection.ai/quickstart>
- <https://developers.reflection.ai/api-overview>
- <https://developers.reflection.ai/api-reference/overview>
- <https://developers.reflection.ai/api-reference/chat/create-a-chat-completion>
- <https://developers.reflection.ai/models>
- <https://developers.reflection.ai/errors>

Datos contrastados (documentación reverificada el **2026-12-12**):

| Elemento | Valor verificado |
|---|---|
| Endpoint compatible OpenAI | `https://api.reflection.ai/openai/v1` |
| Crear chat completion | `POST /openai/v1/chat/completions` |
| Autenticación | `Authorization: Bearer <API key>` |
| Content-Type | `application/json` (obligatorio; sin él, HTTP 415) |
| Modelo | `Beam-1.0-501B-A23B` |
| Contexto / salida | 1M tokens de contexto / 128K de salida máxima (según la página de modelos) |
| Mensajes | `messages[]` con `role` y `content`; el modelo es solo texto |
| Parámetros relevantes | `temperature`, `max_completion_tokens`, `reasoning_effort` (`low`, `medium`, `high`, `xhigh`, `max`), `stream`, `stream_options` |
| Respuesta | `choices[0].message.content`, `reasoning_content`, `finish_reason`; `usage` con `prompt_tokens`, `completion_tokens`, `total_tokens` y `completion_tokens_details.reasoning_tokens` |
| Identificador de petición | Cabecera `x-request-id` (y `id` en el cuerpo) |
| Errores | Cuerpo `{"error": {"message", "type", "param", "code"}}` |
| Rate limit | HTTP 429; `Retry-After`; `x-should-retry: false` cuando no procede reintentar |
| Retención | Cabecera `reflection-data-retention` (`zero`, `standard`, `contributor`) |

Además, la documentación indica que:

- El razonamiento de Beam no se puede desactivar; `reasoning_effort` controla su intensidad.
- En conversaciones multi-turno, los mensajes `assistant` anteriores deben devolver `reasoning_content`; si falta, la API puede responder 400. Existe la cabecera `Reflection-Missing-Reasoning-Strategy` (`default`/`auto`), pero no se usa en el adaptador.
- Existen endpoints de modelos, streaming, tool calling y structured outputs. **No se implementan todavía.**
- `reflectionbeam.org` es un sitio de terceros y no se usó como fuente de implementación.

## Qué implementa el adaptador

`src/pse/intelligence/providers/reflection.py`:

- Construye `POST {base_url}/chat/completions` con `Authorization: Bearer` y JSON.
- Envía `model`, `messages`, `temperature`, `max_completion_tokens` y `reasoning_effort` cuando están presentes.
- Reenvía `reasoning_content` de mensajes assistant si el llamador lo proporciona.
- Normaliza la respuesta a `ChatResponse` (contenido, modelo, `request_id`, `finish_reason`, razonamiento y uso).
- Traduce errores HTTP a la jerarquía PSE:
  - 401/403 → `ProviderAuthenticationError`
  - 429 → `ProviderRateLimitError` (con `Retry-After`)
  - 4xx restantes → `ProviderRequestError`
  - 5xx → `ProviderResponseError`
  - JSON inválido o sin `choices` → `ProviderResponseError`
- Traduce timeout a `ProviderTimeoutError` y fallo de red a `ProviderNetworkError`.
- Deja propagar `asyncio.CancelledError`.
- No registra la clave, las cabeceras de autorización ni el contenido de los mensajes.
- Acepta un `httpx.AsyncClient` inyectado para tests sin red (`httpx.MockTransport`).

Configuración: `PSE_AI_PROVIDER=reflection`, `PSE_AI_API_KEY=<clave>` (o clave guardada con `pse provider set` para el perfil Reflection); `PSE_AI_BASE_URL` y `PSE_AI_MODEL` tienen valores por defecto verificados y están sujetos a la validación común de URL. `PSE_AI_API_KEY` no se guarda en SQLite ni se registra. El adaptador Reflection no se ha modificado en 0.10.0 salvo la resolución común de la clave y la validación de URL de `Settings`.

## Uso en la entrevista

`intelligence/interview_model.py` envía el prompt de sistema versionado (contrato JSON incluido) y el prompt de turno, y normaliza la respuesta a `InterviewModelResponse`. El JSON se valida con Pydantic en la aplicación; no se depende de structured outputs nativos del proveedor. Si el proveedor devuelve texto no-JSON, la aplicación intenta una reparación acotada y, si falla, conserva el turno del usuario para reintentar.

No se envía el proyecto completo: solo idea inicial, especificación, dimensiones, preguntas/contradicciones abiertas e historial limitado. La sugerencia de suficiencia del modelo no decide el cierre.

## Uso en generación y revisión de prompts

`intelligence/prompt_model.py` envía la plantilla de generación con la especificación (o la plantilla de revisión con la especificación y el prompt) y normaliza la respuesta a `PromptModelResponse`. La aplicación valida el JSON con Pydantic, repara como máximo `PSE_PROMPT_MAX_REPAIR_ATTEMPTS` veces y normaliza errores. No se usa `response_format` ni structured outputs nativos del proveedor. Los tests usan `fake` con respuestas derivadas de la especificación y guiones por escenario; no se ha probado con Beam real.

## Qué no está implementado / pendiente de verificar

| Pendiente | Motivo |
|---|---|
| Llamada real a la API | No hay credenciales en el entorno de desarrollo; no se inventan resultados |
| Verificación de la entrevista multi-turno con Beam | Depende de la llamada real y de reintentos/razonamiento del proveedor |
| Verificación mínima de conectividad/estructura/errores | Implementada como `pse doctor --verify-provider` (también con `openai_compatible`); **no ejecutada** sin clave |
| Verificación de generación/revisión con Beam | No hay clave; el flujo completo solo se probó con `fake` |
| Structured outputs nativos | La entrevista usa JSON en el prompt + validación Pydantic; no se usa `response_format` del proveedor |
| Streaming SSE | Documentado por Reflection (`stream: true`, `data: [DONE]`), fuera del alcance del adaptador |
| Tool calling | Documentado; se implementará cuando un caso de uso lo requiera |
| Structured outputs / JSON Schema | Documentado; pendiente |
| Listar/consultar modelos | Documentado (`GET /openai/v1/models`); pendiente para validar el modelo disponible de la organización |
| Reintentos con backoff y `Retry-After` | El adaptador expone el dato, pero no reintenta automáticamente |
| `Reflection-Missing-Reasoning-Strategy` | Hay que decidir si se usa `auto` para historiales sin razonamiento o si se rechaza explícitamente |
| `x-session-affinity` / `x-session-id` | Útil para caché de prompt; no implementado |
| Retención de datos | La cabecera `reflection-data-retention` no se propaga a la UI |
| Límites reales de la organización | Dependen de la cuenta y el plan; deben verificarse con una clave real |
| Endpoint Anthropic-compatible | No se usa; el proyecto eligió OpenAI-compatible |
| Imágenes | Beam solo texto; no se admite |

## Verificación opt-in

Con una clave real en el entorno:

```powershell
$env:PSE_AI_PROVIDER = "reflection"
$env:PSE_AI_API_KEY = "<clave>"
pse --data-dir <datos> doctor --verify-provider
```

El comando hace tres peticiones mínimas: conectividad/autenticación (respuesta
"OK"), generación estructurada validada contra un esquema Pydantic y una petición
con modelo inválido para comprobar el mapeo de errores. Informa latencia, tokens
y `request_id`; nunca muestra la clave ni el contenido. No forma parte de la
suite de tests y no se ejecuta al arrancar la aplicación.

## Criterio de seguridad

- No se envía contexto de proyecto de forma automática.
- El proveedor se construye al arrancar, pero no se hace ninguna petición hasta que el usuario inicia o responde una entrevista, genera/revisa un prompt o analiza una skill importada.
- El contexto enviado está acotado y visible en la documentación del motor.
- Cualquier envío debe ser explícito, acotado y trazable por turno/generación.
- Los errores muestran mensajes seguros; el detalle técnico queda en el log redactado.
