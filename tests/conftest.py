"""Shared fixtures and helpers for the pyopenhwmon test suite."""

import socket
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

import aiohttp.web
import pytest
from aiohttp.test_utils import TestClient, TestServer

FIXTURES: Path = Path(__file__).parent / "fixtures"

Handler = Callable[[aiohttp.web.Request], Awaitable[aiohttp.web.StreamResponse]]


@dataclass(frozen=True)
class TestClientInfo:
    """A started aiohttp test client with a resolved ``(host, port)``."""

    client: TestClient[aiohttp.web.Request, aiohttp.web.Application]
    host: str
    port: int

    async def close(self) -> None:
        """Close the underlying test client."""
        await self.client.close()


Factory = Callable[[Handler], Awaitable[TestClientInfo]]


def load_fixture(name: str) -> str:
    """Return the text content of a fixture file."""
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture
def valid_payload() -> str:
    """The representative OHM ``data.json`` payload."""
    return load_fixture("data.json")


@pytest.fixture
async def client_factory() -> AsyncIterator[Factory]:
    """Factory that starts a ``TestServer`` with a given handler.

    Yields an async callable that takes a request handler and returns a
    started :class:`TestClient`. All servers are closed on teardown.
    """
    created: list[TestClientInfo] = []

    async def _factory(handler: Handler) -> TestClientInfo:
        app = aiohttp.web.Application()
        app.router.add_get("/data.json", handler)
        server = TestServer(app)
        client = TestClient(server)
        await client.start_server()
        port = client.port
        assert port is not None
        info = TestClientInfo(client=client, host=client.host, port=port)
        created.append(info)
        return info

    yield _factory

    for info in created:
        await info.close()


def get_free_port() -> int:
    """Return a free TCP port on 127.0.0.1 (nothing is left listening)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
