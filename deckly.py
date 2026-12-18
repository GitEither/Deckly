import asyncio, secrets, ipaddress, hashlib, time, json, io, base64, os, sys, threading, traceback, re
from pathlib import Path
from aiohttp import web
import psutil, qrcode
import actions, sensors, winreg


def startup(enable=None):
    if not getattr(sys, "frozen", False):
        return False
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_READ | (winreg.KEY_SET_VALUE if enable is not None else 0),
    ) as reg:
        path = '"' + sys.executable + '"'
        if enable:
            winreg.SetValueEx(reg, "Deckly", 0, winreg.REG_SZ, path)
        if enable is False:
            try:
                winreg.DeleteValue(reg, "Deckly")
            except FileNotFoundError:
                pass
        try:
            return winreg.QueryValueEx(reg, "Deckly")[0] == path
        except FileNotFoundError:
            return False


ROOT = Path(__file__).parent
HOME = Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT
LOOP = "127.0.0.1"


def private(ip):
    return any(
        ipaddress.ip_address(ip) in ipaddress.ip_network(n)
        for n in ("10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12")
    )


def addresses():
    stats = psutil.net_if_stats()
    return sorted(
        {
            a.address
            for k, v in psutil.net_if_addrs().items()
            if stats.get(k) and stats[k].isup
            for a in v
            if a.family == 2 and private(a.address)
        },
        key=lambda s: not s.startswith("192.168."),
    )


def hashkey(key):
    return hashlib.sha256(key.encode()).hexdigest()


def token():
    return secrets.token_urlsafe(32)


def validate(d):
    if (
        len(json.dumps(d)) > 4000000
        or d["lang"] not in ["en", "ru", "uk", "es", "pt-BR", "zh-CN"]
        or d.get("mode", "dark") not in ["dark", "light"]
        or d["theme"] not in ["graphite", "violet", "blue"]
        or d["interval"] not in [1, 3, 10]
    ):
        raise ValueError()
    if not 0 <= d["active"] < len(d["profiles"]) <= 30:
        raise ValueError()
    for p in d["profiles"]:
        if (
            not isinstance(p["name"], str)
            or not isinstance(p["exe"], str)
            or not 1 <= len(p["pages"]) <= 20
        ):
            raise ValueError()
        for g in p["pages"]:
            if (
                not isinstance(g["name"], str)
                or not all(
                    type(g[k]) == int and 1 <= g[k] <= 8 for k in ("rows", "cols")
                )
                or len(g["buttons"]) > 64
            ):
                raise ValueError()
            for b in g["buttons"]:
                if not b:
                    continue
                if (
                    not all(
                        isinstance(b[k], str)
                        for k in ("arg", "kind", "name", "color", "icon")
                    )
                    or b["size"] not in [1, 2]
                    or not re.fullmatch("#[0-9a-fA-F]{6}", b["color"])
                ):
                    raise ValueError()
                if b["kind"] == "timer":
                    if not 1 <= int(b["arg"]) <= 86400:
                        raise ValueError()
                elif b["kind"] == "folder":
                    if not 1 <= int(b["arg"]) <= len(p["pages"]):
                        raise ValueError()
                elif b["kind"] not in ["pad", "cpu", "ram", "watch", "gpu", "temp"]:
                    for kind, arg in actions.steps(b):
                        actions.check(kind, arg)


