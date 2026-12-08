---
name: dev
description: Start the local dev server with live reload for this repo, on http://localhost:5173 and on this PC's Tailscale address. Use when the user types /dev or asks to run, start or open the site locally to see changes.
---

# Dev server

1. Check whether it already runs: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:5173/` -> `200` means
   it does; just give the link.
2. Otherwise start it from the repo root as a background command (it keeps running):
   `node dev.mjs --tailscale`. Wait until the output shows `Dev-server op http://localhost:5173` and the
   `Ook via Tailscale: ...` line (if Tailscale is off it says so and only localhost works; mention that).
3. Give the user both links: http://localhost:5173 and the Tailscale URL from the output. It rebuilds on changes to `web/`, `ontwerpen/` and
   `plattegrond/` and reloads the browser by itself; model changes take about 10 s per design.

To open it on the phone (in the tailnet, connected over adb):
`adb shell am start -a android.intent.action.VIEW -d "<Tailscale URL>"`.

Stop it with TaskStop on that background command when the user asks.
