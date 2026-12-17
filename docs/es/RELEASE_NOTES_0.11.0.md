# PSE 0.11.0 - Notas de versión

[English](../RELEASE_NOTES_0.11.0.md) | **Español**

**Versión:** 0.11.0

PSE 0.11.0 convierte el inglés en el idioma principal de la aplicación, la CLI,
el contenido generado, las plantillas y la documentación, manteniendo una
experiencia completa en español seleccionable.

## Novedades

- Catálogos JSON empaquetados (`en`/`es`) con claves estables, marcadores con
  nombre y fallback seguro a inglés que registra solo la clave, nunca los valores
  de los parámetros.
- Selección de idioma mediante `--language {en,es}`, `PSE_LANGUAGE`, `.env`,
  `pse.toml`, el perfil no secreto persistido del proveedor y los nuevos comandos
  `pse language show|set {en,es}`. Los valores inválidos fallan con un error claro
  sin cambiar el estado.
- Preguntas de entrevista, contenido generado, linters, boilerplate de exportación
  y `pse context` siguen el idioma activo; Settings muestra el idioma activo.
- Sin cambio de esquema SQLite: el contenido ya guardado no se reescribe y conserva
  su idioma original (limitación documentada; véase ADR-051).
- Documentación con inglés principal y español conservado en `docs/es/`,
  `README.es.md` y `docs/USAGE_GUIDE.md` renombrado.
- Documentación posicionada como orquestador local-first de prompts para la
  terminal, con capacidades factuales y exportación neutra al formato de
  directorios de OpenCode; las notas internas del repositorio quedan marcadas como
  internas.

## Validación

- Pruebas de paridad de catálogos y marcadores, ausencia de claves huérfanas,
  literales de interfaz estáticos, CLI y TUI headless bilingües y `pse context`
  determinista en ambos idiomas; documentación bilingüe y enlaces.
- Matriz local completa en Python 3.11–3.14: tests con cobertura ≥ 96 %, ruff,
  formato, mypy, `uv lock --check`, pip-audit, actionlint, build y twine check,
  comprobación de recursos en wheel/sdist e instalación limpia.
