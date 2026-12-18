# Security model

Use only on an isolated, trusted private LAN. Traffic uses cleartext HTTP and WS. A network observer can steal credentials and an active attacker can replace the web client. Do not forward the port or expose it through a tunnel. Never approve a code you did not initiate.

The server checks IPv4 ranges, Host and WebSocket Origin. Editing requires a random per-process credential on loopback. A one-use QR secret travels in a URL fragment and is consumed on first valid request. The desktop approves the displayed PIN. Browser storage retains a bearer secret. The host stores its SHA-256 digest. Revocation removes the digest and closes associated sockets.

Authorized devices can operate the foreground desktop, including keyboard shortcuts and pointer movement if configured. Keep sensitive windows closed. Imported profiles can launch executable files and shortcuts. Review them as carefully as software before importing. Run without elevation. Treat deckly.json, exports, QR codes and browser storage as sensitive.

Report issues privately to the repository maintainer through GitHub private vulnerability reporting once enabled. Until then use a private maintainer channel. Omit credentials and personal configuration from reports.
