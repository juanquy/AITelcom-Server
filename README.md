# Telcom AI Server (Self-Hosted, No Copilot)

An in-house, Fedora-first AI platform to build agentic automation for fiber and wireless networks. No Microsoft Copilot or external calls required. Run locally via Docker Compose or deploy HA on Kubernetes.

## Highlights
- FastAPI service exposing `/chat` and `/actions` for agent workflows
- Pluggable LLM backends: on-prem vLLM/TensorRT-LLM; offline mock for dev
- Tooling interface for network read/act (dry-run by default)
- RAG-ready structure for SOPs/runbooks (optional component)
- Kubernetes manifests for HA and GPU acceleration

## Quick Start (Local)
- Requirements: Python 3.10+, Docker, docker-compose
- Copy `.env.example` to `.env` and adjust if needed
- Build and run: `docker compose -f infra/compose/docker-compose.yml up --build`
- Test: `curl -s http://localhost:8080/healthz`

## Endpoints
- `POST /chat` → basic assistant with guardrails
- `POST /actions/plan` → propose change plan (dry-run)
- `GET /healthz` → liveness check

## Kubernetes (HA)
- Build and push `telcom-ai-server:dev` to your registry (or change image)
- Apply manifests in `infra/k8s`: `kubectl apply -f infra/k8s/`
- Optional GPU LLM: deploy `vllm` statefulset, set `LLM_PROVIDER=vllm`

## GPU Server Prep (Fedora 42)
- Install NVIDIA Driver and NVIDIA Container Toolkit (Docker/Containerd)
- Optional Kubernetes: k3s or kubeadm + NVIDIA GPU Operator
- Ensure image access or use a private/offline registry
- Obtain model files (Llama/Mistral/Qwen) on fast local NVMe

### Run with vLLM (single node)
1. Place your model under `/models/model` on the GPU server
2. Uncomment the `vllm` service in `infra/compose/docker-compose.yml` and mount `/models`
3. Set `.env`: `LLM_PROVIDER=vllm`, `LLM_BASE_URL=http://vllm:8000`, `LLM_MODEL=<your_model_name>`
4. Start: `docker compose -f infra/compose/docker-compose.yml up --build`

### Kubernetes with GPUs
- Install NVIDIA GPU Operator, then deploy `infra/k8s/vllm-statefulset.yaml` (adjust model volume)
- Set env in `server-deployment.yaml` to `LLM_PROVIDER=vllm` and point `LLM_BASE_URL` at the vLLM service
- Scale server replicas and add Ingress as needed

## Single Server with Incus (LXD)
- Why: Avoid Docker; run the app inside an Incus container with optional GPU passthrough and Ollama in a second GPU container.
- Prereqs: Install and init Incus on Fedora (`dnf install incus incus-client` or follow Incus docs), run `incus admin init` to create `incusbr0` and a storage pool. Install NVIDIA drivers on the host if you need GPU.

### Deploy server container
- Create tuned profiles (one-time): `scripts/incus/create_profiles.sh`
- Launch with cloud-init and mount this repo into the container:
  - CPU-only: `PROFILE=ai-cpu scripts/incus/deploy_server.sh`
  - Big GPU: `PROFILE=ai-gpu-big scripts/incus/deploy_server.sh`
- This will:
  - Ensure the selected profile exists with appropriate limits (CPU-only or GPU)
  - Launch `images:fedora/42` as `ai-server` and bootstrap a Python venv
  - Mount your repo into `/opt/telcom-ai` and start the systemd unit
- Open: `http://<ai-server-ip>:8080/ui`

### Deploy Ollama GPU container (optional)
- `scripts/incus/deploy_ollama.sh`
- Add a proxy to expose 11434 if needed:
  - `incus config device add ai-ollama proxy11434 proxy listen=tcp:0.0.0.0:11434 connect=tcp:127.0.0.1:11434`
- In UI or `.env`, set `LLM_PROVIDER=ollama` and `LLM_BASE_URL=http://<ollama-ip>:11434`

Attach host models directory
- Generic helper (works for any instance):
  - `scripts/incus/attach_models.sh <instance> /path/to/models [/models] [models] [ro|rw]`
  - Example (Ollama): `scripts/incus/attach_models.sh ai-ollama /opt/models /models models ro`
  - Example (server for vLLM): `scripts/incus/attach_models.sh ai-server /opt/models /models models ro`
- Auto-attach during Ollama deploy:
  - `MODELS_HOST_PATH=/opt/models scripts/incus/deploy_ollama.sh`

### Deploy vLLM GPU container (optional)
- `scripts/incus/deploy_vllm.sh`
- Attach host models at launch:
  - `MODELS_HOST_PATH=/opt/models scripts/incus/deploy_vllm.sh`
- Expose port 8000 (OpenAI API):
  - `incus config device add ai-vllm proxy8000 proxy listen=tcp:0.0.0.0:8000 connect=tcp:127.0.0.1:8000`
