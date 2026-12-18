import ctypes as c, os, time, hashlib, base64, asyncio
from ctypes import wintypes as w
from urllib.parse import urlsplit
import psutil, aiohttp

u = c.windll.user32
u.GetForegroundWindow.restype = w.HWND


def foreground():
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(u.GetForegroundWindow()), c.byref(pid))
    try:
        return psutil.Process(pid.value).name().lower()
    except psutil.Error:
        return ""


keys = dict(
    ctrl=17,
    shift=16,
    alt=18,
    win=91,
    tab=9,
    enter=13,
    space=32,
    esc=27,
    left=37,
    right=39,
    up=38,
    down=40,
    delete=46,
    home=36,
    end=35,
    print=44,
)
keys.update({ch.lower(): ord(ch) for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})
keys.update({"f" + str(i): 111 + i for i in range(1, 25)})
media = dict(
    play=[179],
    next=[176],
    previous=[177],
    mute=[173],
    louder=[175],
    quieter=[174],
    screenshot=[91, 44],
    switch=[18, 9],
)
obs_ops = [
    "StartRecord",
    "StopRecord",
    "SaveReplayBuffer",
    "StartReplayBuffer",
    "StopReplayBuffer",
]


def check(kind, arg):
    if kind in media or kind in obs_ops or kind == "mic":
        return
    if (
        kind == "hotkey"
        and 1 <= len(arg.split("+")) <= 6
        and all(k.strip().lower() in keys for k in arg.split("+"))
    ):
        return
    if (
        kind == "website"
        and urlsplit(arg).scheme in ("https", "http")
        and urlsplit(arg).hostname
    ):
        return
    if (
        kind == "open"
        and len(arg) > 3
        and arg[1:3] == ":\\"
        and arg[0].isalpha()
        and '"' not in arg
    ):
        return
    if kind in ("app+", "app-") and arg.strip():
        return
    raise ValueError(kind)


def execute(kind, arg):
    check(kind, arg)
    if kind in ("open", "website"):
        if kind == "open" and not os.path.exists(arg):
            raise FileNotFoundError()
        os.startfile(arg)
        return
    if kind in ("mic", "app+", "app-"):
        import comtypes

        comtypes.CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities

            if kind == "mic":
                vol = AudioUtilities.GetMicrophone().EndpointVolume
                vol.SetMute(int(not vol.GetMute()), None)
                return
            found = False
            for session in AudioUtilities.GetAllSessions():
                if session.Process and session.Process.name().lower() == arg.lower():
                    vol = session.SimpleAudioVolume
                    vol.SetMasterVolume(
                        min(
                            1,
                            max(
                                0,
                                vol.GetMasterVolume()
                                + (0.05 if kind == "app+" else -0.05),
                            ),
                        ),
                        None,
                    )
                    found = True
            if not found:
                raise LookupError()
        finally:
            comtypes.CoUninitialize()
        return
    codes = (
        media[kind]
        if kind in media
        else [keys[k.strip().lower()] for k in arg.split("+")]
    )
    for code in codes:
        u.keybd_event(code, 0, int(code >= 160), 0)
    time.sleep(0.035)
    for code in reversed(codes):
        u.keybd_event(code, 0, 2 + int(code >= 160), 0)


async def obs(kind):
    def digest(s):
        return base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()

    async with asyncio.timeout(
        5
    ), aiohttp.ClientSession() as session, session.ws_connect(
        "ws://127.0.0.1:4455"
    ) as ws:
        auth = (await ws.receive_json())["d"].get("authentication")
        data = {"rpcVersion": 1, "eventSubscriptions": 0}
        if auth:
            data["authentication"] = digest(
                digest(os.getenv("DECKLY_OBS_PASSWORD", "") + auth["salt"])
                + auth["challenge"]
            )
        await ws.send_json({"op": 1, "d": data})
        if (await ws.receive_json())["op"] != 2:
            raise PermissionError()
        await ws.send_json({"op": 6, "d": {"requestType": kind, "requestId": "1"}})
        if not (await ws.receive_json())["d"]["requestStatus"]["result"]:
            raise RuntimeError()


def steps(b):
    if b["kind"] == "sequence":
        lines = b["arg"].strip().splitlines()
        if not 1 <= len(lines) <= 10:
            raise ValueError()
        return [(line.partition(" ")[0], line.partition(" ")[2]) for line in lines]
    return [(b["kind"], b["arg"])]


async def run(b):
    for kind, arg in steps(b):
        check(kind, arg)
        if kind in obs_ops:
            await obs(kind)
        else:
            await asyncio.to_thread(execute, kind, arg)
        if b["kind"] == "sequence":
            await asyncio.sleep(0.2)
