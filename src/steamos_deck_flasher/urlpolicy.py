"""URL allow-list: https only, official host only (tests use an explicit override)."""
import re
from dataclasses import dataclass
from typing import Tuple
from urllib.parse import urlsplit

OFFICIAL_HOST = "steamdeck-images.steamos.cloud"
_BAD = re.compile(r"[\s\\\x00-\x1f\x7f]")


class UrlNotAllowed(ValueError):
    """Raised when a URL is not on the allow-list."""


@dataclass(frozen=True)
class UrlPolicy:
    hosts: Tuple[str, ...] = (OFFICIAL_HOST,)
    allow_http: bool = False
    allow_any_port: bool = False

    @classmethod
    def for_tests_only(cls, host: str = "127.0.0.1") -> "UrlPolicy":
        """Explicit test-only override: plain http, any port, given host."""
        return cls(hosts=(host,), allow_http=True, allow_any_port=True)

    def check(self, url: str) -> str:
        if not isinstance(url, str) or _BAD.search(url):
            raise UrlNotAllowed("malformed URL")
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            raise UrlNotAllowed("malformed URL")
        if parts.scheme != "https" and not (self.allow_http and parts.scheme == "http"):
            raise UrlNotAllowed("only https is allowed")
        if parts.username is not None or parts.password is not None:
            raise UrlNotAllowed("credentials in URL are not allowed")
        host = parts.hostname
        if not host or host not in self.hosts:
            raise UrlNotAllowed("host not on the allow-list: %s" % (host,))
        if port is not None and not self.allow_any_port and port != 443:
            raise UrlNotAllowed("port not allowed")
        return url


OFFICIAL = UrlPolicy()
