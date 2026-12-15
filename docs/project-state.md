# Estado del proyecto

## Identidad

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para ingeniería de prompts, creación de skills y composición de suites de
skills. El estado vive en SQLite y los artefactos son archivos normales y
editables. No es un servicio web ni depende de un agente externo para arrancar.

- Repositorio: <https://github.com/Phosky71/prompt-skill-engineer> (**privado**)
- Versión: **0.8.1** · tag anotado **v0.8.1** (commit `2554dc7`)
- Licencia: **MIT** (Antonio Juan González-Conde Abril, 2026)
- Textual: **8.2.8** (`>=8.2.8,<9.0`)
- Esquema SQLite vigente: **8**
- Lenguaje: Python **3.11-3.14**
- Comando: `pse` (`src/pse/interface/app.py:main`)
- CI remota: **en verde** en `main` (run `49540576898`) y en el tag `v0.8.1` (run `49541230024`)

## Estado actual

La **Fase 9.1 — Licencia MIT, respaldos completos, cobertura y Textual** está implementada. La **Fase 10 — Preparación de lanzamiento y primera ejecución de CI remota** completó el repositorio privado, el `origin`, `main`, el tag anotado `v0.8.1` y la primera CI remota en verde (runs `49540576898` y `49541230024`), con acciones fijadas por SHA y correcciones de CI en Windows y Ubuntu. Quedan pendientes la publicación en PyPI/GitHub Releases, el cambio a visibilidad pública, la verificación real de Reflection sin clave y la decisión sobre el correo de autoría en el historial. Sobre las fases anteriores, la aplicación cubre:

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

- Fase 10 (remoto completado): commits `dcc267d` (CI con acciones Node 24 fijadas por SHA, runners explícitos, job `audit` con `pip-audit==2.10.1`, instalación limpia de wheel/sdist, tests de regresión, ADR-047/048 y corrección de doble carga de pantallas), `c2d3497` (`.gitattributes` LF para Windows) y `2554dc7` (esperas deterministas a workers en el test de Knowledge UI); repositorio privado `Phosky71/prompt-skill-engineer`, `origin`, `main` y tag anotado `v0.8.1`; primera CI remota en verde en `main` (`49540576898`) y en el tag (`49541230024`). Sin publicación en PyPI/GitHub Releases ni cambio de visibilidad.
- Fase 9.1 (commits locales de la sesión): licencia MIT, respaldos completos ZIP con manifiesto y restauración recuperable, compatibilidad legacy/--db-only, cobertura ≥96 %, Textual 8.2.8 y versión 0.8.1.
- Fase 9 (commits `7f2619e`, `faf835e`, `7dddaad`, `0289e01`, `9259c72`, `ada592e`, `0306e08`): `pse doctor`, backups de base, recursos empaquetados, instalación limpia, estabilidad de tests, CI endurecida y documentación de usuario.
- Corrección de una carrera real en Project Knowledge: recargas concurrentes dejaban el listado sin selección y Archivar/Eliminar inertes.
- La suite pasa de 167–191 s seriales a 38–70 s con 4 workers y orden aleatorio.
- El conocimiento solo llega al proveedor mediante un paquete aprobado, con vista previa, hash, enmascarado y registro de envíos.
- Proyectos y entradas usan borrado lógico; los artefactos compartidos no se eliminan.

## Validación registrada

- **567 tests** pasados en Python 3.11, 3.12, 3.13 y 3.14; 0 fallos y 0 omitidos.
- Cobertura global: **96,11 %** (14241 statements, 554 missing; medida con 3.14).
- `ruff check .`, `ruff format --check .` y `mypy src` en verde.
- `uv lock --check` en verde (proyecto 0.8.1, Textual 8.2.8).
- Estabilidad de Fase 10: 19 ejecuciones con orden aleatorio y 4 workers, 0 fallos (567 tests por ejecución).
- Migraciones desde cada esquema 1–8 con integridad y claves foráneas; rechazo de esquema futuro y corrupción.
- Wheel y sdist (con `LICENSE` en `.dist-info/licenses/LICENSE` y sdist) instalados limpiamente en 3.11–3.14, con smoke headless y `pse doctor`.
- Respaldos completos: ida y vuelta con datos de todas las fases, 40 tests de respaldo (ida y vuelta y adversariales), volumen de 1.000 artefactos, concurrencia, zip-slip/zip bombs, esquema futuro y recuperación de interrupción.
- `pip-audit` (2.10.1) sin vulnerabilidades conocidas; `actionlint 1.7.12` sin errores.
- Workflow de CI con acciones fijadas por SHA, runners explícitos, job de auditoría y smoke de wheel/sdist; `tests/test_ci_workflow.py` y empaquetado en verde.
- CI remota en repositorio privado: **verde** en `main` (run `49540576898`) y en el tag `v0.8.1` (run `49541230024`), con matriz Linux/Windows/macOS × Python 3.11-3.14 (12/12), audit, build y clean-install (12/12); `reflection` omitido por ser opt-in.

