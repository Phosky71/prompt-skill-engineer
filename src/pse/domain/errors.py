"""Application error hierarchy.

Technical messages are for logs; ``user_message`` is the safe, concise text
that the TUI may show to the user. Neither must contain credentials.
"""

from __future__ import annotations


class PSEError(Exception):
    """Base class for every expected PSE failure."""

    default_user_message = "Ha ocurrido un error inesperado. Revisa el registro de PSE."

    def __init__(self, message: str, *, user_message: str | None = None) -> None:
        super().__init__(message)
        self._user_message = user_message or self.default_user_message

    @property
    def user_message(self) -> str:
        """Return a message suitable for the terminal interface."""
        return self._user_message


class ConfigurationError(PSEError):
    """Configuration is missing, invalid or inconsistent."""

    default_user_message = (
        "La configuración no es válida. Revisa las opciones y vuelve a intentarlo."
    )


class PersistenceError(PSEError):
    """Local persistence failed."""

    default_user_message = "No se pudo acceder a los datos locales de PSE."


class MigrationError(PersistenceError):
    """The database schema could not be created or upgraded safely."""

    default_user_message = (
        "No se pudo preparar la base de datos. El detalle está en el registro de PSE."
    )


class DuplicateEntityError(PersistenceError):
    """An entity with the same identity or unique fields already exists."""

    default_user_message = "El elemento ya existe y no se puede duplicar."


class DomainValidationError(PSEError):
    """A domain rule rejected an operation."""

    default_user_message = "Los datos proporcionados no son válidos."


class ArtifactPathError(DomainValidationError, ValueError):
    """An artifact path is unsafe or escapes the configured root."""

    default_user_message = "La ruta del artefacto no es válida o sale del directorio permitido."


class ArtifactNotFoundError(PSEError):
    """A requested artifact or version does not exist."""

    default_user_message = "El artefacto o la versión solicitada no existe."


class SessionNotFoundError(PSEError):
    """A requested session does not exist."""

    default_user_message = "La sesión solicitada no existe."


class ArtifactConflictError(PSEError):
    """Creating an artifact would overwrite an existing file."""

    default_user_message = "Ya existe un archivo en la ruta del artefacto."


class ArtifactIntegrityError(PSEError):
    """A stored file is missing, unreadable or differs from its metadata."""

    default_user_message = (
        "El archivo del artefacto no coincide con su registro o ha sido modificado "
        "fuera de PSE. No se ha sobrescrito nada."
    )


class InterviewError(PSEError):
    """Base class for adaptive interview failures."""

    default_user_message = "La entrevista no pudo continuar."


class InterviewModelError(InterviewError):
    """The provider returned unusable structured output."""

    default_user_message = (
        "El proveedor no devolvió una respuesta válida para la entrevista. "
        "El turno del usuario se ha conservado para reintentar."
    )


class InterviewValidationError(InterviewError):
    """A proposed update violates deterministic interview rules."""

    default_user_message = "La propuesta del modelo no respeta las reglas de la especificación."


class InterviewStateError(InterviewError):
    """The interview is missing, closed or in an invalid state."""

    default_user_message = "La sesión de entrevista no está disponible o ya está cerrada."


class PromptError(PSEError):
    """Base class for prompt generation and optimization failures."""

    default_user_message = "La operación sobre el prompt no pudo completarse."


class PromptStateError(PromptError):
    """The prompt workflow is missing or in an invalid state."""

    default_user_message = "La generación de prompt no está disponible o está cerrada."


class PromptValidationError(PromptError):
    """A prompt proposal violates deterministic rules."""

    default_user_message = "La propuesta de prompt no respeta las reglas establecidas."


class PromptModelError(PromptError):
    """The provider returned unusable structured output for a prompt task."""

    default_user_message = (
        "El proveedor no devolvió una respuesta válida para el prompt. "
        "Puedes reintentar sin perder el trabajo."
    )


class SkillOptimizerError(PSEError):
    """Base class for imported skill optimization failures."""

    default_user_message = "La operación sobre la skill importada no pudo completarse."


class SkillImportError(SkillOptimizerError):
    """An imported skill is unsafe, malformed or exceeds configured limits."""

    default_user_message = (
        "La skill no se pudo importar. Revisa el informe de importación y los límites."
    )


class SuiteError(PSEError):
    """A skill suite is invalid, missing or cannot be applied."""

    default_user_message = "La suite de skills no pudo completar la operación."


