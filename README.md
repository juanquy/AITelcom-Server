# Telcom AI Server (Self-Hosted, No Copilot)

An in-house, Ubuntu/Debian-first AI platform to build agentic automation for fiber and wireless networks. No Microsoft Copilot or external calls required. Primary deployment target: LXD containers (Linux Containers). Legacy Docker/Kubernetes assets remain for reference.

## Highlights
- FastAPI service exposing `/chat`, `/actions`, web UI, and webhooks
- Pluggable LLM backends: on-prem vLLM/Ollama; offline mock for dev
- Network tools and action planning with approvals (dry-run by default)
- Time-series friendly DB schema; optional TimescaleDB hypertables
- Built-in NOC Console UI with charts and chat; Prometheus metrics

## Quick Start (Ubuntu Bare Metal / LXC)
- **Supported OS**: Ubuntu 22.04+ (VM, LXC, Incus, or Bare Metal)
- **Installation**:
  1. Clone the repo to `/opt/telcom-ai` (or your preferred location).
  2. Run the installer as root: `sudo bash deploy/install.sh`
     - This installs system deps, creates a `telcom` user, sets up PostgreSQL, and creates the Python venv.
  3. Edit `/opt/telcom-ai/.env` with your settings (Zabbix, LLM, etc.).
  4. Start the service: `sudo systemctl restart telcom-server`
- **Access**:
  - UI: `http://<ip>:8080/ui`
  - Console: `http://<ip>:8080/console`

## Quick Start (LXD - Legacy)
- Requirements: LXD (`lxd init` done), Python 3.10+ on host
- Copy `.env.example` to `.env` and adjust if needed (LLM defaults to mock)
- Create profiles and launch the server container:
  - `make lxd-profiles`
  - `make lxd-server`
- Find the container IP and test:
  - `lxc list ai-server` (grab IP)
  - `curl -s http://<ip>:8080/healthz`

## Features & Integrations

### Zabbix Integration
- **Active Monitoring**: The Agent can query active problems and item history.
- **Charts**: The NOC Console (`/console`) features a "Zabbix Charts" panel to visualize time-series data.
- **Configuration**: Set `ZABBIX_URL` and `ZABBIX_API_TOKEN` in `.env`.

### Agent Capabilities
- **Semantic Routing**: Uses LLM to intelligently route user queries to the correct tool (e.g., "Check status of router1").
- **Network Tools**:
  - **NAPALM**: Connects to real devices (Cisco, Juniper, Nokia) if credentials are provided.
  - **Simulation Mode**: Set `SIMULATION_MODE=1` to use realistic mock data for development.

### Deployment
- **Ubuntu**: Native support via `deploy/install.sh` and systemd.
- **Docker**: `infra/compose/` contains Docker Compose files (legacy/dev).

## Endpoints
- `GET /healthz`: liveness
- `GET /health/summary`: service checks (DB, STT/TTS, LLM, flow)
- `GET /metrics`: Prometheus metrics
- `POST /chat`: basic assistant with guardrails
- `POST /actions/plan`: propose change plan (dry-run)
- `GET /api/zabbix/history`: Proxy endpoint for Zabbix historical data
- UI: `/`, `/overview`, `/console`, `/login`, `/logout`, admin pages under `/admin/*`

## LXD Extras
- Ollama GPU container: `make lxd-ollama` (then set `LLM_PROVIDER=ollama`)
- vLLM GPU container: `make lxd-vllm` and attach models to `/models`
- Expose ports with proxy devices, e.g. `lxc config device add ai-vllm proxy8000 proxy listen=tcp:0.0.0.0:8000 connect=tcp:127.0.0.1:8000`

## GPU Server Prep (Fedora 42)
- Install NVIDIA Driver and NVIDIA Container Toolkit (Docker/Containerd)
- Optional Kubernetes: k3s or kubeadm + NVIDIA GPU Operator
- Ensure image access or use a private/offline registry
- Place model files (Llama/Mistral/Qwen) on fast local NVMe