class Server:
    def __init__(self, path, ip=None, port=None):
        self.path = path
        self.data = (
            json.loads(path.read_text("utf8"))
            if path.exists()
            else dict(
                deck=json.loads((ROOT / "default.json").read_text("utf8")),
                devices={},
                count=0,
            )
        )
        validate(self.data["deck"])
        self.ips = addresses()
        self.ip = ip or self.data.get("ip", next(iter(self.ips), LOOP))
        if self.ip not in self.ips:
            self.ip = LOOP
        self.port = port or self.data.get("port", 8765)
        self.admin = token()
        self.clients = {}
        self.pending = {}
        self.lock = asyncio.Lock()
        self.rotate()

    def rotate(self):
        self.code = token()
        self.expiry = time.monotonic() + 120
        stream = io.BytesIO()
        qrcode.make(f"http://{self.ip}:{self.port}/#{self.code}").save(
            stream, format="PNG"
        )
        self.qr = base64.b64encode(stream.getvalue()).decode()

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False), "utf8")
        tmp.replace(self.path)

    @property
    def deck(self):
        return self.data["deck"]

    def public(self):
        d = self.deck
        p = d["profiles"][d["active"]]
        return dict(
            lang=d["lang"],
            theme=d["theme"],
            mode=d.get("mode", "dark"),
            profile=p["name"],
            pages=[
                dict(
                    name=g["name"],
                    rows=g["rows"],
                    cols=g["cols"],
                    buttons=[
                        (
                            {
                                k: b.get(k)
                                for k in (
                                    "name",
                                    "customName",
                                    "color",
                                    "icon",
                                    "kind",
                                    "size",
                                    "arg",
                                )
                                if k != "arg" or b["kind"] in ("timer", "folder")
                            }
                            if b
                            else None
                        )
                        for b in g["buttons"]
                    ],
                )
                for g in p["pages"]
            ],
            revision=self.rev,
        )

    def status(self):
        return dict(
            startup=startup(),
            ip=self.ip,
            port=self.port,
            ips=self.ips,
            qr=self.qr,
            ttl=max(0, int(self.expiry - time.monotonic())),
            devices=self.data["devices"],
            online=list(self.clients.values()),
            pending={k: v[1] for k, v in self.pending.items()},
            count=self.data["count"],
        )

    async def broadcast(self, change=False, stats=None):
        if change:
            self.rev = token()
        for ws, key in list(self.clients.items()):
            if ws.closed:
                continue
            msg = {"stats": stats} if stats else {}
            if key == "admin":
                if not stats:
                    msg["status"] = self.status()
                if change:
                    msg["deck"] = self.deck
            elif change:
                msg["panel"] = self.public()
            if msg:
                try:
                    await asyncio.wait_for(ws.send_json(msg), 2)
                except (TimeoutError, ConnectionError):
                    self.clients.pop(ws, None)

    async def tick(self):
        last = ""
        gpu = None
        while True:
            await asyncio.sleep(self.deck["interval"])
            name = actions.foreground()
            if name and name != last:
                last = name
                for i, p in enumerate(self.deck["profiles"]):
                    if p["exe"].strip().lower() == name and i != self.deck["active"]:
                        self.deck["active"] = i
                        await self.broadcast(True)
                        break
            if self.clients:
                kinds = {
                    b["kind"]
                    for page in self.deck["profiles"][self.deck["active"]]["pages"]
                    for b in page["buttons"]
                    if b
                }
                stats = dict(
                    cpu=psutil.cpu_percent(), ram=psutil.virtual_memory().percent
                )
                if "gpu" in kinds:
                    try:
                        if gpu is None:
                            gpu = await asyncio.to_thread(sensors.GPU)
                        stats["gpu"] = await asyncio.to_thread(gpu.read)
                    except OSError:
                        pass
                if "temp" in kinds:
                    stats["temp"] = await asyncio.to_thread(sensors.temperature)
                await self.broadcast(stats=stats)

    async def control(self, m):
        op = m["op"]
        if op == "save":
            validate(m["deck"])
            self.data["deck"] = m["deck"]
            self.save()
        elif op == "refresh":
            self.rotate()
        elif op == "startup":
            startup(m["enable"] is True)
        elif op == "network":
            if m["ip"] not in self.ips + [LOOP] or not 1024 <= m["port"] <= 65535:
                raise ValueError()
            self.data.update(ip=m["ip"], port=m["port"])
            self.save()
        elif op == "revoke":
            key = m["id"]
            self.data["devices"].pop(key, None)
            self.save()
            for ws, k in list(self.clients.items()):
                if k == key:
                    self.clients.pop(ws, None)
                    await ws.send_json(dict(denied=True))
                    await ws.close()
        elif op in ["approve", "deny"]:
            peer, label = self.pending.pop(m["id"])
            if op == "approve" and not peer.closed:
                secret = token()
                key = hashkey(secret)
                self.data["devices"][key] = label
                self.save()
                self.clients[peer] = key
                await peer.send_json(dict(secret=secret, panel=self.public()))
            else:
                await peer.send_json(dict(denied=True))
                await peer.close()
        await self.broadcast(op == "save")

    async def press(self, m):
        if m["revision"] != self.rev:
            raise ValueError()
        p = self.deck["profiles"][self.deck["active"]]
        g = p["pages"][m["page"]]
        b = g["buttons"][m["index"]]
        if not b:
            raise ValueError()
        if b["kind"] == "pad":
            if m["op"] == "move":
                dx, dy = [max(-100, min(100, int(m[a]))) for a in ("x", "y")]
                actions.u.mouse_event(1, dx, dy, 0, 0)
                return
            if m["op"] == "tap":
                actions.u.mouse_event(6, 0, 0, 0, 0)
            else:
                raise ValueError()
        elif m["op"] == "press" and not self.lock.locked():
            async with self.lock:
                await actions.run(b)
        else:
            raise ValueError()
        self.data["count"] += 1
        await self.broadcast()

    async def route(self, r):
        local = r.remote == LOOP and r.host == f"{LOOP}:{self.port}"
        if not local and (
            self.ip == LOOP
            or r.host != f"{self.ip}:{self.port}"
            or not private(r.remote)
        ):
            raise web.HTTPForbidden()
        if r.path != "/ws":
            name = r.path[1:] or "index.html"
            if name not in [
                "index.html",
                "ui.js",
                "style.css",
                "icons.js",
                "lang.js",
                "logo.svg",
                "manifest.json",
                "icon.png",
            ]:
                raise web.HTTPNotFound()
            return web.FileResponse(
                ROOT / "web" / name,
                headers={
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws://"
                    + r.host
                    + "; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
                },
            )
        if r.headers.get("Origin") != "http://" + r.host:
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(
            max_msg_size=5000000 if local else 2048, heartbeat=20, compress=False
        )
        await ws.prepare(r)
        pin = None
        try:
            m = await ws.receive_json(timeout=6)
            if local and m.get("admin") == self.admin:
                self.clients[ws] = "admin"
                await ws.send_json(dict(deck=self.deck, status=self.status()))
            elif (key := hashkey(m.get("secret", ""))) in self.data["devices"]:
                self.clients[ws] = key
                await ws.send_json(dict(panel=self.public()))
                await self.broadcast()
            elif (
                m.get("code") == self.code
                and time.monotonic() < self.expiry
                and len(self.pending) < 4
            ):
                self.rotate()
                pin = str(100000 + secrets.randbelow(900000))
                self.pending[pin] = (ws, r.remote)
                await ws.send_json(dict(pin=pin))
                await self.broadcast()
            else:
                await ws.send_json(dict(denied=True))
                return ws
            last = 0
            while not ws.closed:
                m = await ws.receive_json(
                    timeout=60 if ws not in self.clients else None
                )
                if ws not in self.clients:
                    break
                try:
                    if self.clients[ws] == "admin":
                        await self.control(m)
                    else:
                        now = time.monotonic()
                        if now - last < (0.015 if m.get("op") == "move" else 0.09):
                            continue
                        last = now
                        await self.press(m)
                except Exception as e:
                    await ws.send_json(dict(error=type(e).__name__))
        except (ValueError, TypeError, AttributeError, ConnectionError, TimeoutError):
            pass
        finally:
            self.clients.pop(ws, None)
            self.pending.pop(pin, None)
            await self.broadcast()
        return ws

    async def start(self):
        self.rev = token()
        app = web.Application()
        app.router.add_get("/{tail:.*}", self.route)
        self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
        await self.runner.setup()
        for host in {LOOP, self.ip}:
            await web.TCPSite(self.runner, host, self.port).start()
        self.task = asyncio.create_task(self.tick())

    async def stop(self):
        self.task.cancel()
        self.save()
        await self.runner.cleanup()


def main():
    import webview

    server = Server(HOME / "deckly.json")
    loop = asyncio.new_event_loop()
    loop.run_until_complete(server.start())
    threading.Thread(target=loop.run_forever, daemon=True).start()
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
        window = webview.create_window(
            "Deckly",
            f"http://127.0.0.1:{server.port}/#admin={server.admin}",
            width=1160,
            height=780,
            min_size=(900, 620),
            background_color="#111213",
        )

        def verify():
            for _ in range(24):
                time.sleep(0.5)
                if window.evaluate_js("!!document.querySelector('aside')"):
                    (HOME / "smoke.txt").write_text("Dashboard rendered")
                    break
            window.destroy()

        webview.start(
            verify if "--smoke-test" in sys.argv else None,
            gui="edgechromium",
            private_mode=True,
        )
    finally:
        asyncio.run_coroutine_threadsafe(server.stop(), loop).result(8)
        loop.call_soon_threadsafe(loop.stop)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        (HOME / "error.log").write_text(traceback.format_exc(), "utf8")
        actions.u.MessageBoxW(
            None,
            "Deckly could not start. Check error.log and the configured port.\nНе удалось запустить Deckly. Проверьте error.log и порт.",
            "Deckly",
            16,
        )