- In UI or `.env`, set `LLM_PROVIDER=vllm` and `LLM_BASE_URL=http://<vllm-ip>:8000`

Update vLLM args post-deploy (systemd override)
- Change model/path or tuning flags without rebuilding the container:
  - `scripts/incus/vllm_override.sh ai-vllm --model /models/model --dtype auto --tensor-parallel-size 2`
- The helper writes a drop-in at `/etc/systemd/system/vllm.service.d/override.conf`, reloads systemd, and restarts vLLM.

Notes:
- If you prefer CPU-only, you can skip the GPU profile; the app runs fine in mock mode.
- You can attach additional host storage (e.g., models) with `incus config device add <inst> models disk source=/models path=/models`.

## Fedora 42 Deployment Scripts
Scripts live under `scripts/fedora42/` and require root (sudo):
- `00_prereqs.sh`: system update, dev tools, SELinux check
- `10_nvidia_driver.sh`: installs RPM Fusion akmod-nvidia + CUDA userspace
- `20_docker_nvidia_container_toolkit.sh`: installs Docker Engine and NVIDIA Container Toolkit
- `30_k3s_gpu_operator.sh`: installs k3s and NVIDIA GPU Operator via Helm
- `30_kubeadm_gpu_operator.sh`: prepares kubeadm control-plane prerequisites
- `40_deploy_vllm_compose.sh`: guidance to run vLLM with Docker Compose
- `40_deploy_vllm_k8s.sh`: applies vLLM StatefulSet in Kubernetes
- `41_install_ollama.sh`: installs Ollama service (systemd) on Fedora
- `42_configure_server_for_ollama.sh`: switches `.env` to use Ollama provider

### Ollama as Provider
- Start Ollama (systemd or Docker). Pull a model, e.g., `ollama pull llama3:8b`.
- Set `.env` to:
  - `LLM_PROVIDER=ollama`
  - `LLM_BASE_URL=http://ollama:11434`
  - `LLM_MODEL=llama3:8b` (or another)
- Start the server via Compose or K8s. The server uses Ollama’s OpenAI-compatible `/v1` API.

### Model Recommendations (Agentic NetOps)
- General reasoning: Llama 3.1 8B/70B, Qwen2.5 7B/14B
- Tool use/coding: Qwen2.5-Coder 7B, DeepSeek-Coder 6.7B
- Latency vs. quality: start with 7–13B; add 70B for complex RCA when GPUs allow

## Repo Layout
```
services/
  server/
    main.py           # FastAPI app + agent
    llm.py            # LLM client (vLLM or mock)
    tools/
      network.py      # network tool stubs (read/dry-run)
      rag.py          # RAG hooks (optional)
  requirements.txt
infra/
  compose/
    docker-compose.yml
  k8s/
    namespace.yaml
    server-deployment.yaml
    server-service.yaml
    vllm-statefulset.yaml (optional)
.env.example
```

## Principles
- No external calls by default; everything on-prem
- Guardrails: dry-run, approvals, full audit trail points
- GitOps-ready (manifests kept in repo)

## Next
- Wire actual device access via gNMI/NETCONF/NAPALM
- Add SSO (Keycloak) and API Gateway
- Ingest telemetry and documents for RAG

## Configuration
- `LLM_PROVIDER`: `mock` (default, offline) or `vllm` for on-prem inference
- `LLM_BASE_URL`: base URL for OpenAI-compatible endpoint (when using vLLM)
- `LLM_MODEL`: model name served by vLLM (e.g., `llama-3-8b-instruct`)
- `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`: generation controls

Security note: By default, the server makes no outbound calls and performs no device changes. All tools are read-only stubs and change execution is modeled as plans with pre-checks and rollback steps.

## Compose Profiles
- Ollama: `make compose-ollama` (starts Ollama + server; set `.env` as needed)
- vLLM: `make compose-vllm` (expects model at `/models/model` on host)

## Air-Gapped Usage
See `scripts/fedora42/50_airgap_prep.md` for staging RPMs, images, and models offline, and `scripts/fedora42/52_load_images_compose.sh` to load saved images.

## Cisco Demo Integration (Optional)
- Build plugin image: `make build-plugins`
- Set `.env`: `CISCO_HOST`, `CISCO_USERNAME`, `CISCO_PASSWORD`
- Try via chat:
  - Facts: `{"input":"facts cisco"}`
  - Interface: `{"input":"intf cisco GigabitEthernet0/0"}`

## Other Vendor Adapters (Optional)
- Juniper (Junos): set `JUNOS_HOST`, `JUNOS_USERNAME`, `JUNOS_PASSWORD`
  - Facts: `{"input":"facts junos"}` or `{"input":"facts <JUNOS_HOST>"}`
  - Interface: `{"input":"intf junos ge-0/0/1"}`
  - Plan-only change: `{"input":"plan junos: set interfaces ge-0/0/1 disable"}`
