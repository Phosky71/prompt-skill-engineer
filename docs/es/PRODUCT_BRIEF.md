# Product brief

[English](../PRODUCT_BRIEF.md) | **Español**


## Visión
PSE es una aplicación TUI local que convierte ideas incompletas en artefactos de instrucciones bien especificados y mantenibles: prompts, skills y suites de skills.

No es solamente un generador de prompts. Es un entorno de ingeniería y mantenimiento de instrucciones para sistemas de IA.

## Usuarios y problema
El usuario puede tener una intención inicial vaga, una skill existente o una suite completa. Necesita convertirla en especificaciones explícitas, identificar lagunas y contradicciones, generar o mejorar artefactos y conservar el contexto entre sesiones.

## Modos principales
1. Prompt Architect: entrevista y genera prompts estructurados.
2. Skill Architect: diseña una skill desde cero.
3. Skill Optimizer: analiza y propone mejoras a una skill existente.
4. Skill Suite Architect: gestiona un conjunto de skills relacionadas, sus contratos y dependencias.
5. Project Knowledge: mantiene documentación, decisiones y restricciones asociadas a un proyecto.
6. History & Versions: consulta cambios, compara versiones y permite revertir cambios.

## Experiencia de entrevista
- Conversación adaptativa, no formulario rígido.
- La IA pregunta solo cuando la respuesta puede cambiar materialmente el resultado.
- Mantener una especificación viva y mostrar qué está confirmado, inferido, pendiente o en conflicto.
- El usuario puede pausar y reanudar sin perder contexto.
- El sistema debe distinguir hechos proporcionados por el usuario de inferencias del modelo.

## Suites
Una suite es una entidad de primera clase. Puede contener skills, contratos compartidos, convenciones, dependencias, restricciones y políticas de validación.
Una modificación debe generar un análisis de impacto: dependencias directas e indirectas, posibles incompatibilidades y pruebas afectadas.
La aprobación de una modificación de suite debe considerar el conjunto, no solo el archivo modificado.

## Principios UX
- Navegación por teclado y menús claros.
- Interfaz terminal rica mediante Textual.
- Estados y operaciones largas visibles.
- Confirmaciones explícitas para operaciones destructivas o aplicación de cambios.
- No perder trabajo ante cierre inesperado: persistencia incremental.
- Accesibilidad razonable: atajos visibles y no depender exclusivamente del color.

## Fuera del primer incremento
- Agentes autónomos complejos.
- Edición automática masiva de suites.
- Sincronización en nube o servicio web.
- Colaboración multiusuario.
- Ejecución arbitraria de código incluido en skills.
