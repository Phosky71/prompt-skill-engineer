# Decisiones de arquitectura (ADR)

## ADR-001: Aplicación local de terminal

**Estado:** Aceptada.

Se construye una TUI local, no un servicio web alojado. El flujo es personal y centrado en archivos; un servicio web añadiría despliegue y operación sin una necesidad demostrada.

## ADR-002: Textual para la TUI

**Estado:** Aceptada.

Textual permite pantallas, widgets, navegación y workflows interactivos con una experiencia de terminal rica. Se fija `textual>=0.80,<2.0`; la versión validada es 1.0.0.

## ADR-003: Python 3.11 o superior

**Estado:** Aceptada.

Python ofrece el ecosistema adecuado para IA, datos estructurados y TUI. La implementación se validó en Python 3.14.10 dentro del rango permitido.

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

Los repositorios de aplicación son `Protocol` estructurales. Los adaptadores SQLite implementan esos contratos sin que el dominio importe SQLite. Se demuestran con proyectos, sesiones, artefactos y versiones, incluyendo round-trip y reconexión.

## ADR-011: Hook de errores de Textual 1.x

**Estado:** Aceptada con riesgo controlado.

Textual 1.x enruta las excepciones no controladas a `App._handle_exception`, que por defecto cierra la aplicación. Se sobrescribe para registrar el error y mostrar `ErrorScreen`. Es un hook privado; el rango `<2.0` está fijado y existe un test que lo cubre. Al actualizar a Textual 2.x habrá que revisar la API pública de errores.

## ADR-012: Alcance estricto de Fase 1 y nomenclatura de capas

**Estado:** Aceptada.

No se implementan entrevistas, generación, optimización, suites ni migración/importación. Las seis secciones funcionales muestran una pantalla de pendiente. Se conserva el nombre `interface/` del scaffold en lugar de introducir `ui/`; la documentación usa "interfaz" como término de producto. La "Fase 1: cimentación técnica" del contrato corresponde a la "Phase 0 — Repository foundation" del roadmap histórico; el motor de entrevista del roadmap pasa a ser fase posterior.

## Decisiones abiertas

- Verificación real de Reflection con una cuenta: modelo disponible, cuotas, retención y comportamiento multi-turno.
- Estrategia de streaming, tools, structured outputs y reintentos.
- Perfiles de formato de skills y compatibilidad de importación.
- Persistencia de mensajes y especificaciones de entrevista (fase siguiente).
- Contratos y validación de suites.
- Integración Git, snapshots y comparación de versiones.
- Empaquetado/distribución (pipx, uv tool, ejecutable).
- Política de consentimiento y visualización del contexto enviado a proveedores.
