# Estado del proyecto

## Identidad

**Prompt & Skill Engineer (PSE)** es una aplicación local de terminal (TUI)
para ingeniería de prompts, creación de skills y composición de suites de
skills. El estado vive en SQLite y los artefactos son archivos normales y
editables. No es un servicio web ni depende de un agente externo para arrancar.

- Repositorio: `C:\Trabajo\Operia\prompt-skill-engineer`
- Versión: **0.7.0**
- Esquema SQLite vigente: **7**
- Lenguaje: Python **3.11–3.14**
- Comando: `pse` (`src/pse/interface/app.py:main`)

## Estado actual

La **Fase 7 — Skill Suite Architect** está implementada y commiteada
(`574371e`). Sobre las fases anteriores, la aplicación ya cubre:

1. Prompt Architect: entrevista, generación, linter, revisión IA, propuestas,
   aplicación atómica y exportación.
2. Skill Architect: creación de skills portables con recursos y exportación
   OpenCode.
3. Skill Optimizer: importación segura, análisis determinista + IA, propuestas,
   versionado, comparación y exportación.
4. Skill Suite Architect: suites versionadas con dependencias, contratos,
   interfaces, convenciones, validación conjunta, análisis de impacto y cambios
   coordinados todo-o-nada.
5. History & Versions: consulta de artefactos, versiones, contenido y diff.

**Project Knowledge** sigue pendiente y se muestra como `PendingScreen`.

## Cambios recientes

- Commit `574371e`: dominio, aplicación, persistencia, migración 7, TUI y tests
  de Skill Suite Architect; versión 0.7.0.
- Commit `20ada5f`: documentación de la Fase 6.
- La suite se persiste como definición JSON canónica y versiones inmutables.
- La validación y el veredicto son deterministas; la IA solo sugiere y añade
  hallazgos filtrados.
- La exportación produce `<destino>/<skill-id>/SKILL.md` y `pse-suite.json`.
- Un change set aplica versiones de skill y actualiza la suite; ante un fallo
  tardío restaura la suite, elimina la versión nueva y devuelve las propuestas a
  `accepted`.

## Validación registrada

- **390 tests** pasados en Python 3.11, 3.12, 3.13 y 3.14; 0 fallos y 0 omitidos.
- Cobertura global: **95 %** (9868 statements, 449 missing; medida con 3.14).
- `ruff check .`, `ruff format --check .` y `mypy src` en verde.
- `uv lock --check` en verde (proyecto 0.7.0).
- Migración 7 probada desde el esquema 6 con datos.
- Smoke headless de la TUI de suites y del resto de flujos.

## Trabajo activo y pendientes

- **Project Knowledge**: conocimiento por proyecto, lifecycle y trazabilidad.
- Reimportación de una suite exportada para reconstruir la definición.
- Eliminación de miembros desde la TUI; la capa de aplicación ya la expone.
- Formularios estructurados para miembros, dependencias y contratos; el editor
  actual usa JSON validado.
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

- **ADR-031:** suites como definiciones JSON versionadas, no como un `SKILL.md`
  especial.
- **ADR-032:** verificación conjunta determinista; la IA no emite el veredicto.
- **ADR-033:** cambios coordinados con rollback compensado y reconciliación.
- **ADR-034:** exportación con `pse-suite.json` fuera de las skills.

Detalle completo en [`DECISIONS.md`](DECISIONS.md).

## Próximos pasos

1. Implementar Project Knowledge por proyecto con lifecycle y trazabilidad.
2. Reimportación y catálogo de suites.
3. Extraer el codec de manifiesto de Skill Architect para eliminar el
   acoplamiento privado.
4. Verificar Reflection Beam con una cuenta real y documentar retención/cuotas.
5. Validar la CI en un remoto autorizado.

## OpenCode Sessions

### 2026-12-14 — Fase 7: Skill Suite Architect

`opencode -s ses_d9b03ded6ffeGnGHAjePiFGRYX`

## Documentación relacionada

- [`SKILL_SUITE.md`](SKILL_SUITE.md): dominio, validación, impacto, change sets,
  exportación y TUI de suites.
- [`ARCHITECTURE.md`](ARCHITECTURE.md): capas, arranque y persistencia.
- [`ROADMAP.md`](ROADMAP.md): fases y correspondencia con el contrato.
- [`QUALITY_GATES.md`](QUALITY_GATES.md): puertas y resultados de validación.
- [`PENDING.md`](PENDING.md): pendientes explícitos y deuda técnica.
