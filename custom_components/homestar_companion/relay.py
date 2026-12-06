"""Restricted read-only ESPN client with bounded shared in-memory caching."""
from __future__ import annotations
import asyncio
from collections import OrderedDict
import json
import re
import time
from typing import Any

import aiohttp

BASE = 'https://site.api.espn.com/apis/site/v2/sports/'
PATH = re.compile(r'(?:football/(?:nfl|college-football)|basketball/(?:nba|wnba|mens-college-basketball|womens-college-basketball)|baseball/mlb|hockey/nhl|soccer/(?:usa\.1|eng\.1|uefa\.champions))/teams(?:\?limit=1000|/[A-Za-z0-9]{1,20}(?:/schedule(?:\?season=[0-9]{4}(?:&seasontype=[23])?)?)?)')
MAX_BYTES = 8 * 1024 * 1024
MAX_CACHE = 64
MAX_PENDING = 64
TTL = 45

class RelayError(Exception):
    """Provider or validation failure."""


def validate_path(path: str) -> str:
    if not isinstance(path, str) or len(path) > 150 or not PATH.fullmatch(path):
        raise RelayError('Unsupported ESPN endpoint')
    return path


class ESPNRelay:
    """Only GET allowlisted endpoints, never follow redirects or forward user data."""
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
        self.cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self.pending: dict[str, asyncio.Task] = {}
        self.slots = asyncio.Semaphore(4)
        self.closed = False

    async def get(self, path: str) -> dict[str, Any]:
        path = validate_path(path)
        if self.closed:
            raise RelayError('Relay is unloaded')
        hit = self.cache.get(path)
        if hit and time.monotonic() - hit[0] < TTL:
            self.cache.move_to_end(path)
            return hit[1]
        if path not in self.pending:
            if len(self.pending) >= MAX_PENDING:
                raise RelayError('Relay busy; retry later')
            task = asyncio.create_task(self._fetch(path))
            self.pending[path] = task
            task.add_done_callback(lambda done, p=path: self._finished(p, done))
        return await asyncio.shield(self.pending[path])

    def _finished(self, path, task):
        self.pending.pop(path, None)
        if not task.cancelled():
            task.exception()  # consume failures even if every waiting client disconnected

    async def _fetch(self, path):
        try:
            async with asyncio.timeout(20), self.slots:
                async with self.session.get(BASE + path, allow_redirects=False,
                                            timeout=aiohttp.ClientTimeout(total=15),
                                            headers={'Accept': 'application/json'}) as resp:
                    if resp.status != 200:
                        raise RelayError(f'ESPN HTTP {resp.status}')
                    if resp.content_length and resp.content_length > MAX_BYTES:
                        raise RelayError('ESPN response too large')
                    body = bytearray()
                    async for chunk in resp.content.iter_chunked(65536):
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise RelayError('ESPN response too large')
                    data = json.loads(body)
                    if not isinstance(data, dict):
                        raise RelayError('Invalid ESPN response')
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise RelayError('ESPN request failed') from err
        self.cache[path] = (time.monotonic(), data)
        self.cache.move_to_end(path)
        while len(self.cache) > MAX_CACHE:
            self.cache.popitem(last=False)
        return data

    async def close(self):
        self.closed = True
        tasks = list(self.pending.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.cache.clear()