- Nokia SR OS: set `NOKIA_HOST`, `NOKIA_USERNAME`, `NOKIA_PASSWORD`
  - Facts: `{"input":"facts nokia"}`
  - Interface: `{"input":"intf nokia 1/1/c1/1"}`
  - Plan-only change: `{"input":"plan nokia: configure router interface ..."}`
- Cambium (cnMaestro API): set `CAMBIUM_BASE_URL`, `CAMBIUM_API_TOKEN`
  - List devices: `{"input":"facts cambium"}`
  - Device details: `{"input":"facts cambium:<device_id>"}`
  - Interface: `{"input":"intf cambium:<device_id> wlan0"}`

Notes:
- These adapters are read-only or plan-only; no live changes are executed.
- NAPALM plugin install is optional; build the plugin image with `make build-plugins` if you need device access.

## Zabbix + Sandvine Correlation
- Endpoint: `POST /correlate`
- Input: Zabbix events, Sandvine metrics, and a `site_map` mapping device IDs to site IDs.
- Output: Correlated incidents per site/time window with confidence and evidence.
- Example payload: `examples/correlation/sample_request.json`
- Example: `curl -X POST localhost:8080/correlate -H 'Content-Type: application/json' --data @examples/correlation/sample_request.json | jq`

How it works (MVP):
- Buckets events and metrics by site using `site_map`.
- Uses a time window (default 300s) to join signals.
- Flags anomalies from metrics (loss >= 5%, latency >= 50ms, near-zero traffic).
- Produces a confidence score based on event severity and metric anomalies.

Next steps (optional):
- Persist events/metrics in Postgres + materialize views for faster queries.
- Add Kafka/Redpanda ingestion and streaming correlation.
- Enrich with CMDB/site inventory for robust mapping and deduplication.

## Web UI (Settings)
- Endpoint: `GET /ui` to view and edit settings for:
  - Admin UI token (required to save changes)
  - Zabbix webhook token and field mapping
  - Sandvine ingest token and export field mapping
- Saving requires the admin token (set `ADMIN_UI_TOKEN` in `.env` or first save it via the UI).
- Settings are stored in `data/config.json` (mount a volume for persistence in production).

### Optional SSO and Database
- Database: set `DATABASE_URL` (default `sqlite:///data/app.db`). The server auto-creates tables and stores events/metrics.
- Cookie secret: set `UI_COOKIE_SECRET` to secure session cookies.
- OIDC SSO (optional, for `/ui`): set `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `OIDC_CALLBACK_URL` (coming soon). For now, the UI uses the admin token for write actions.

### Zabbix Webhook (Push) Setup
- Configure a Zabbix Media type (Webhook) to POST to your server: `http(s)://<server>/webhooks/zabbix`.
- Add HTTP header `X-Zabbix-Token: $ZABBIX_WEBHOOK_TOKEN` (set it in `.env`).
- Payload: send either a single event object or `{ "events": [ ... ] }`. Fields auto-mapped: `host`/`hostname`, `name`, `severity`/`priority`, `status`/`event_status`, and timestamp (`ts` or `date+time`).
- Verify: `curl http://localhost:8080/events/zabbix` to see recent events accepted.

### Sandvine Metrics Ingest (Pull or Push)
- Push mode: POST to `POST /ingest/sandvine` with a JSON array of metrics `{ device_id, ts, traffic_bps, latency_ms?, packet_loss? }`. Add header `X-Token: $SANDVINE_INGEST_TOKEN` if configured.
- Pull mode: implement a small poller that converts your Sandvine export/API into that JSON and posts periodically.

## Observability
- Metrics endpoint: `GET /metrics` (Prometheus format)
- Built-in metrics:
  - `http_requests_total{method,path,status}` and `http_request_duration_seconds{method,path}`
  - `webhook_events_total{source="zabbix|sandvine"}`
  - `correlation_incidents_total` and `correlation_duration_seconds`
- Compose stack: `make compose-monitoring` exposes Prometheus on `:9090` and Grafana on `:3000`.
- Grafana: auto-provisioned Prometheus datasource and dashboard “Telcom AI Server”. Default creds `admin/admin`.

### Kubernetes scraping
- Pod annotations added for Prometheus to scrape `/metrics` on port 8080.
- If using Prometheus Operator, apply `infra/k8s/servicemonitor.yaml` (adjust `release` label to match your stack).

## Compose with Postgres
- Start server + Postgres: `make compose-db`
- Data persists in a `pgdata` volume; server reads `DATABASE_URL=postgresql://telcom:change_me@postgres:5432/telcomai`.

## Systemd (bare metal, no containers)
- Copy repo to `/opt/telcom-ai` and create a `telcom` user/group with access.
- Install the service file:
  - `sudo cp infra/systemd/telcom-ai.service /etc/systemd/system/`
  - `sudo systemctl daemon-reload && sudo systemctl enable --now telcom-ai`
- Set environment via `/etc/systemd/system/telcom-ai.service.d/env.conf` or `.env` in the working directory; ensure `data/` exists for settings/SQLite.
