# Decisiones de arquitectura (ADR)

## ADR-001: Aplicación local de terminal

**Estado:** Aceptada.

Se construye una TUI local, no un servicio web alojado. El flujo es personal y centrado en archivos; un servicio web añadiría despliegue y operación sin una necesidad demostrada.

## ADR-002: Textual para la TUI

**Estado:** Aceptada.

Textual permite pantallas, widgets, navegación y workflows interactivos con una experiencia de terminal rica. Se fija `textual>=1.0,<2.0`; la versión validada es 1.0.0.

## ADR-003: Python 3.11 o superior

**Estado:** Aceptada.

Python ofrece el ecosistema adecuado para IA, datos estructurados y TUI. La implementación se valida en Python 3.11, 3.12, 3.13 y 3.14 dentro del rango permitido.

## ADR-004: SQLite para metadatos y sistema de archivos para artefactos

**Estado:** Aceptada.

SQLite guarda estado de aplicación, sesiones, relaciones, versiones y referencias. Los prompts y skills son archivos normales, legibles y portables. El estado durable y los artefactos del usuario son responsabilidades distintas.

## ADR-005: Frontera de IA independiente del proveedor

**Estado:** Aceptada.

El dominio y la aplicación no conocen SDKs ni formatos de proveedor. `intelligence` define un contrato neutral y un registro de proveedores; Reflection Beam es el primer adaptador real y `fake` el proveedor local determinista.

## ADR-006: Gestión de suites como concepto de primera clase

**Estado:** Aceptada (conceptual; implementación futura).

Las suites, dependencias y contratos compartidos se modelarán explícitamente para que una modificación pueda analizarse en conjunto. En Fase 1 solo se reserva el espacio conceptual; no se implementa el grafo ni el análisis de impacto.

## ADR-007: Proveedor `fake` por defecto y Reflection opt-in

**Estado:** Aceptada.

El valor por defecto de `PSE_AI_PROVIDER` es `fake`. Evita llamadas externas accidentales, permite arrancar sin credenciales y hace deterministas los tests. Reflection se habilita explícitamente con `PSE_AI_PROVIDER=reflection` y `PSE_AI_API_KEY`. El arranque no instancia ningún proveedor.

**Alternativa descartada:** usar Reflection por defecto. Habría hecho que una clave ausente pareciera un fallo de arranque y aumentado el riesgo de envíos no deliberados.

## ADR-008: Configuración con Pydantic Settings y precedencia explícita

**Estado:** Aceptada.

Se usa `pydantic-settings` porque el proyecto ya incluía Pydantic y se necesita validación tipada, `SecretStr`, lectura de entorno/`.env` y un archivo TOML opcional. La precedencia es: constructor > entorno > `.env` > TOML > defaults. `PSE_CONFIG_FILE` selecciona el TOML; `./pse.toml` se usa solo si existe. Los secretos nunca se persisten.

## ADR-009: SQLite con transacciones explícitas y migraciones versionadas

**Estado:** Aceptada.

Una conexión `aiosqlite` por proceso, `foreign_keys=ON`, WAL, `synchronous=FULL`, `busy_timeout` y `BEGIN IMMEDIATE` para escrituras. Las migraciones se ejecutan en una transacción única y se registran en `schema_migrations`; son idempotentes y detectan esquemas futuros o huecos.

**Alternativa descartada:** usar un ORM. Para el esquema mínimo añade complejidad y acoplamiento sin resolver nada que SQL parametrizado no resuelva.

## ADR-010: Puertos con `Protocol` y adaptadores SQLite

**Estado:** Aceptada.

Los repositorios de aplicación son `Protocol` estructurales. Los adaptadores SQLite implementan esos contratos sin que el dominio importe SQLite. Se demuestran con proyectos, sesiones, artefactos, versiones y especificaciones, incluyendo update/delete, paginación, round-trip y reconexión.

## ADR-011: Hook de errores de Textual 1.x

**Estado:** Aceptada con riesgo controlado.

