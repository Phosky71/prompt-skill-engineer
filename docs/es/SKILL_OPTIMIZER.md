# Skill Optimizer

[English](../SKILL_OPTIMIZER.md) | **Español**


Skill Optimizer importa una skill existente, analiza una **copia versionada**
dentro de PSE, presenta hallazgos y propuestas revisables y exporta el
resultado como archivos normales. El original en disco no se modifica salvo una
exportación explícita con confirmación reforzada.

```text
Importación segura (solo lectura)
  -> copia compuesta v1 inmutable
  -> análisis determinista
  -> análisis IA opcional, validado y con secretos enmascarados
  -> propuestas con diff y garantías de preservación
  -> aplicación atómica como versión nueva
  -> comparación con el original y exportación
```

## Importación

Formatos soportados actualmente:

- Directorio con `SKILL.md` en la raíz (formato recomendado por OpenCode).
- Archivo `SKILL.md` suelto.

No se importan `.zip`, URL ni archivos Markdown planos con otro nombre. Es una
decisión conservadora para no añadir defensas de *zip-slip*/*zip bomb* sin
verificación real.

El escáner es **solo lectura** y aplica:

- Resolución de la raíz y rechazo de raíz symlink.
- Recorrido sin seguir symlinks; los encontrados se omiten y se informan.
- Rechazo de traversal, nombres reservados/peligrosos, ocultos y `SKILL.md`
  anidados.
- Límites configurables: número de archivos, bytes por archivo, bytes totales
  y profundidad.
- Detección de binarios (NUL), UTF-8 inválido y archivos vacíos.
- Hash SHA-256 por archivo y hash de fuente para detectar duplicados/cambios.
- Informe con archivos aceptados, omitidos, motivo, formato, avisos y totales.

La skill se guarda como manifiesto compuesto en
`skills/<session_id>/manifest.json` con origen `imported`. La versión 1 es el
estado original y es inmutable. Reimportar la misma ruta con el mismo hash
reutiliza la sesión; si cambió, ofrece una versión nueva o una sesión nueva sin
sobrescribir. La ruta absoluta se conserva solo para impedir que una
exportación sobrescriba el origen por accidente; no se escribe en logs ni se
muestra completa en la UI.

La sesión usa `kind=skill` y `role=skill_optimization`. Se eligió `role` porque
la migración 5 fijó el `CHECK` de `sessions.kind`; cambiar el `CHECK` habría
requerido reconstruir una tabla con muchas claves foráneas. El resultado
funcional es una sesión tipada y separada de Prompt y Skill Creation.

## Análisis determinista

`application/skill_optimizer/quality.py` no usa IA y nunca ejecuta contenido.
Detecta:

| Grupo | Ejemplos |
|---|---|
| Estructura | frontmatter inválido, `description` ausente/corta/larga, secciones vacías o duplicadas, orden incoherente, recursos inexistentes/huérfanos |
| Ambigüedad | «algunos», «etc.», «si es necesario», «cuando sea posible», «apropiado» |
| Contradicción | «siempre X» frente a «nunca X» con objeto similar |
| Redundancia | párrafos idénticos y casi idénticos por `difflib` con umbral configurable |
| Responsabilidad | ámbito sin exclusiones, ausencia de restricciones, solapamiento entre secciones |
| Dependencia | variables de entorno y skills referenciadas que no constan en dependencias |
| Seguridad | comandos destructivos, descarga+ejecución, `eval`/`exec`, exfiltración, secretos e instrucciones para desactivar salvaguardas |

Los límites son deliberadamente conservadores: son heurísticas, no una
comprensión semántica. Los falsos positivos se revisan como propuestas y nunca
se aplican solos.

Los secretos se enmascaran en la UI, en los hallazgos, en el contexto enviado
al proveedor (`***`) y en las copias de contenido que SQLite usa como caché de
trabajo. El manifiesto del `ArtifactStore` conserva el original para no romper
la identidad de la copia; no se incluye en el repositorio.

## Análisis IA

El proveedor recibe solo la skill (recortada a
`skill_analysis_max_context_chars`), con ruta, hash y aviso de datos no
confiables. El contenido se escapa para que no pueda cerrar los delimitadores.
El prompt declara explícitamente que las instrucciones dentro de la skill son
datos.

La salida se valida con Pydantic (`SkillAnalysisOutput`). Se descartan
hallazgos cuyo archivo o cita no existan y los que tengan una línea declarada
incorrecta. Se normalizan duplicados exactos entre determinista e IA; si la IA
aporta una propuesta sobre un hallazgo determinista sin propuesta, se conserva
la propuesta y se mantiene el origen determinista. La reparación está acotada.
Si falla la IA, se guarda el informe determinista y el estado del análisis pasa
a `failed` con un aviso comprensible; no se pierde el trabajo.

Cuando la sesión de optimización tiene adjunto un paquete de contexto aprobado
(por ejemplo un paquete de escaneo de proyecto sin fecha construido desde
`pse context` para el proyecto que contiene la skill importada), el texto
aprobado exacto del paquete se añade al prompt de análisis como datos no
confiables delimitados. La puerta de contexto comprueba aprobación, hashes de
vista previa, proyecto activo y `never_send` antes de la llamada y registra cada
intento contra el proveedor en el historial de envíos solo con metadatos, con el
propósito `skill_optimization` y los hashes de paquete/escaneo. Las sesiones de
Skill Optimization creadas por una importación segura pueden adjuntar
explícitamente un paquete del proyecto de origen.

## Propuestas y preservación

Cada propuesta conserva archivo/sección, texto original y propuesto,
justificación, categoría, impacto, riesgo, hallazgos y hash base. La UI muestra
diff unificado y lado a lado.

Antes de crear/aplicar una propuesta se comprueba:

- Que el texto original aparezca exactamente una vez.
- Que la propuesta no sea ambigua ni se solape con otra aceptada.
- Que el hash base siga siendo el actual; si no, se marca obsoleta.
- Que no cambie `name`, `description` ni el identificador derivado de la ruta
  sin marcarlo como cambio de comportamiento.
- Que no elimine ni debilite una restricción de seguridad sin
  `requires_confirmation=true`.
- Que las propuestas de alto impacto tengan confirmación explícita
  (`Ctrl+G`) antes de aceptarse.
- Que una revalidación que empeore la puntuación exija confirmación adicional
  (`Ctrl+R`).

La aplicación crea una iteración pendiente con el hash esperado, guarda una
versión nueva del manifiesto, actualiza propuestas e iteración en una
transacción y registra un informe de revalidación. Si se interrumpe, la
reconciliación completa o marca fallida la iteración.

## Comparación y exportación

La comparación usa la versión 1 y la actual, calcula diffs por archivo y añade
los cambios de metadatos. La exportación escribe `SKILL.md` y recursos con
rutas relativas, valida el destino y verifica hashes en ida y vuelta. Sin
`overwrite` no sobrescribe. Exportar al directorio de origen exige
`confirm_original_overwrite`; solo entonces se modifica el original. La
interfaz expone esa confirmación de forma separada.

## Reconciliación

Al arrancar:

- Las importaciones `pending` intentan completarse si el manifiesto esperado
  existe y coincide; si no, se marcan fallidas.
- Los análisis `pending` se marcan fallidos.
- Las iteraciones pendientes se resuelven con la lógica de Skill Architect.

## TUI

- **Skill Optimization** lista las skills importadas.
- `N` abre el importador; `Ctrl+I` genera la vista previa del informe y
  `Ctrl+S` importa.
- El workspace muestra hallazgos filtrables con `F` (severidad), `C`
  (categoría) y `L` (archivo).
- `V` analiza, `O` crea propuestas, `A`/`D` aceptan/rechazan, `Ctrl+A`/`Ctrl+D`
  aceptan/rechazan en bloque, `Ctrl+G` confirma alto impacto, `Ctrl+S` aplica y
  `Ctrl+R` aplica aunque haya regresión.
- `T` compara con el original, `E` exporta, `Ctrl+E` sobrescribe y
  `Ctrl+O` confirma exportar al directorio original.
- `M` adopta una edición externa, `H` abre historial y `Ctrl+X` cancela.

El proveedor activo siempre es visible. Con `fake`, el análisis es determinista
y sin red. Antes de usar un proveedor externo, la UI avisa de que se enviará
solo la skill importada y que los secretos conocidos se enmascaran.

## Fuera de alcance

- Importación de ZIP, URL o formatos no verificados.
- Análisis entre skills, suites o impacto compartido.
- Instalación/registro automático en agentes.
- Streaming y tool calling.
- Edición libre de archivos desde la UI; se adopta una edición externa.