class KnowledgeError(PSEError):
    """Project knowledge is invalid, missing or cannot complete an operation."""

    default_user_message = "El conocimiento del proyecto no pudo completar la operación."


class KnowledgeValidationError(KnowledgeError):
    """Knowledge input failed deterministic validation."""


class KnowledgeNotFoundError(KnowledgeError):
    """A knowledge entity or referenced target does not exist."""


class KnowledgePrivacyError(KnowledgeError):
    """A provider send was blocked by the knowledge privacy policy."""


class KnowledgeImportError(KnowledgeError):
    """Documentation import failed or produced an invalid report."""


class KnowledgeExportError(KnowledgeError):
    """Knowledge export could not be published or verified."""


class ContextError(PSEError):
    """Read-only project context generation failed."""

    default_user_message = "No se pudo generar el contexto del proyecto."


class ContextPathNotFoundError(ContextError):
    """The requested project context path does not exist."""

    default_user_message = "La ruta indicada no existe."


class ContextNotDirectoryError(ContextError):
    """The requested project context path is not a directory."""

    default_user_message = "La ruta indicada no es un directorio."


class ContextPermissionError(ContextError):
    """The process lacks permissions to read the project or write the output."""

    default_user_message = "No se pudo leer o escribir por falta de permisos."


class ContextOutputExistsError(ContextError):
    """The output file already exists and --force was not provided."""

    default_user_message = "El archivo de salida ya existe. Usa --force para sobrescribirlo."


class ContextOutputWriteError(ContextError):
    """The output file could not be written."""

    default_user_message = "No se pudo escribir el archivo de salida."


class PromptArtifactEditedError(PromptError):
    """The canonical prompt file was edited outside the application."""

    default_user_message = (
        "El prompt fue editado fuera de la aplicación. Adopta la edición como "
        "nueva versión o resuelve el conflicto antes de continuar."
    )


class ProviderError(PSEError):
    """Base class for AI provider failures."""

    default_user_message = "El proveedor de IA no pudo completar la solicitud."

    def __init__(
        self,
        message: str,
        *,
        user_message: str | None = None,
        provider: str | None = None,
        request_id: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message, user_message=user_message)
        self.provider = provider
        self.request_id = request_id
        self.status_code = status_code


class ProviderConfigurationError(ProviderError, ConfigurationError):
    """The selected provider cannot be constructed from the current settings."""

    default_user_message = (
        "El proveedor de IA no está configurado correctamente. Revisa la configuración."
    )


class ProviderAuthenticationError(ProviderError):
    """The provider rejected the credentials."""

    default_user_message = "La autenticación con el proveedor de IA falló. Revisa la clave de API."


class ProviderRateLimitError(ProviderError):
    """The provider asked the client to slow down."""

    default_user_message = (
        "El proveedor de IA ha limitado las solicitudes. Inténtalo de nuevo más tarde."
    )

    def __init__(
        self,
        message: str,
        *,
        user_message: str | None = None,
        provider: str | None = None,
        request_id: str | None = None,
        status_code: int | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(
            message,
            user_message=user_message,
            provider=provider,
            request_id=request_id,
            status_code=status_code,
        )
        self.retry_after_seconds = retry_after_seconds


class ProviderRequestError(ProviderError):
    """The provider rejected the request."""

    default_user_message = "La solicitud al proveedor de IA no es válida."


class ProviderResponseError(ProviderError):
    """The provider returned an unreadable or unsuccessful response."""

    default_user_message = (
        "El proveedor de IA devolvió una respuesta no válida. El detalle está en el registro."
    )


class ProviderCapabilityUnavailableError(ProviderError):
    """The provider does not implement an optional capability (for example /models)."""

    default_user_message = "El proveedor no ofrece la función opcional solicitada; se omite."


class ProviderTimeoutError(ProviderError):
    """The provider did not answer within the configured timeout."""

    default_user_message = "El proveedor de IA tardó demasiado en responder. Inténtalo de nuevo."


class CredentialStoreError(ConfigurationError):
    """The system credential store is unavailable, insecure or failed."""

    default_user_message = "No se pudo acceder al almacén de credenciales del sistema."


class ProviderNetworkError(ProviderError):
    """The provider could not be reached."""

    default_user_message = (
        "No se pudo conectar con el proveedor de IA. Comprueba la red y la configuración."
    )
