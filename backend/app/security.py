"""URL extraction from share text and strict SSRF validation."""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

import httpx

_URL_PATTERN = re.compile(r"https?://[^\s<>\"'{}|\\^`]+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,!?;:)]}>\"'"

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata.google.internal",
        "metadata",
    }
)

_BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".localdomain",
)


class UrlValidationError(Exception):
    """Raised when an input URL is missing, malformed, or blocked by SSRF rules."""

    def __init__(self, detail: str, error_code: str = "INVALID_URL") -> None:
        super().__init__(detail)
        self.detail = detail
        self.error_code = error_code


def extract_url_from_text(raw_text: str) -> str:
    """Extract the first HTTP/HTTPS URL from raw user input or share text."""
    if not raw_text or not raw_text.strip():
        raise UrlValidationError("Введите ссылку на видео.")

    match = _URL_PATTERN.search(raw_text.strip())
    if not match:
        raise UrlValidationError(
            "Некорректная ссылка. Поддерживаются только ссылки http:// и https://."
        )

    candidate = match.group(0).rstrip(_TRAILING_PUNCTUATION)
    # Balance parentheses if URL legitimately ends with ')' (e.g. Wikipedia links)
    while candidate.count(")") < match.group(0).count(")") and candidate.count("(") > candidate.count(")"):
        candidate += ")"

    return candidate


def _check_ip_allowed(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    """Reject any non-public IP address (loopback, private, link-local, multicast, reserved)."""
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            _check_ip_allowed(ip.ipv4_mapped)
        if ip.sixtofour is not None:
            _check_ip_allowed(ip.sixtofour)
        if ip.teredo is not None:
            teredo_server, teredo_client = ip.teredo
            _check_ip_allowed(teredo_server)
            _check_ip_allowed(teredo_client)

    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    ):
        raise UrlValidationError("Доступ к локальным или внутренним сетевым адресам запрещён.")


def _validate_hostname_syntax(hostname: str) -> None:
    normalized = hostname.rstrip(".").lower()
    if not normalized:
        raise UrlValidationError("Ссылка не содержит корректного доменного имени.")
    if normalized in _BLOCKED_HOSTNAMES or normalized.endswith(_BLOCKED_HOST_SUFFIXES):
        raise UrlValidationError("Доступ к локальным или внутренним хостам запрещён.")


def _resolve_and_validate_host(hostname: str, port: int) -> None:
    """Resolve hostname via DNS and validate every returned IP address."""
    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        _check_ip_allowed(ip_literal)
        return

    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UrlValidationError(
            "Не удалось определить IP-адрес сайта. Проверьте правильность ссылки."
        ) from exc

    if not addr_info:
        raise UrlValidationError("Не удалось разрешить доменное имя ссылки.")

    for _, _, _, _, sockaddr in addr_info:
        ip_str = sockaddr[0]
        # Strip IPv6 zone index if present (e.g., fe80::1%en0)
        ip_str = ip_str.split("%", 1)[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise UrlValidationError("Некорректный IP-адрес назначения.") from exc
        _check_ip_allowed(ip_obj)


def validate_strict_url_sync(raw_url: str) -> str:
    """Synchronous strict URL + SSRF validation for worker-thread callers."""
    url = raw_url.strip()
    if not url or any(ch.isspace() for ch in url):
        raise UrlValidationError("Некорректный формат ссылки.")
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise UrlValidationError("Разрешены только ссылки http:// и https://.")
    if parsed.username or parsed.password:
        raise UrlValidationError("Ссылки с встроенными учётными данными не поддерживаются.")
    hostname = parsed.hostname
    if not hostname:
        raise UrlValidationError("Некорректный формат ссылки: отсутствует домен.")
    _validate_hostname_syntax(hostname)
    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise UrlValidationError("Некорректный порт в ссылке.") from exc
    _resolve_and_validate_host(hostname, port)
    return url


async def validate_strict_url(raw_url: str) -> str:
    """SSRF-validate an exact URL (such as a redirect Location or CDN stream URL) without substring extraction."""
    url = raw_url.strip()
    if not url:
        raise UrlValidationError("Ссылка отсутствует или некорректна.")
    parsed = urlsplit(url)

    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UrlValidationError("Поддерживаются только протоколы http и https.")

    hostname = parsed.hostname
    if not hostname:
        raise UrlValidationError("Некорректный формат ссылки: отсутствует домен.")

    _validate_hostname_syntax(hostname)

    try:
        port = parsed.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise UrlValidationError("Некорректный порт в ссылке.") from exc

    await asyncio.to_thread(_resolve_and_validate_host, hostname, port)
    return url


async def validate_safe_url(raw_text: str) -> str:
    """Extract, parse, and SSRF-validate a URL from user-supplied text."""
    url = extract_url_from_text(raw_text)
    return await validate_strict_url(url)


_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


async def resolve_safe_redirects(
    url: str,
    max_hops: int = 5,
    timeout: float = 5.0,
) -> str:
    """Manually follow HTTP redirects up to max_hops and SSRF-validate each hop."""
    current_url = url
    async with httpx.AsyncClient(follow_redirects=False, timeout=timeout) as client:
        for _ in range(max_hops + 1):
            try:
                response = await client.head(current_url)
                if response.status_code in (405, 501):
                    async with client.stream(
                        "GET",
                        current_url,
                        headers={"Range": "bytes=0-0"},
                    ) as get_response:
                        status_code = get_response.status_code
                        location = get_response.headers.get("location")
                else:
                    status_code = response.status_code
                    location = response.headers.get("location")
            except httpx.HTTPError:
                return current_url

            if status_code not in _REDIRECT_STATUSES:
                return current_url

            if not location:
                return current_url

            if _ >= max_hops:
                raise UrlValidationError("Слишком много перенаправлений в ссылке.")

            next_url = urljoin(current_url, location)
            # Do not let TikTok regional geo-block redirects (e.g. /in/about in ap-south-1)
            # overwrite a valid TikTok video URL before the TikTok extractor/fallback runs.
            cur_host = (urlsplit(current_url).hostname or "").lower()
            next_parts = urlsplit(next_url)
            next_host = (next_parts.hostname or "").lower()
            next_path = next_parts.path.lower().rstrip("/")
            if (
                (cur_host == "tiktok.com" or cur_host.endswith(".tiktok.com"))
                and (next_host == "tiktok.com" or next_host.endswith(".tiktok.com"))
                and next_path in {"", "/in/about", "/about", "/notfound"}
            ):
                return current_url

            current_url = await validate_strict_url(next_url)

    raise UrlValidationError("Слишком много перенаправлений в ссылке.")
