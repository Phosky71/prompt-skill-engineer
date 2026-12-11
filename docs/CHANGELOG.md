# Changelog

Todos los cambios relevantes del proyecto se documentan aquí. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado semántico.

## [Unreleased]

## [0.2.0] - 2026-12-11

### Añadido

- `ArtifactStore` con archivos canónicos, snapshots inmutables, SHA-256, tamaño, autor, origen y motivo.
- Protocolo de escritura con temporales, `os.replace`, journal y reconciliación al arrancar.
- Detección de archivos ausentes/modificados y protección contra overwrite silencioso.
- Diff textual read-only y reversión como nueva versión con referencia a la versión origen.
- `Page[T]` y paginación en puertos/repositorios; `update`/`delete` de agregados.
- `SpecificationState` persistido por sesión y `SessionRecoveryService`.
- Migración 2 (columnas de versión y `session_specifications`) desde el esquema de Fase 1.
- History & Versions en la TUI: artefactos, versiones, contenido y diff, con estados vacíos y errores de integridad.
- Hook privado de Textual encapsulado en `interface/textual_compat.py`, con test de contrato y fallback.
- `uv.lock`, workflow de CI por matriz Python 3.11–3.14 y documentación de reproducibilidad.
- Script manual `scripts/create_demo_data.py` para datos de demostración aislados.
- Validación completa en Python 3.11, 3.12, 3.13 y 3.14.

### Cambiado

- Versión del proyecto a 0.2.0.
- Listados de repositorios devuelven `Page` en lugar de listas completas.
- `ArtifactVersion` añade `size_bytes`, `author` y `origin`.
- Menú: History & Versions deja de ser pendiente; el resto de módulos sigue pendiente.
- `Settings`/UI de error permiten volver desde errores de History.

### Seguridad

- Rutas de artefactos resueltas y comprobadas contra la raíz; rechazo de symlinks que escapan.
- Journals y snapshots no registrados se eliminan o cuarentenan, nunca se ejecutan.
- La UI muestra mensajes seguros; el detalle queda en el log redactado.
- El historial no se destruye: las versiones son append-only.

### Pruebas

- 192 tests pasados en cada una de las cuatro versiones de Python.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
- CI preparada, no ejecutada ni publicada.

## [0.1.0] - 2026-12-11

### Añadido

- Arquitectura modular `domain`, `application`, `infrastructure`, `intelligence`, `interface` con `bootstrap` como raíz de composición.
- Configuración Pydantic Settings con precedencia documentada, rutas multiplataforma, `SecretStr` y resumen enmascarado.
- Logging rotado a archivo, consola opt-in en `stderr` y formatter de redacción de secretos.
- Jerarquía de errores PSE, pantalla de error global en Textual y cierre limpio de SQLite.
- Modelos de dominio: `Project`, `Session`, `Artifact`, `ArtifactVersion`, `SpecificationItem` y `SpecificationState`.
- Puertos de repositorio con `Protocol` y adaptadores SQLite para proyectos, sesiones, artefactos y versiones.
- SQLite con claves foráneas, WAL, `synchronous=FULL`, transacciones `BEGIN IMMEDIATE` y migraciones versionadas idempotentes.
- Abstracción de proveedores de IA, registro, proveedor `fake` determinista y adaptador de Reflection Beam sin streaming.
- TUI con menú de siete secciones, navegación por teclado, pantallas de pendiente y Settings con secretos enmascarados.
- Tests unitarios, integración SQLite real y tests de TUI con pilot.
- Documentación de arquitectura, configuración, Reflection Beam, dominio, decisiones, roadmap, calidad y pendientes.

### Seguridad

- El proveedor por defecto es `fake`; no se realizan llamadas externas en Fase 1.
- Las claves se leen de entorno/`.env`, no se guardan en SQLite y se enmascaran en logs y pantallas.
- Las rutas de artefactos se validan para impedir escapes del directorio.
- El contenido importado se trata como datos y nunca se ejecuta.

### Pruebas

- 115 tests pasados.
- Cobertura del 94 %.
- `ruff`, `ruff format` y `mypy --strict` en verde.
