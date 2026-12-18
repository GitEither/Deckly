"""Optional read-only Windows performance counters and LibreHardwareMonitor WMI."""

import ctypes as c
from ctypes import wintypes as w


class Value(c.Structure):
    _fields_ = [("status", w.DWORD), ("value", c.c_double)]


class Item(c.Structure):
    _fields_ = [("name", w.LPWSTR), ("data", Value)]


class GPU:
    def __init__(self):
        self.api = c.WinDLL("pdh")
        self.q = w.HANDLE()
        self.h = w.HANDLE()
        if self.api.PdhOpenQueryW(
            None, 0, c.byref(self.q)
        ) or self.api.PdhAddEnglishCounterW(
            self.q, r"\GPU Engine(*)\Utilization Percentage", 0, c.byref(self.h)
        ):
            raise OSError()
        self.api.PdhCollectQueryData(self.q)

    def read(self):
        if self.api.PdhCollectQueryData(self.q):
            return None
        size = w.DWORD()
        count = w.DWORD()

        def fetch(buf):
            return self.api.PdhGetFormattedCounterArrayW(
                self.h, 512, c.byref(size), c.byref(count), buf
            )

        fetch(None)
        if not 0 < size.value < 16000000:
            return None
        buf = c.create_string_buffer(size.value)
        if fetch(buf):
            return None
        totals = {}
        for item in c.cast(buf, c.POINTER(Item))[: count.value]:
            if item.data.status in (0, 1):
                key = item.name.partition("luid_")[2]
                totals[key] = totals.get(key, 0) + item.data.value
        return min(100, round(max(totals.values()))) if totals else None


def temperature():
    import comtypes
    from comtypes.client import CreateObject

    comtypes.CoInitialize()
    try:
        svc = CreateObject("WbemScripting.SWbemLocator", dynamic=True).ConnectServer(
            ".", r"root\LibreHardwareMonitor"
        )
        values = [
            float(s.Value)
            for s in svc.ExecQuery(
                "SELECT * FROM Sensor WHERE SensorType='Temperature'"
            )
            if "cpu" in str(s.Identifier).lower()
        ]
        if values:
            return round(max(values))
    except Exception:
        return None
    finally:
        comtypes.CoUninitialize()
