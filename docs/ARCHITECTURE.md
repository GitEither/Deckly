# Architecture

The main thread runs pywebview on Edge Chromium. A dedicated asyncio loop serves bundled files and WebSockets through aiohttp on loopback and one selected RFC1918 IPv4 address. A vanilla JavaScript client renders the desktop editor or the phone panel. No CDN is used.

The desktop sends full deck snapshots. The server validates action types and arguments, replaces the JSON file via a sibling temporary file and distributes a public projection of the active profile. Launch targets and shortcuts stay on the PC. A new revision invalidates stale clicks. Phones submit page and key indexes. The server resolves actions locally. Pointer packets also carry bounded movement deltas.

actions.py wraps Windows keyboard and mouse APIs, file associations, Core Audio and OBS WebSocket. A lock serializes action sequences. sensors.py reads optional counters. The polling interval also controls foreground process detection.

The portable JSON file includes deck, devices, count and optional network settings. Exports contain only deck. The count is flushed at configuration writes and clean shutdown. Timers are local to a panel and reset after configuration changes.