Textual 1.x enruta las excepciones no controladas a `App._handle_exception`, que por defecto cierra la aplicación. La Fase 2 encapsula el hook en `interface/textual_compat.py`: `PSEApp` no conoce el nombre privado, un test de contrato falla con un mensaje explícito si desaparece o cambia la firma, y si el handler de la pantalla falla se usa `App.panic` como fallback. Al actualizar a Textual 2.x habrá que revisar y probablemente retirar este módulo.

## ADR-012: Alcance estricto de Fase 1 y nomenclatura de capas

**Estado:** Aceptada.

No se implementan entrevistas, generación, optimización, suites ni migración/importación. Se conserva el nombre `interface/` del scaffold en lugar de introducir `ui/`. La "Fase 1: cimentación técnica" del contrato corresponde a "Phase 0 — Repository foundation"; la Fase 2 del contrato añade consolidación y almacén versionado. Las fases de entrevista y módulos funcionales siguen pendientes.

## ADR-013: Actualización, borrado y paginación

**Estado:** Aceptada.

Los puertos tienen `update` y `delete` para proyectos, sesiones y artefactos; las especificaciones usan `save`/`delete` tipo upsert. Los listados usan `Page[T]` con `items`, `total`, `limit`, `offset` y `has_more`, validados entre 1 y 200 elementos. Se descartó devolver listas completas: la UI y la recuperación deben poder acotar trabajo y mostrar totales.

Las versiones de artefacto son **append-only** y no exponen update/delete. Es una excepción deliberada para garantizar que el historial no se destruya; la reversión crea una nueva versión. El borrado de agregados existe a nivel de repositorio, pero `ArtifactStore` y la UI no borran historial.

## ADR-014: Almacén de artefactos con journal y reconciliación

**Estado:** Aceptada.

Los archivos son la fuente de contenido; SQLite guarda referencias y metadatos. Cada versión tiene un snapshot inmutable y el artefacto canónico se publica con `os.replace`. El orden es: temporales + `fsync`, journal, snapshot, transacción SQLite, archivo canónico, borrado del journal. La reconciliación al arrancar completa publicaciones pendientes o elimina snapshots no registrados; los archivos internos no registrados se cuarentenan, no se borran silenciosamente.

**Alternativas descartadas:** guardar el contenido en SQLite (peor portabilidad y exportación); borrar el archivo anterior antes del commit (pérdida de datos); confiar en una transacción archivo/BD inexistente sin journal.

## ADR-015: Especificación por sesión y recuperación sin IA

**Estado:** Aceptada.

`session_specifications` guarda `SpecificationState` serializado y `updated_at`, con FK y borrado en cascada. `SessionRecoveryService` lista sesiones paginadas y devuelve sesión + especificación. No hay preguntas, generación ni llamadas a proveedores: es almacenamiento y recuperación.

## ADR-016: Lockfile y CI con matriz Python

**Estado:** Aceptada.

Se genera `uv.lock` con `uv 0.13.14` y la CI sincroniza con `uv sync --frozen --extra dev` en Python 3.11–3.14, ejecutando tests, ruff, format y mypy. El workflow es la única configuración de CI y no se ha ejecutado ni publicado desde este entorno.

## ADR-017: Iteración read-only en History & Versions

**Estado:** Aceptada.

La primera UI de History es de solo lectura y compara una versión con la anterior mediante `difflib`. No se añade un editor, selección arbitraria de pares ni botón de reversión para mantener el alcance. La reversión está en `ArtifactStore` con tests y queda como pendiente de UI.

## Decisiones abiertas

- Verificación real de Reflection con una cuenta: modelo disponible, cuotas, retención y comportamiento multi-turno.
- Estrategia de streaming, tools, structured outputs y reintentos.
- Perfiles de formato de skills y compatibilidad de importación.
- Persistencia de mensajes y flujo adaptativo de entrevista (siguiente fase).
- UI de recuperación de sesiones y reversión de artefactos.
- Contratos y validación de suites.
- Integración Git, snapshots y comparación de versiones.
- Empaquetado/distribución (pipx, uv tool, ejecutable).
- Política de consentimiento y visualización del contexto enviado a proveedores.
- Checksums de migraciones y coordinación entre múltiples procesos.
