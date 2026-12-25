# Deploying the ASKAI backend

The backend is the only place that holds provider API keys. Clients only receive a
per‑device token (revocable, rate‑limited). It needs Python ≥ 3.10 and nothing else
(standard library only), or you can use `deploy/selfhost/Dockerfile` (the root `Dockerfile` is the one Render uses).

## 1. Configuration (environment variables)

See `config/backend.example.env`. The minimum is:

```
ASKAI_GEMINI_API_KEY=...          # and/or GROQ / OPENROUTER / OPENAI keys
ASKAI_ADMIN_TOKEN=<long random>   # python -c "import secrets;print(secrets.token_urlsafe(32))"
ASKAI_DB=/data/askai.sqlite3      # must be on persistent storage
ASKAI_TRUST_PROXY=1               # when behind a TLS proxy / PaaS
```

Use the platform's secret manager (Fly secrets, Render env groups, systemd `EnvironmentFile`
with `chmod 600`). Never commit keys. `.gitignore` already blocks `*.env` and `*.sqlite3`.

## 2. Hosting options (HTTPS included)

Prices are approximate as of late 2026. Check the provider's page before deciding.

| Option | HTTPS | Persistent SQLite | Cost / month | Notes |
|---|---|---|---|---|
| **Your own PC + Cloudflare Tunnel** | automatic | yes (local disk) | **free** | `cloudflared tunnel --url http://127.0.0.1:8787`; PC must stay on |
| **Small VPS + Caddy** (Hetzner, DigitalOcean, Vultr…) | automatic (Let's Encrypt) | yes | ~US$4–6 | most control; recommended for a class |
| Oracle Cloud "Always Free" VM + Caddy | automatic | yes | free | free‑tier capacity is sometimes hard to get |
| Fly.io (Docker + 1 GB volume) | automatic | yes (volume) | ~US$2–5 | `fly launch`, `fly volumes create data`, `fly secrets set …` |
| Render (Docker web service + disk) | automatic | needs paid disk | ~US$7+ | the free instance sleeps and has no disk, so not suitable |
| Google Cloud Run | automatic | **no** (stateless) | free tier | needs an external DB, so not recommended with SQLite |

### VPS + Caddy example

```bash
sudo useradd -r askai && sudo mkdir -p /opt/askai /data && sudo chown askai /data
# copy the backend/ folder to /opt/askai, put secrets in /etc/askai.env (chmod 600)
# /etc/systemd/system/askai.service
[Service]
User=askai
WorkingDirectory=/opt/askai
EnvironmentFile=/etc/askai.env
ExecStart=/usr/bin/python3 -m backend.main
Restart=always
# Caddyfile  (Caddy gets and renews the TLS certificate automatically)
askai.example.com {
    reverse_proxy 127.0.0.1:8787
}
```

Set `ASKAI_HOST=127.0.0.1` so only Caddy can reach the backend. Alternatively, run TLS
directly with `ASKAI_TLS_CERT` / `ASKAI_TLS_KEY`.

## 3. AI cost

* **Gemini free tier** (the default): costs nothing, but has per‑model requests‑per‑minute and
  per‑day quotas that Google changes, and free‑tier prompts may be used by Google to improve its
  products. Paid Gemini Flash costs a few cents per 1,000 typical ASKAI requests.
* **Groq** free tier: fast open models, with daily token limits.
* **OpenRouter** `:free` models / `openrouter/free`: free, but rate‑limited and availability varies.
* **OpenAI**: paid only. The key configured here currently has **no credits**, so it is only used as
  the last fallback.

Cost controls built in: per‑client limits (default 15/min, 120/day, 2000/month), a global daily
cap (`ASKAI_GLOBAL_PER_DAY`), a max request size of 96 KB, max output tokens, and failed
provider calls that are not charged to the student. TRACE/REGS self‑check uses 2 provider calls
(set `ASKAI_SELF_CHECK_MODES=` to disable it).

## 4. Administration

```
scripts\admin.bat create-enroll-code "Lab 1" --uses 40 --days 60   # code for the installer
scripts\admin.bat create-client "Teacher PC" --select-model         # direct token (shown once)
scripts\admin.bat list-clients
scripts\admin.bat disable-client c_1234abcd                         # revoke one computer
scripts\admin.bat set-limits c_1234abcd --day 300
scripts\admin.bat usage --days 30
scripts\admin.bat models gemini                                     # live model availability
scripts\admin.bat set-chain "gemini:gemini-3.5-flash,groq:llama-3.3-70b-versatile"
```

Admin HTTP API (Bearer `ASKAI_ADMIN_TOKEN`): `GET /v1/admin/usage`,
`GET /v1/admin/models?provider=gemini`, `POST /v1/admin/chain`.

The enrollment code shipped inside `client_defaults.json` is **not** a provider key. It is
limited‑use, it expires, and each computer that uses it gets its own token. If it leaks, disable
it and issue a new one. Tokens are stored only as SHA‑256 hashes. After repeated failed
authentications an IP is blocked for 15 minutes.

## 5. Build the client package for your server

```
scripts\build_all.bat C:\TASM https://askai.example.com ENR-xxxxxxxx
```

This creates `dist\ASKAI-Package\` (ASKAI-Setup.exe + client_defaults.json + README) and a zip file.
