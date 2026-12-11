from __future__ import annotations

import pytest

from pse.domain.errors import ConfigurationError
from pse.interface import app as app_module


def test_main_reports_invalid_configuration_with_exit_code_two(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_settings() -> object:
        raise ConfigurationError("invalid test configuration")

    monkeypatch.setattr(app_module, "load_settings", fail_settings)
    with pytest.raises(SystemExit) as raised:
        app_module.main([])
    assert raised.value.code == 2


def test_cli_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--version"])
    assert raised.value.code == 0
    assert "pse" in capsys.readouterr().out
