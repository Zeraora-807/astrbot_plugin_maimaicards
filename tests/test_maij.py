import asyncio
import logging
import sys
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer

with patch.dict(sys.modules, {"astrbot.api": SimpleNamespace(logger=logging.getLogger("test"))}):
    from libraries.maimaidx_maij_api import MaiJAPI, MaiJAPIError


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.api = MaiJAPI()
        self.api.set_token("first")
        self.calls = Counter()
        self.connections = set()
        self.tokens = []
        self.active = self.peak = 0
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", self.respond)
        server = TestServer(app)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        self.addAsyncCleanup(self.api.close)
        self.api.BASE_URL = str(server.make_url("/")).rstrip("/")

    async def respond(self, request):
        key = request.path.rsplit("/", 1)[-1]
        self.calls[key] += 1
        self.connections.add(request.transport)
        self.tokens.append(request.headers["X-MaiJ-Token"])
        if key == "disconnect":
            request.transport.close()
            return web.Response()
        if key == "slow":
            self.active += 1
            self.peak = max(self.peak, self.active)
            await asyncio.sleep(0.02)
            self.active -= 1
        if key == "render":
            return web.Response(text="chart")
        if key == "invalid":
            return web.Response(text="oops")
        if key == "missing":
            return web.json_response({"code": 104}, status=404)
        if key == "fail" or (key == "transient" and self.calls[key] == 1):
            return web.Response(status=503)
        return web.json_response({"ok": True})

    async def test_reuse_rotation_and_reload(self):
        for _ in range(100):
            await self.api.get_city_card()
        self.api.set_token("second")
        self.assertEqual(await self.api.get_stats_html("club"), "chart")
        self.assertEqual(len(self.connections), 1)
        self.assertEqual(self.tokens, ["first"] * 100 + ["second"])
        session = self.api._session
        await self.api.close()
        await self.api.close()
        self.assertTrue(session.closed)
        with self.assertRaises(MaiJAPIError):
            await self.api.get_city_card()
        self.api.set_token("new")
        await self.api.get_city_card()
        self.assertIsNot(session, self.api._session)

    async def test_pool_bound(self):
        await asyncio.gather(*(self.api.get_place("slow") for _ in range(24)))
        self.assertLessEqual(self.peak, 8)
        self.assertGreater(self.peak, 1)

    async def test_read_retry_and_error_mapping(self):
        self.assertEqual(await self.api.get_place("transient"), {"ok": True})
        self.assertEqual(self.calls["transient"], 2)
        for key, attempts in (("invalid", 1), ("missing", 1), ("fail", 2)):
            with self.assertRaises(MaiJAPIError) as error:
                await self.api.get_place(key)
            self.assertEqual(self.calls[key], attempts)
            if key == "missing":
                self.assertEqual(error.exception.code, 104)

    async def test_relative_updates_are_never_retried(self):
        await self.api.get_city_card()
        for key in ("fail", "disconnect"):
            with self.assertRaises(MaiJAPIError):
                await self.api.update_card_count(key, 1, 2, "+1")
            self.assertEqual(self.calls[key], 1)
