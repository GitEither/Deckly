"""Exercise an approved Windows launch using a harmless, temporary test program."""
import asyncio
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import aiohttp

from deckly import LOOP, Server

CSC = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"


@unittest.skipUnless(CSC.exists(), "Windows .NET Framework compiler not available")
class LaunchTest(unittest.IsolatedAsyncioTestCase):
    async def test_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "probe.cs"
            src.write_text(
                'class Probe { static void Main() { System.IO.File.WriteAllText('
                'System.IO.Path.Combine(System.AppDomain.CurrentDomain.BaseDirectory,'
                '"result.txt"),"Launched"); } }'
            )
            subprocess.run([str(CSC), "/nologo", "/target:winexe", "probe.cs"],
                           cwd=root, check=True)
            server = Server(root / "state.json", LOOP, 19348)
            key = server.deck["profiles"][0]["pages"][0]["buttons"][0]
            key.update(kind="open", arg=str(root / "probe.exe"))
            await server.start()
            try:
                url = "http://127.0.0.1:19348"
                async with aiohttp.ClientSession() as session:
                    async with session.ws_connect(url + "/ws", origin=url) as peer:
                        await peer.send_json(dict(code=server.code))
                        pin = (await peer.receive_json(timeout=3))["pin"]
                        await server.control(dict(op="approve", id=pin))
                        panel = (await peer.receive_json(timeout=3))["panel"]
                        await peer.send_json(dict(op="press", revision=panel["revision"],
                                                  page=0, index=0))
                        for _ in range(100):
                            if (root / "result.txt").exists():
                                break
                            await asyncio.sleep(.05)
                        await asyncio.sleep(.3)
                        self.assertEqual((root / "result.txt").read_text(), "Launched")
            finally:
                await server.stop()