### vLLM (single node)
1. Place your model under `/models/model` on the GPU server
2. Launch vLLM LXD: `make lxd-vllm` (attach `/models`)
3. Set `.env`: `LLM_PROVIDER=vllm`, `LLM_BASE_URL=http://<vllm_ip>:8000`, `LLM_MODEL=<your_model>`

### Ollama
- `make lxd-ollama`, then set:
  - `LLM_PROVIDER=ollama`
  - `LLM_BASE_URL=http://<ollama_ip>:11434`
  - `LLM_MODEL=llama3:8b` (or another)

## Single Server with LXD
- Why: Avoid Docker; run the app inside an LXD container with optional GPU passthrough and Ollama/vLLM in additional GPU containers.
- Prereqs: Install and init LXD (`sudo snap install lxd && sudo lxd init`), ensure NVIDIA drivers if using GPUs.

### Deploy server container
- Create tuned profiles (one-time): `scripts/lxd/create_profiles.sh`
- Launch with cloud-init and mount this repo (auto-detects Ubuntu vs Fedora):
  - CPU-only: `PROFILE=ai-cpu scripts/lxd/deploy_server.sh`
  - Big GPU: `PROFILE=ai-gpu-big scripts/lxd/deploy_server.sh`
  - Ubuntu image: `IMAGE=images:ubuntu/22.04 scripts/lxd/deploy_server.sh`
  - Fedora image: `IMAGE=images:fedora/42 scripts/lxd/deploy_server.sh`
- This will:
  - Ensure the selected profile exists with appropriate limits (CPU-only or GPU)
  - Launch the instance as `ai-server` and bootstrap a Python venv
  - Mount your repo into `/opt/telcom-ai` and start the systemd unit
- Open: `http://<ai-server-ip>:8080/ui`

### Attach host models directory
- Helper for any instance:
  - `scripts/lxd/attach_models.sh <instance> /path/to/models [/models] [models] [ro|rw]`
- Examples:
  - `scripts/lxd/attach_models.sh ai-ollama /opt/models /models models ro`
  - `scripts/lxd/attach_models.sh ai-server /opt/models /models models ro`

## Fedora 42 Deployment Scripts
- Under `scripts/fedora42/` (require sudo): drivers, container toolkit, k3s/kubeadm GPU operator, and helpers to deploy vLLM/Ollama.

## Model Recommendations (Agentic NetOps)
- General reasoning: Llama 3.1 8B/70B, Qwen2.5 7B/14B
- Tool use/coding: Qwen2.5-Coder 7B, DeepSeek-Coder 6.7B
- Start with 7–13B for latency; add 70B for complex RCA when GPUs allow

## Repo Layout
```
services/
  server/
    main.py              # FastAPI app + UI + orchestration
    llm.py               # LLM client (OpenAI-compatible or mock)
    db.py                # SQLAlchemy models and helpers
    auth.py              # Sessions + local/Entra auth hooks
    metrics.py           # Prometheus middleware and counters
    agent/               # Orchestrator + tool registry
    integrations/        # Zabbix, Sandvine parsers and hooks
    collectors/          # SNMP/NAPALM poller, synthetic probes
    tools/               # Network tool stubs (read/dry-run), RAG hooks
    templates/           # Jinja2 templates for UI
  requirements.txt
infra/
  lxd/ k8s/ compose/     # Deployment assets (LXD-first)
deploy/                  # Bare metal / LXC deployment scripts
examples/                # Sample YAMLs for devices/sites/apps/ASN
.env.example
```

## Principles
- On-prem by default; no external calls unless configured
- Guardrails: dry-run, approvals, full audit trail points
- GitOps-friendly; predictable configs and manifests

## Configuration (env)
- LLM:
  - `LLM_PROVIDER`=`mock|vllm|ollama` (default `mock`)
  - `LLM_BASE_URL` (when using vLLM/Ollama OpenAI-compatible `/v1`)
  - `LLM_MODEL`, `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`
- Web UI:
  - `UI_COOKIE_SECRET` (session signing)
- Database:
  - `DATABASE_URL` (default `sqlite:///data/app.db`)
  - `USE_TIMESCALE=1` to enable hypertables and continuous aggregates (Postgres only)
- Auth (local built-in):
  - `ADMIN_USERNAME`, `ADMIN_PASSWORD`; `USER_USERNAME`, `USER_PASSWORD`
