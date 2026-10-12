from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, Optional
from urllib import robotparser
from urllib.parse import urlparse

import requests


class FetchError(Exception):
    pass


@dataclass
class Fetched:
    url: str
    content: bytes
    content_type: str
    final_url: str = ""


class Fetcher:
    """Polite HTTP fetcher: identifies itself, honors robots.txt, rate-limits requests."""

    def __init__(
        self,
        user_agent: str,
        timeout: float = 20.0,
        delay: float = 1.0,
        respect_robots: bool = True,
        session=None,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.delay = delay
        self.respect_robots = respect_robots
        self.session = session or requests.Session()
        self._robots: Dict[str, Optional[robotparser.RobotFileParser]] = {}
        self._last = 0.0

    def _throttle(self) -> None:
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def _allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in self._robots:
            parser: Optional[robotparser.RobotFileParser] = None
            try:
                self._throttle()
                r = self.session.get(
                    origin + "/robots.txt",
                    timeout=self.timeout,
                    headers={"User-Agent": self.user_agent},
                )
                if r.status_code == 200:
                    parser = robotparser.RobotFileParser()
                    parser.parse(r.text.splitlines())
            except requests.RequestException:
                parser = None  # no readable robots.txt: treated as allowed
            self._robots[origin] = parser
        parser = self._robots[origin]
        return True if parser is None else parser.can_fetch(self.user_agent, url)

    def fetch(self, url: str) -> Fetched:
        if not self._allowed(url):
            raise FetchError("blocked by the site's robots.txt")
        self._throttle()
        try:
            r = self.session.get(
                url,
                timeout=self.timeout,
                headers={
                    "User-Agent": self.user_agent,
                    "Accept": "text/html,application/pdf;q=0.9,*/*;q=0.5",
                },
            )
        except requests.RequestException as e:
            raise FetchError(f"request failed ({e.__class__.__name__})") from e
        if r.status_code != 200:
            raise FetchError(f"HTTP {r.status_code}")
        return Fetched(url, r.content, r.headers.get("Content-Type", ""), getattr(r, "url", url))
