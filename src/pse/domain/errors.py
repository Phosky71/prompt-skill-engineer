"""Application error hierarchy.

Technical messages are for logs; ``user_message`` is the safe, concise text
that the TUI may show to the user. Neither must contain credentials.
"""

from __future__ import annotations

from typing import ClassVar

from pse.domain.i18n import t


class PSEError(Exception):
    """Base class for every expected PSE failure."""

    default_user_message_key: ClassVar[str] = "errors.p_s_e_error.default"

    def __init__(self, message: str, *, user_message: str | None = None) -> None:
        super().__init__(message)
        self._user_message = user_message or t(self.default_user_message_key)

    @property
    def user_message(self) -> str:
        """Return a message suitable for the terminal interface."""
        return self._user_message


class ConfigurationError(PSEError):
    """Configuration is missing, invalid or inconsistent."""

    default_user_message_key: ClassVar[str] = "errors.configuration_error.default"


class PersistenceError(PSEError):
    """Local persistence failed."""

    default_user_message_key: ClassVar[str] = "errors.persistence_error.default"


class MigrationError(PersistenceError):
    """The database schema could not be created or upgraded safely."""

    default_user_message_key: ClassVar[str] = "errors.migration_error.default"


class DuplicateEntityError(PersistenceError):
    """An entity with the same identity or unique fields already exists."""

    default_user_message_key: ClassVar[str] = "errors.duplicate_entity_error.default"


class DomainValidationError(PSEError):
    """A domain rule rejected an operation."""

    default_user_message_key: ClassVar[str] = "errors.domain_validation_error.default"


class ArtifactPathError(DomainValidationError, ValueError):
    """An artifact path is unsafe or escapes the configured root."""

    default_user_message_key: ClassVar[str] = "errors.artifact_path_error.default"


class ArtifactNotFoundError(PSEError):
    """A requested artifact or version does not exist."""

    default_user_message_key: ClassVar[str] = "errors.artifact_not_found_error.default"


class SessionNotFoundError(PSEError):
    """A requested session does not exist."""

    default_user_message_key: ClassVar[str] = "errors.session_not_found_error.default"


class ArtifactConflictError(PSEError):
    """Creating an artifact would overwrite an existing file."""

    default_user_message_key: ClassVar[str] = "errors.artifact_conflict_error.default"


class ArtifactIntegrityError(PSEError):
    """A stored file is missing, unreadable or differs from its metadata."""

    default_user_message_key: ClassVar[str] = "errors.artifact_integrity_error.default"


class InterviewError(PSEError):
    """Base class for adaptive interview failures."""

    default_user_message_key: ClassVar[str] = "errors.interview_error.default"


class InterviewModelError(InterviewError):
    """The provider returned unusable structured output."""

    default_user_message_key: ClassVar[str] = "errors.interview_model_error.default"


class InterviewValidationError(InterviewError):
    """A proposed update violates deterministic interview rules."""

    default_user_message_key: ClassVar[str] = "errors.interview_validation_error.default"


class InterviewStateError(InterviewError):
    """The interview is missing, closed or in an invalid state."""

    default_user_message_key: ClassVar[str] = "errors.interview_state_error.default"


class PromptError(PSEError):
    """Base class for prompt generation and optimization failures."""

    default_user_message_key: ClassVar[str] = "errors.prompt_error.default"


class PromptStateError(PromptError):
    """The prompt workflow is missing or in an invalid state."""

    default_user_message_key: ClassVar[str] = "errors.prompt_state_error.default"


class PromptValidationError(PromptError):
    """A prompt proposal violates deterministic rules."""

    default_user_message_key: ClassVar[str] = "errors.prompt_validation_error.default"


class PromptModelError(PromptError):
    """The provider returned unusable structured output for a prompt task."""

    default_user_message_key: ClassVar[str] = "errors.prompt_model_error.default"


class SkillOptimizerError(PSEError):
    """Base class for imported skill optimization failures."""

    default_user_message_key: ClassVar[str] = "errors.skill_optimizer_error.default"


class SkillImportError(SkillOptimizerError):
    """An imported skill is unsafe, malformed or exceeds configured limits."""

    default_user_message_key: ClassVar[str] = "errors.skill_import_error.default"


class SuiteError(PSEError):
    """A skill suite is invalid, missing or cannot be applied."""

    default_user_message_key: ClassVar[str] = "errors.suite_error.default"


class KnowledgeError(PSEError):
    """Project knowledge is invalid, missing or cannot complete an operation."""

    default_user_message_key: ClassVar[str] = "errors.knowledge_error.default"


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

    default_user_message_key: ClassVar[str] = "errors.context_error.default"


class ContextPathNotFoundError(ContextError):
    """The requested project context path does not exist."""

    default_user_message_key: ClassVar[str] = "errors.context_path_not_found_error.default"


class ContextNotDirectoryError(ContextError):
    """The requested project context path is not a directory."""

    default_user_message_key: ClassVar[str] = "errors.context_not_directory_error.default"


class ContextPermissionError(ContextError):
    """The process lacks permissions to read the project or write the output."""

    default_user_message_key: ClassVar[str] = "errors.context_permission_error.default"


class ContextOutputExistsError(ContextError):
    """The output file already exists and --force was not provided."""

    default_user_message_key: ClassVar[str] = "errors.context_output_exists_error.default"


class ContextOutputWriteError(ContextError):
    """The output file could not be written."""

    default_user_message_key: ClassVar[str] = "errors.context_output_write_error.default"


class PromptArtifactEditedError(PromptError):
    """The canonical prompt file was edited outside the application."""

    default_user_message_key: ClassVar[str] = "errors.prompt_artifact_edited_error.default"


class ProviderError(PSEError):
    """Base class for AI provider failures."""

    default_user_message_key: ClassVar[str] = "errors.provider_error.default"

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

    default_user_message_key: ClassVar[str] = "errors.provider_configuration_error.default"


class ProviderAuthenticationError(ProviderError):
    """The provider rejected the credentials."""

    default_user_message_key: ClassVar[str] = "errors.provider_authentication_error.default"


class ProviderRateLimitError(ProviderError):
    """The provider asked the client to slow down."""

    default_user_message_key: ClassVar[str] = "errors.provider_rate_limit_error.default"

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

    default_user_message_key: ClassVar[str] = "errors.provider_request_error.default"


class ProviderResponseError(ProviderError):
    """The provider returned an unreadable or unsuccessful response."""

    default_user_message_key: ClassVar[str] = "errors.provider_response_error.default"


class ProviderCapabilityUnavailableError(ProviderError):
    """The provider does not implement an optional capability (for example /models)."""

    default_user_message_key: ClassVar[str] = "errors.provider_capability_unavailable_error.default"


class ProviderTimeoutError(ProviderError):
    """The provider did not answer within the configured timeout."""

    default_user_message_key: ClassVar[str] = "errors.provider_timeout_error.default"


class CredentialStoreError(ConfigurationError):
    """The system credential store is unavailable, insecure or failed."""

    default_user_message_key: ClassVar[str] = "errors.credential_store_error.default"


class ProviderNetworkError(ProviderError):
    """The provider could not be reached."""

    default_user_message_key: ClassVar[str] = "errors.provider_network_error.default"
