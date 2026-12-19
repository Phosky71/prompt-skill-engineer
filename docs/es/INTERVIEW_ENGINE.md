# Motor de entrevista adaptativa

[English](../INTERVIEW_ENGINE.md) | **Español**


## Alcance

PSE implementa el **motor de entrevista del Prompt Architect**; el workspace posterior cubre generación, revisión y optimización. La entrevista termina en una especificación viva y trazable; el prompt final se genera en el workspace de prompt.

El motor es determinista en sus decisiones de negocio. El modelo de lenguaje **solo propone JSON**; la aplicación valida, normaliza y aplica cada propuesta. Una respuesta inválida nunca modifica la especificación.

## Componentes

| Ruta | Responsabilidad |
|---|---|
| `domain/specification.py` | Dimensiones como datos, reglas de transición y cálculo de suficiencia |
| `domain/interview.py` | Sesión de entrevista, turnos, preguntas, contradicciones y cambios |
| `application/interview/engine.py` | Fachada de `InterviewService` |
| `application/interview/base.py` | Construcción, proyectos, carga y helpers compartidos |
| `application/interview/validation.py` | Validación determinista de propuestas, preguntas y suficiencia |
| `application/interview/prompting.py` | Renderizado de prompts con contexto acotado y escape de delimitadores |
| `application/interview/turn_operations.py` | Inicio, respuesta y reintento de turnos |
| `application/interview/state_operations.py` | Confirmaciones, cierre, resolución, reanudación y artefacto Markdown |
| `application/interview/markdown.py` | Renderizado de la especificación |
| `application/interview/schemas.py` | Contrato Pydantic `InterviewModelOutput` |
| `application/interview/ports.py` | `InterviewModel`, `InterviewRepositories` y DTOs de petición/respuesta |
| `application/interview/prompts/` | Plantillas versionadas `system_v1.md` y `turn_v1.md` incluidas como recursos del paquete |
| `infrastructure/repositories/interview_sqlite.py` | Persistencia de turnos, preguntas, contradicciones y sesión de entrevista |
| `intelligence/interview_model.py` | Adaptador de `InterviewModel` sobre el `AIProvider` existente |
| `interface/screens/prompt_engineering.py` | Lista de sesiones, creación de entrevista y pantalla de conversación |

La capa de aplicación depende de un puerto propio (`InterviewModel`) y no importa `intelligence`. El adaptador concreto se inyecta en `bootstrap`.

## Flujo de un turno

1. El usuario envía un mensaje multilínea. Se valida (no vacío, máximo 20.000 caracteres) y se persiste el turno de usuario junto con la actualización de preguntas abiertas.
2. La aplicación construye un contexto mínimo: idea inicial, especificación completa, dimensiones, preguntas y contradicciones abiertas, y un historial acotado (`interview_history_limit`, por defecto 8 turnos). No se envía el proyecto completo, descripciones del proyecto ni datos ajenos a la entrevista.
3. El modelo recibe las plantillas versionadas y devuelve JSON con `analysis`, `updates`, `contradictions`, `questions` y `sufficiency_suggested`.
4. La aplicación valida el JSON con Pydantic y aplica reglas semánticas:
   - solo referencias a ítems existentes de la misma sesión;
   - una actualización por ítem y sin cambios de dimensión;
   - un ítem confirmado no puede reescribirse ni degradarse;
   - el modelo no puede confirmar ítems ni añadirlos como confirmados;
   - las contradicciones referencian dos ítems distintos y no se duplican;
   - las preguntas repetidas no se almacenan;
   - la suficiencia la decide el dominio, no la sugerencia del modelo.
5. Si la salida es inválida, se reintenta con un mensaje de reparación acotado (`interview_max_repair_attempts`, por defecto 1). Si se agota, el turno de usuario se conserva, se registra un turno `failed` seguro y la UI permite reintentar.
6. Un turno válido se aplica en una única transacción: especificación, turno assistant con cambios, contradicciones, pregunta, sesión de entrevista y sesión. Después se evalúa la suficiencia.

## Entidades

- `InterviewSession`: idea inicial, secuencia del último turno, motivo de cierre y referencia al artefacto de especificación.
- `InterviewTurn`: rol (`user`/`assistant`), acción (`user_message`, `analysis`, `confirmation`, `rejection`, `resolution`, `forced_close`), estado (`completed`/`failed`), contenido, cambios y trazabilidad (`provider`, `model`, `request_id`, tokens).
- `InterviewQuestion`: dimensión, texto, prioridad, estado (`open`, `asked`, `answered`, `discarded`) y turno de origen/respuesta.
- `Contradiction`: dos o más ítems implicados, descripción, estado (`open`, `resolved`, `dismissed`) y resolución.
- `SpecificationChange`: instantánea de cada cambio aplicado (`added`, `updated`, `confirmed`, `rejected`) con estado anterior y nuevo.

