# Security Policy

## Scope

This repository is a software simulation — a Flask web app with no physical hardware, no real
ROS installation, and no real network of IoT sensors behind it. It is **not production
software** and carries no security guarantees.

## Known characteristics

| | Characteristic |
|---|---|
| 🔓 | **`app.py` runs with `debug=True`.** Flask's debug mode exposes the interactive debugger (arbitrary code execution) if an unhandled exception reaches it, and is only appropriate for local development. Don't run this with debug mode on anywhere reachable by anyone but you. |
| 🔓 | **No authentication on the REST API.** Anyone who can reach the Flask port can toggle actuators, move the simulated robot, and read all simulated sensor data. There is no login, token, or ACL. |
| 🌐 | **Plain HTTP, no TLS.** All traffic between the browser and the Flask app is unencrypted. |
| 🎙️ | **Voice input is processed entirely client-side** via the browser's Web Speech API — audio is not sent to this application's backend, but is subject to whatever policy your browser/OS applies to that API (commonly a cloud speech-recognition service on the browser vendor's side). |
| 📄 | **No input schema validation** beyond a presence check on API bodies. |

## Before you deploy this anywhere real

1. **Never run with `debug=True`** outside local development
2. **Keep this off untrusted networks** — a local machine or an isolated network only
3. **Add authentication** before exposing the dashboard beyond a trusted LAN
4. **Add TLS** if this ever needs to leave localhost

## Reporting a vulnerability

If you find a security issue in this code, please open an issue describing it. This is an
educational/research repository with a single maintainer — there's no formal disclosure SLA, but
I'll look at it.

## Supported versions

There are no tagged releases; only the current state of the default branch is maintained.

This code is provided for **educational purposes**, without warranty, under the [MIT License](LICENSE).
