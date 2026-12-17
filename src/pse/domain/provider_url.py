"""Validation and normalisation of provider base URLs.

The base URL is the prefix used to build Chat Completions and Models request
paths. Credentials, queries, fragments and full endpoint paths are rejected so
the configured destination can never be redirected to an unintended resource.
"""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from urllib.parse import urlsplit

from pse.domain.i18n import t

DEFAULT_REFLECTION_BASE_URL = "https://api.reflection.ai/openai/v1"
REFLECTION_HOST = "api.reflection.ai"
DEFAULT_REFLECTION_MODEL = "Beam-1.0-501B-A23B"
FORBIDDEN_ENDPOINT_SUFFIXES = ("/chat/completions", "/responses", "/models")
_PRIVATE_IPV4_NETWORKS = (
    ip_network("10.0.0.0/8"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
    ip_network("169.254.0.0/16"),
)
_PRIVATE_IPV6_NETWORKS = (ip_network("fc00::/7"), ip_network("fe80::/10"))


@dataclass(frozen=True, slots=True)
class ValidatedBaseUrl:
    """A validated, trailing-slash-normalised provider base URL."""

    url: str
    scheme: str
    hostname: str
    port: int | None
    host: str
    is_http: bool
    warning: str | None


def _authority(hostname: str, port: int | None) -> str:
    host_part = f"[{hostname}]" if ":" in hostname else hostname
    return f"{host_part}:{port}" if port is not None else host_part


def validate_base_url(value: str) -> ValidatedBaseUrl:
    """Validate and normalise *value* or raise ``ValueError`` with a safe message."""
    if not isinstance(value, str):
        raise ValueError(t("domain.provider_url.validate_base_url.001"))
    raw = value.strip()
    if not raw:
        raise ValueError(t("domain.provider_url.validate_base_url.002"))
    if any(
        character.isspace() or ord(character) < 32 or ord(character) == 127 for character in raw
    ):
        raise ValueError(t("domain.provider_url.validate_base_url.003"))

    try:
        parsed = urlsplit(raw)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(t("domain.provider_url.validate_base_url.004")) from exc

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise ValueError(t("extra3.domain.provider_url.validate_base_url.001"))
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError(t("extra2.domain.provider_url.validate_base_url.001"))
    if parsed.query or parsed.fragment or "?" in raw or "#" in raw:
        raise ValueError(t("domain.provider_url.validate_base_url.005"))
    if not parsed.netloc:
        raise ValueError(t("domain.provider_url.validate_base_url.006"))
    if port is not None and not 1 <= port <= 65535:
        raise ValueError(t("domain.provider_url.validate_base_url.007"))

    hostname = parsed.hostname
    if hostname is None or not hostname.strip():
        raise ValueError(t("domain.provider_url.validate_base_url.008"))
    hostname = hostname.lower().rstrip(".")
    if not hostname:
        raise ValueError(t("domain.provider_url.validate_base_url.009"))

    path = parsed.path or ""
    if path and not path.startswith("/"):
        raise ValueError(t("domain.provider_url.validate_base_url.010"))
    normalised_path = path.rstrip("/")
    lowered_path = normalised_path.lower()
    for suffix in FORBIDDEN_ENDPOINT_SUFFIXES:
        if lowered_path.endswith(suffix):
            raise ValueError(t("domain.provider_url.validate_base_url.011", p1=suffix))

    loopback = hostname == "localhost"
    private_network = False
    try:
        address = ip_address(hostname)
    except ValueError:
        address = None
    if address is not None:
        loopback = loopback or address.is_loopback
        if isinstance(address, IPv4Address):
            private_network = any(address in network for network in _PRIVATE_IPV4_NETWORKS)
        elif isinstance(address, IPv6Address):
            private_network = any(address in network for network in _PRIVATE_IPV6_NETWORKS)

    is_http = scheme == "http"
    warning: str | None = None
    if is_http:
        if not (loopback or private_network):
            raise ValueError(t("extra2.domain.provider_url.validate_base_url.002"))
        scope = "loopback" if loopback else t("provider_url.scope.private_network")
        warning = t("domain.provider_url.validate_base_url.012", p1=scope)

    host = _authority(hostname, port)
    url = f"{scheme}://{host}{normalised_path}"
    return ValidatedBaseUrl(
        url=url,
        scheme=scheme,
        hostname=hostname,
        port=port,
        host=host,
        is_http=is_http,
        warning=warning,
    )


def destination_host(base_url: str) -> str:
    """Return the canonical ``host[:port]`` for a validated base URL."""
    return validate_base_url(base_url).host
