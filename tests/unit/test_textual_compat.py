from __future__ import annotations

import pytest

from pse.interface import textual_compat
from pse.interface.textual_compat import (
    PRIVATE_HOOK_NAME,
    TextualErrorBoundary,
    TextualHookContractError,
    validate_textual_hook,
)


def test_textual_private_hook_contract_is_explicit() -> None:
    try:
        validate_textual_hook()
    except TextualHookContractError as error:
        pytest.fail(str(error))


def test_contract_detects_missing_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    class ChangedApp:
        pass

    monkeypatch.setattr(textual_compat, "App", ChangedApp)
    with pytest.raises(TextualHookContractError, match="missing"):
        validate_textual_hook()


def test_contract_detects_wrong_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    class ChangedApp:
        def _handle_exception(self) -> None:
            return None

    monkeypatch.setattr(textual_compat, "App", ChangedApp)
    with pytest.raises(TextualHookContractError, match="signature"):
        validate_textual_hook()


def test_boundary_reports_missing_hook_as_fallback() -> None:
    boundary = TextualErrorBoundary(lambda error: None)
    assert boundary.install(object()) is False


def test_boundary_installs_and_handles() -> None:
    handled: list[Exception] = []

    class FakeApp:
        def _handle_exception(self, error: Exception) -> None:
            raise AssertionError("original hook should not run")

    app = FakeApp()
    boundary = TextualErrorBoundary(handled.append)
    assert boundary.install(app) is True
    error = RuntimeError("boom")
    hook = getattr(app, PRIVATE_HOOK_NAME)
    assert callable(hook)
    hook(error)
    assert handled == [error]


def test_boundary_panics_if_handler_fails() -> None:
    panicked: list[str] = []

    class FakeApp:
        def _handle_exception(self, error: Exception) -> None:
            return None

        def panic(self, message: str) -> None:
            panicked.append(message)

    app = FakeApp()

    def broken_handler(error: Exception) -> None:
        del error
        raise RuntimeError("handler failed")

    boundary = TextualErrorBoundary(broken_handler)
    assert boundary.install(app) is True
    hook = getattr(app, PRIVATE_HOOK_NAME)
    assert callable(hook)
    hook(RuntimeError("boom"))
    assert panicked


def test_private_hook_name_is_the_single_coupling_point() -> None:
    assert PRIVATE_HOOK_NAME == "_handle_exception"
