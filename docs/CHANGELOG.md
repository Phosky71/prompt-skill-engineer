# Changelog

Todos los cambios relevantes del proyecto se documentan aquí. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado semántico.

## [Unreleased]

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