Las tablas son `interview_sessions`, `interview_turns`, `interview_questions` y `interview_contradictions` (migración 3). Todas tienen FK y borrado en cascada desde la sesión/proyecto.

## Suficiencia y cierre

La suficiencia es determinista y se calcula en `evaluate_sufficiency`:

- todas las dimensiones obligatorias tienen al menos un ítem **confirmado**;
- no hay contradicciones abiertas;
- los ítems pendientes de dimensiones críticas no superan `interview_max_critical_pending` (0 por defecto).

`sufficiency_suggested` del modelo solo se muestra como información; no puede cerrar la entrevista. Cuando la suficiencia es verdadera, el servicio guarda la especificación como artefacto Markdown y marca la sesión como `completed` con `closure_reason="sufficient"`.

El usuario puede cerrar antes con **F3**: se registra un turno `forced_close`, se guarda el artefacto y la sesión queda `completed` con `closure_reason="closed_with_pending"`. Una sesión cerrada no admite más turnos ni confirmaciones.

## Artefacto de especificación

`save_specification` crea o versiona un artefacto `knowledge_note` en `specifications/<session_id>.md` mediante `ArtifactStore`:

- secciones de confirmado, inferido, pendiente, contradicciones abiertas y preguntas abiertas;
- cierre actual y datos de la sesión;
- conserva el historial de versiones del almacén;
- el título se limita a 200 caracteres.

No se genera ningún prompt final. El artefacto es una especificación legible y editable, no una skill ejecutable.

## Trazabilidad y privacidad

Cada turno assistant guarda proveedor, modelo, `request_id` y tokens cuando el adaptador los proporciona. No se guardan claves, cabeceras de autorización ni secretos. Los mensajes de error de la UI son seguros; el detalle técnico queda en el log redactado. Los valores introducidos por el usuario y el modelo se escapan para que no puedan cerrar los delimitadores estructurales del prompt; además, las instrucciones del sistema declaran explícitamente que todo ese contenido es DATA.

Con `ai_provider=fake`, la entrevista es completamente local y determinista. El script por defecto del proveedor fake tiene tres respuestas encadenadas y está pensado para tests y demostración; no simula un modelo inteligente. Si se agota, repite la última respuesta, por lo que una sesión de demo no debe alargarse indefinidamente.

## Interfaz

**Prompt Engineering** está disponible en el menú. Incluye:

- lista de entrevistas recuperables con estado y fecha;
- creación de entrevista con proyecto e idea inicial multilínea;
- panel de conversación y panel de especificación en vivo;
- progreso de suficiencia, pendientes y contradicciones;
- confirmación/rechazo de inferencias, reintento, cancelación del turno en curso y cierre forzado;
- indicador de actividad, proveedor activo visible y guardado manual de la especificación;
- reanudación de sesiones cerradas en modo lectura;
- `F5` abre el workspace de prompt para generar, revisar, optimizar, exportar y consultar el historial.

Todas las secciones del menú están disponibles. Prompt Engineering y Skill Creation aceptan un paquete de contexto aprobado: al iniciar una entrevista el paquete se adjunta antes de la primera llamada al proveedor, por lo que todos los turnos —incluido el primero— incluyen su texto aprobado exacto como datos no confiables delimitados. Los paquetes de conocimiento curado además precargan elementos como `inferred` con `knowledge_entry_id`; el usuario los confirma o rechaza y el motor registra contradicciones abiertas con el conocimiento confirmado. Los paquetes de escaneo de proyecto no añaden elementos inferidos. Cada intento contra el proveedor con contenido del paquete pasa por las comprobaciones de aprobación, hashes, proyecto activo y `never_send`, y queda en el registro de envíos solo con metadatos, con su propósito y los hashes de paquete/escaneo. El paquete y las entradas usadas quedan trazados al generar el artefacto; ningún conocimiento ni contexto de proyecto se envía sin la aprobación descrita en [`PROJECT_KNOWLEDGE.md`](PROJECT_KNOWLEDGE.md).

## Configuración

| Variable | Por defecto | Efecto |
|---|---|---|
| `PSE_INTERVIEW_LANGUAGE` | `es` | Idioma solicitado en las plantillas |
| `PSE_INTERVIEW_HISTORY_LIMIT` | `8` | Turnos previos incluidos en el contexto (2–50) |
| `PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS` | `1` | Reintentos de reparación por turno (0–3) |
| `PSE_INTERVIEW_MAX_CRITICAL_PENDING` | `0` | Pendientes críticos tolerados para cerrar |

## Verificación

Los tests cubren reglas de dominio, migración 3 desde el esquema 2 con datos, repositorios, turnos multi-turno, reparación de JSON, referencias inválidas, intentos de degradar ítems confirmados, preguntas repetidas, inyección de instrucciones en el mensaje del usuario, cancelación, reanudación, cierre forzado y el flujo completo de la TUI en modo headless.

No se ha realizado una llamada real a Reflection Beam: no hay clave en el entorno. La integración queda **no verificada en vivo**.
