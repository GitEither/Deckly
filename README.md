![Deckly](docs/banner.svg)

[![Windows build](https://github.com/GitEither/Deckly/actions/workflows/windows.yml/badge.svg)](https://github.com/GitEither/Deckly/actions/workflows/windows.yml) · **[Download for Windows x64](https://github.com/GitEither/Deckly/releases/tag/v0.1.0)**

**Windows 10/11 x64** · **MIT** · **Preview 0.1.0**

Five starter profiles · Six languages · Light and dark themes

> [!IMPORTANT]
> Only pair on a trusted network. Traffic is unencrypted. Never share a live pairing code or your deckly.json file.

[Русский](README.ru.md) · [Build](docs/BUILD.md) · [Architecture](docs/ARCHITECTURE.md) · [Security](SECURITY.md)

Deckly turns a phone browser into a customizable Windows controller. No account, phone app, subscription, analytics or cloud relay.

![Dashboard](docs/dashboard.png)

## First connection

1. Place Deckly.exe in a writable folder on Windows 10 or 11 with Microsoft Edge WebView2 Runtime. Start it as your normal user. Keep the window open.
2. Connect both devices to a trusted private network. If Windows prompts for firewall access, limit it to private networks. HTTP and WebSocket traffic is unencrypted.
3. Scan the live QR code with your camera. Compare the six digits on both screens before selecting **Allow**. Codes expire in two minutes. The screenshot uses a documentation-only address.
4. Open **Deck Editor**, select a key, choose an action and click **Save key**. Drag to reorder. Settings control language, light or dark appearance, polling and the network adapter. Network changes apply on restart.

## Customize your deck

![Deck Editor](docs/editor.png)

| Portrait | Landscape |
| --- | --- |
| <img src="docs/mobile.png" width="185" alt="Phone controls in portrait"> | <img src="docs/landscape.png" width="520" alt="Phone controls in landscape"> |

## Actions

Use a full local path for files, games and folders. Websites require HTTP or HTTPS. Enter shortcuts such as `Ctrl+Shift+S`. For per-app volume enter the executable name including .exe. Profile auto-switching uses the same process name format. A folder key jumps to a page by its one-based number. Timers take seconds. Tap again to reset. Swipe horizontally to change pages.

A sequence accepts up to ten lines. Each contains one built-in action and its optional argument, for example

```text
play
hotkey Ctrl+Shift+S
```

OBS uses WebSocket v5 on localhost port 4455. Set DECKLY_OBS_PASSWORD in the launching environment for authenticated OBS. Start the replay buffer before saving it. CPU temperature needs an existing LibreHardwareMonitor WMI provider. GPU readings use Windows GPU Engine counters. Unavailable readings show a dash.

[Phone portrait](docs/mobile.png) · [Landscape](docs/landscape.png) · [Light theme](docs/light.png)

See [project status](PROJECT_STATUS.md) for limitations. Lucide icons are distributed under their [original license](docs/LUCIDE-LICENSE).
