# Estado del proyecto

## Identidad

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para ingeniería de prompts, creación de skills y composición de suites de
skills. El estado vive en SQLite y los artefactos son archivos normales y
editables. No es un servicio web ni depende de un agente externo para arrancar.

- Repositorio: directorio local del proyecto
- Versión: **0.8.0**
- Esquema SQLite vigente: **8**
- Lenguaje: Python **3.11–3.14**
- Comando: `pse` (`src/pse/interface/app.py:main`)

## Estado actual

La **Fase 8 — Project Knowledge** está implementada y commiteada (`8fc0b23`). Sobre las fases anteriores, la aplicación cubre:

1. Prompt Architect: entrevista, generación, linter, revisión IA, propuestas,
   aplicación atómica y exportación.
2. Skill Architect: creación de skills portables con recursos y exportación
   OpenCode.
3. Skill Optimizer: importación segura, análisis determinista + IA, propuestas,
   versionado, comparación y exportación.
4. Skill Suite Architect: suites versionadas con dependencias, contratos,
   interfaces, convenciones, validación conjunta, análisis de impacto y cambios
   coordinados todo-o-nada.
5. Project Knowledge: entradas versionadas por proyecto, enlaces, relaciones, búsqueda FTS5/alternativa, paquetes de contexto aprobados, registro de envíos, importación, obsolescencia, análisis, propuestas y exportación.
6. History & Versions: consulta de artefactos, versiones, contenido y diff.

Todas las secciones del menú principal están disponibles.

## Cambios recientes

- Commits `997856d` (codec manifiesto) y `8fc0b23` (Project Knowledge): migración 8, entradas Markdown versionadas, búsqueda y paquetes de contexto aprobados.
- Codec público de manifiesto compartido por Skill Architect, Optimizer y Suite; `except` de rollback acotados.
- El conocimiento solo llega al proveedor mediante un paquete aprobado, con vista previa, hash, enmascarado y registro de envíos.
- La especificación precargada desde conocimiento entra como inferida y las contradicciones quedan trazadas.
- Proyectos y entradas usan borrado lógico; los artefactos compartidos no se eliminan.

## Validación registrada

- **447 tests** pasados en Python 3.11, 3.12, 3.13 y 3.14; 0 fallos y 0 omitidos.
- Cobertura global: **95 %** (12959 statements, 609 missing; medida con 3.14).
- `ruff check .`, `ruff format --check .` y `mypy src` en verde.
- `uv lock --check` en verde (proyecto 0.8.0).
- Migración 8 probada desde el esquema 7 con datos.
- Smoke headless de Project Knowledge, matrices y flujos existentes.

## Trabajo activo y pendientes

- Reimportación del formato Markdown exportado de conocimiento.
- Edición masiva y visualización navegable del grafo de conocimiento.
- Reimportación de una suite exportada para reconstruir la definición.
- Eliminación de miembros de suite desde la TUI; la capa de aplicación ya la expone.
- Sincronización de pins para cambios de skill fuera de un change set.
- Catálogo, búsqueda y filtros de suites.
- Verificación real de Reflection Beam: no hay `PSE_AI_API_KEY` ni
  `REFLECTION_API_KEY` en el entorno.

## Problemas conocidos y deuda técnica

- `SuiteServiceBase` y `SuiteImpactOperations` reutilizan `_parse_manifest` y
  `_manifest` de `SkillArchitectService`; conviene extraer un codec público de
  manifiesto.
- Los tests de TUI dependen de esperas por sondeo; se ampliaron timeouts para
  reducir flakiness, pero un terminal real sigue sin cubrirse.
- `apply_change_set` concentra preparación, escritura y compensación; está
  cubierto por tests de fallo, pero es el punto más delicado del dominio.
- CI de GitHub Actions definida, no ejecutada ni publicada desde este entorno.
- Migraciones sin checksum; una migración aplicada y editada no se detecta.

## Decisiones recientes

- **ADR-031 a ADR-034:** suites versionadas, verificación determinista, rollback compensado y exportación con manifiesto.
- **ADR-035:** entradas de conocimiento como Markdown versionado en `ArtifactStore`.
- **ADR-036:** búsqueda FTS5 opcional con alternativa determinista y sin embeddings.
- **ADR-037:** paquete de contexto aprobado como única vía al proveedor.
- **ADR-038:** borrado lógico de proyectos y artefactos compartidos.
- **ADR-039:** IA de conocimiento solo con paquete aprobado.

Detalle completo en [`DECISIONS.md`](DECISIONS.md).

## Próximos pasos

1. Reimportación del formato Markdown exportado de conocimiento.
2. Reimportación y catálogo de suites.
3. Verificar Reflection Beam con una cuenta real y documentar retención/cuotas.
4. Validar la CI en un remoto autorizado.
5. Empaquetado/distribución.

## OpenCode Sessions

### 2026-12-14 — Fase 8: Project Knowledge

`opencode -s ses_d9b03ded6ffeGnGHAjePiFGRYX`

## Documentación relacionada

- [`SKILL_SUITE.md`](SKILL_SUITE.md): dominio, validación, impacto, change sets,
  exportación y TUI de suites.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): capas, arranque y persistencia.
- [`ROADMAP.md`](ROADMAP.md): fases y correspondencia con el contrato.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): puertas y resultados de validación.
- [`PENDING.md`](PENDING.md): pendientes explícitos y deuda técnica.
