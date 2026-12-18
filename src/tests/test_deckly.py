import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import aiohttp
from deckly import Server, LOOP, private, validate


class TestServer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Server(Path(self.tmp.name) / "config.json", LOOP, 19347)
        await self.s.start()
        self.http = aiohttp.ClientSession()
        self.origin = "http://127.0.0.1:19347"

    async def asyncTearDown(self):
        await self.http.close()
        await self.s.stop()
        self.tmp.cleanup()

    async def connect(self, **hello):
        ws = await self.http.ws_connect(self.origin + "/ws", origin=self.origin)
        self.addAsyncCleanup(ws.close)
        await ws.send_json(hello)
        return ws, await ws.receive_json(timeout=3)

    async def test_origin(self):
        with self.assertRaises(aiohttp.WSServerHandshakeError):
            await self.http.ws_connect(
                self.origin + "/ws", origin="https://invalid.example"
            )

    async def test_address(self):
        self.assertTrue(private("192.168.10.1"))
        self.assertFalse(private("26.1.1.1"))
        self.assertFalse(private("8.8.8.8"))

    async def test_expired(self):
        self.s.expiry = 0
        _, msg = await self.connect(code=self.s.code)
        self.assertTrue(msg["denied"])

    async def test_pair_and_revoke(self):
        code = self.s.code
        peer, request = await self.connect(code=code)
        self.assertNotIn("panel", request)
        _, replay = await self.connect(code=code)
        self.assertTrue(replay["denied"])
        await self.s.control(dict(op="approve", id=request["pin"]))
        auth = await peer.receive_json(timeout=3)
        self.assertNotIn("arg", auth["panel"]["pages"][0]["buttons"][0])
        with patch("actions.run", new_callable=AsyncMock) as run:
            await peer.send_json(
                dict(
                    op="press",
                    revision=self.s.rev,
                    page=0,
                    index=0,
                    kind="open",
                    arg="bad",
                )
            )
            for _ in range(50):
                if run.called:
                    break
                await asyncio.sleep(0.02)
            self.assertEqual(run.call_args.args[0]["kind"], "previous")
        await peer.close()
        other, msg = await self.connect(secret=auth["secret"])
        self.assertIn("panel", msg)
        task = asyncio.create_task(
            self.s.control(dict(op="revoke", id=next(iter(self.s.data["devices"]))))
        )
        self.assertTrue((await other.receive_json(timeout=3))["denied"])
        await other.close()
        await task
        _, denied = await self.connect(secret=auth["secret"])
        self.assertTrue(denied["denied"])

    async def test_import(self):
        b = self.s.deck["profiles"][0]["pages"][0]["buttons"][0]
        b.update(kind="sequence", arg="play\nshell something")
        with self.assertRaises(ValueError):
            validate(self.s.deck)