- Auth (Entra ID / Azure AD):
  - `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI`
  - `ENTRA_ADMIN_EMAILS` or group IDs via `ENTRA_ADMIN_GROUP_IDS`/`ENTRA_USER_GROUP_IDS`
- Pollers & Synthetic:
  - `ENABLE_POLLERS=1`, `DEVICE_CONFIG=./data/devices.yaml`, `POLL_INTERVAL_SEC=60`
  - `ENABLE_SYNTHETIC=1`, `SYNTHETIC_CONFIG=./data/synthetic.yaml`
- Flow + Taxonomies:
  - `SITES_CONFIG`, `APPS_CONFIG`, `ASN_CONFIG`, `ASN_PREFIXES`
- Optional STT/TTS backends:
  - `STT_BASE_URL`, `TTS_BASE_URL`
- Zabbix:
  - `ZABBIX_URL`, `ZABBIX_API_TOKEN`

Security note: By default, tools are read-only stubs and change execution is modeled as plans with pre-checks and rollback steps. The server makes no outbound calls unless configured.

## Security/Prod Tips
- Set a strong `UI_COOKIE_SECRET`; serve over HTTPS and enable secure cookies via your reverse proxy.
- Limit login attempts: built-in backoff is enabled for local auth; consider front-door rate limiting at the proxy/load balancer as well.
- Configure webhook tokens for any external push (Zabbix/Sandvine) and filter by source IP at your edge.
- Prefer Postgres with Timescale for production and persistent volumes for `data/`.
- Run behind a reverse proxy that adds `X-Request-ID` and forwards logs; server also issues its own request IDs.

## TimescaleDB (optional, recommended)
- Set `DATABASE_URL` to Postgres and `USE_TIMESCALE=1`.
- On startup the app attempts to enable Timescale, create hypertables, 5‑minute rollups for key tables, and retention policies.
- `make lxd-postgres` launches a Postgres container (tries to enable Timescale on Ubuntu images).

## Flow Ingest
- Deploy a flow collector via LXD: `make lxd-flow SITE_ID=<site> POST_URL=http://<server-ip>:8080/ingest/flow`
- The collector runs `pmacct` to capture sFlow/NetFlow/IPFIX and forwards JSON summaries to `/ingest/flow`.
- Exporters: sFlow 6343, NetFlow 2055, IPFIX 4739.
- The server maps `app` (proto/port) and direction; offline ASN attribution is supported via `ASN_PREFIXES` and `ASN_CONFIG` seeds.

## Metrics and Observability
- Prometheus: `GET /metrics` (includes HTTP, webhook, correlation, and LLM metrics)
- Health summary: `GET /health/summary`
- Built-in NOC Console at `/console` with ECharts-based dashboards and chat

## Development
- Quick run:
  - `make venv` (create venv and install deps)
  - `make dev-run` (runs uvicorn factory with reload)
- Manual run:
  - `UVICORN_RELOAD=1 uvicorn services.server.main:create_app --factory --host 0.0.0.0 --port 8080`
- Notes:
  - Copy `.env.example` → `.env` and tweak providers
  - Templates under `services/server/templates/`

### Local Bootstrap (no GPU, mock LLM)
- `make dev-bootstrap`
  - Creates `data/`, copies `.env.example` to `.env` with safe defaults
  - Sets `DATABASE_URL=sqlite:///data/app.db`, `LLM_PROVIDER=mock`, disables pollers
  - Generates a random `UI_COOKIE_SECRET`
  - Creates `.venv`, installs requirements, initializes DB
- `make dev-run` to start the server (hot reload)
- `make dev-seed` to populate demo data for the last 60 minutes (traffic, alarms, flows, synthetic)
- Browse: `http://localhost:8080/overview` and `http://localhost:8080/console`

## Testing
- Run unit tests: `pytest tests/`
- Run specific test: `pytest tests/test_orchestrator.py`

## Legacy (Compose/Kubernetes)
Compose and Kubernetes assets live under `infra/compose` and `infra/k8s`. These are retained for reference; LXD is the supported path.

—

Questions or requests? Open an issue or PR.
