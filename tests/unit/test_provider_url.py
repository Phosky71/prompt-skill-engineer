from __future__ import annotations

import pytest

from pse.domain.provider_url import destination_host, validate_base_url


@pytest.mark.parametrize(
    ("raw", "normalised", "host", "warning_fragment"),
    [
        ("https://api.example.test/v1", "https://api.example.test/v1", "api.example.test", None),
        ("https://api.example.test/v1/", "https://api.example.test/v1", "api.example.test", None),
        ("https://api.example.test/", "https://api.example.test", "api.example.test", None),
        (
            "https://API.EXAMPLE.TEST:8443/V1/",
            "https://api.example.test:8443/V1",
            "api.example.test:8443",
            None,
        ),
        ("https://[2001:db8::1]/v1", "https://[2001:db8::1]/v1", "[2001:db8::1]", None),
        ("http://localhost/v1", "http://localhost/v1", "localhost", "loopback"),
        ("http://localhost.:8000/v1/", "http://localhost:8000/v1", "localhost:8000", "loopback"),
        ("http://127.0.0.1/v1", "http://127.0.0.1/v1", "127.0.0.1", "loopback"),
        (
            "http://127.123.45.67:9000/v1",
            "http://127.123.45.67:9000/v1",
            "127.123.45.67:9000",
            "loopback",
        ),
        ("http://[::1]:8080/v1", "http://[::1]:8080/v1", "[::1]:8080", "loopback"),
        ("http://10.0.0.5/v1", "http://10.0.0.5/v1", "10.0.0.5", "red privada"),
        ("http://172.16.5.5/v1", "http://172.16.5.5/v1", "172.16.5.5", "red privada"),
        ("http://172.31.255.254/v1", "http://172.31.255.254/v1", "172.31.255.254", "red privada"),
        (
            "http://192.168.1.10:8080/v1",
            "http://192.168.1.10:8080/v1",
            "192.168.1.10:8080",
            "red privada",
        ),
        ("http://169.254.1.1/v1", "http://169.254.1.1/v1", "169.254.1.1", "red privada"),
        ("http://[fd00::1]/v1", "http://[fd00::1]/v1", "[fd00::1]", "red privada"),
        ("http://[fe80::1]/v1", "http://[fe80::1]/v1", "[fe80::1]", "red privada"),
    ],
)
def test_valid_base_urls_are_normalised(
    raw: str,
    normalised: str,
    host: str,
    warning_fragment: str | None,
) -> None:
    validated = validate_base_url(raw)
    assert validated.url == normalised
    assert validated.host == host
    assert destination_host(raw) == host
    if warning_fragment is None:
        assert validated.warning is None
        assert validated.is_http is False
    else:
        assert validated.warning is not None
        assert warning_fragment in validated.warning
        assert validated.is_http is True


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "api.example.test/v1",
        "ftp://api.example.test/v1",
        "file:///tmp/x",
        "https:///v1",
        "https://user:pass@api.example.test/v1",
        "https://user@api.example.test/v1",
        "https://@api.example.test/v1",
        "https://api.example.test/v1?query=1",
        "https://api.example.test/v1?",
        "https://api.example.test/v1#fragment",
        "https://api.example.test/v1#",
        "https://api.example.test/v1/chat/completions",
        "https://api.example.test/v1/chat/completions/",
        "https://api.example.test/v1/CHAT/COMPLETIONS",
        "https://api.example.test/v1/responses",
        "https://api.example.test/v1/responses/",
        "https://api.example.test/v1/models",
        "https://api.example.test/v1/models/",
        "http://api.example.test/v1",
        "http://8.8.8.8/v1",
        "http://172.15.0.1/v1",
        "http://172.32.0.1/v1",
        "http://192.169.1.1/v1",
        "http://192.0.2.1/v1",
        "http://198.51.100.1/v1",
        "http://203.0.113.1/v1",
        "http://100.64.0.1/v1",
        "http://[2001:db8::1]/v1",
        "https://api.example.test:0/v1",
        "https://api.example.test:65536/v1",
        "https://api.example.test:notaport/v1",
        "https://api.example.test/v1 con espacio",
        "https://api.example.test/v1\nline",
        "https://api.example.test/v1\x00",
        "https://[::1",
        "https://:80/v1",
        "https://./v1",
    ],
)
def test_invalid_base_urls_are_rejected(raw: str) -> None:
    with pytest.raises(ValueError):
        validate_base_url(raw)


def test_non_string_base_url_is_rejected() -> None:
    with pytest.raises(ValueError, match="texto"):
        validate_base_url(123)  # type: ignore[arg-type]


def test_endpoint_error_mentions_base_url_example() -> None:
    with pytest.raises(ValueError, match="URL base") as raised:
        validate_base_url("https://api.example.test/v1/chat/completions")
    assert "/v1" in str(raised.value)