## Trabajo activo y pendientes

- Reimportación del formato Markdown exportado de conocimiento.
- Edición masiva y visualización navegable del grafo de conocimiento.
- Reimportación de una suite exportada para reconstruir la definición.
- Eliminación de miembros de suite desde la TUI; la capa de aplicación ya la expone.
- Sincronización de pins para cambios de skill fuera de un change set.
- Catálogo, búsqueda y filtros de suites.
- Verificación real de Reflection Beam: no hay `PSE_AI_API_KEY` ni
  `REFLECTION_API_KEY` en el entorno.
- Publicación en PyPI/GitHub Releases y cambio a visibilidad pública: sin
  autorización; el repositorio permanece privado y sin workflow de publicación.
- Decisión sobre el correo de autoría `ceo@operiasystems.com` presente en el
  historial antes de un eventual cambio a visibilidad pública; no se reescribe
  historial publicado sin autorización expresa.

## Problemas conocidos y deuda técnica

- `apply_change_set` concentra preparación, escritura y compensación; está
  cubierto por tests de fallo, pero es el punto más delicado del dominio.
- CI de GitHub Actions ejecutada en remoto en verde (runs `49540576898` y
  `49541230024`); los runners explícitos pueden requerir actualización cuando
  GitHub retire `ubuntu-24.04`, `windows-2025` o `macos-15`.
- Migraciones sin checksum; una migración aplicada y editada no se detecta.
- El cifrado de respaldos y el salvamento de un estado actual ya inconsistente quedan fuera de alcance (documentados en `PENDING.md`).

## Decisiones recientes

- **ADR-031 a ADR-034:** suites versionadas, verificación determinista, rollback compensado y exportación con manifiesto.
- **ADR-035:** entradas de conocimiento como Markdown versionado en `ArtifactStore`.
- **ADR-036:** búsqueda FTS5 opcional con alternativa determinista y sin embeddings.
- **ADR-037:** paquete de contexto aprobado como única vía al proveedor.
- **ADR-038:** borrado lógico de proyectos y artefactos compartidos.
- **ADR-039:** IA de conocimiento solo con paquete aprobado.
- **ADR-040:** backup consistente con la API de SQLite antes de migrar.
- **ADR-041:** versión única y recursos empaquetados con Hatchling.
- **ADR-042:** estabilidad por causa raíz, orden aleatorio y paralelización.
- **ADR-043:** diagnóstico de solo lectura y reparación explícita.
- **ADR-044:** licencia MIT.
- **ADR-045:** respaldo completo ZIP con manifiesto y restauración recuperable.
- **ADR-046:** actualización a Textual 8.2.8 con shim de tests.
- **ADR-047:** acciones de CI fijadas por SHA, runners explícitos y auditoría en CI.
- **ADR-048:** evitar la doble carga inicial al reanudar pantallas en Textual 8.

Detalle completo en [`DECISIONS.md`](DECISIONS.md).

## Próximos pasos

1. Decidir y autorizar la publicación en PyPI/GitHub Releases y el cambio de visibilidad a pública; el repositorio sigue privado.
2. Antes de hacer público el repositorio, decidir sobre el correo de autoría `ceo@operiasystems.com` en el historial (sin reescribirlo sin autorización expresa).
3. Verificar Reflection Beam con una cuenta real y documentar retención/cuotas.
4. Reimportación del Markdown exportado y de suites; catálogo y filtros.
5. Firma de binarios e instaladores nativos, solo si el producto lo requiere.

## OpenCode Sessions

### 2026-12-14 — Fase 8: Project Knowledge

`opencode -s ses_d9b03ded6ffeGnGHAjePiFGRYX`

### 2026-12-14 — Fase 9: Endurecimiento y preparación de lanzamiento

Sesión activa de OpenCode; commits locales sin push.

### 2026-12-15 — Fase 10: Preparación de lanzamiento y CI remota

`opencode -s ses_d9b03ded6ffeGnGHAjePiFGRYX` (remoto privado, tag `v0.8.1` y CI remota en verde; publicación pendiente de autorización).

## Documentación relacionada

- [`SKILL_SUITE.md`](SKILL_SUITE.md): dominio, validación, impacto, change sets,
  exportación y TUI de suites.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): capas, arranque y persistencia.
- [`ROADMAP.md`](ROADMAP.md): fases y correspondencia con el contrato.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): puertas y resultados de validación.
- [`PENDING.md`](PENDING.md): pendientes explícitos y deuda técnica.
