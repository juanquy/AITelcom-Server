.PHONY: help compose-up compose-down build run k8s-apply k8s-delete \
        lxd-profiles lxd-server lxd-ollama lxd-vllm lxd-postgres lxd-flow \
        lxd-stt lxd-tts dev-run venv dev-bootstrap dev-seed

help:
	@echo "LXD: lxd-profiles, lxd-server, lxd-ollama, lxd-vllm"
	@echo "Legacy: compose-up, compose-down, compose-ollama, compose-vllm, compose-db, compose-monitoring, build, build-plugins, run, k8s-apply, k8s-apply-all, k8s-delete"
	@echo "Dev: venv, dev-run"

venv:
	python3 -m venv .venv && . .venv/bin/activate && pip install -U pip && pip install -r services/requirements.txt

dev-run:
	bash scripts/dev_run.sh

dev-bootstrap:
	bash scripts/dev_bootstrap.sh

dev-seed:
	. .venv/bin/activate && python scripts/seed_demo.py

# LXD-first deployment
lxd-profiles:
	bash scripts/lxd/create_profiles.sh

lxd-server:
	bash scripts/lxd/deploy_server.sh

lxd-ollama:
	bash scripts/lxd/deploy_ollama.sh

lxd-vllm:
	bash scripts/lxd/deploy_vllm.sh

lxd-postgres:
	bash scripts/lxd/deploy_postgres.sh

lxd-flow:
	SITE_ID?=site-unknown
	POST_URL?=http://127.0.0.1:8080/ingest/flow
	bash scripts/lxd/deploy_flow_collector.sh

lxd-stt:
	STT_MODEL?=small.en
	STT_COMPUTE?=auto
	bash scripts/lxd/deploy_stt.sh

lxd-tts:
	bash scripts/lxd/deploy_tts.sh

compose-up:
	docker compose -f infra/compose/docker-compose.yml up --build

compose-down:
	docker compose -f infra/compose/docker-compose.yml down -v

compose-ollama:
	docker compose -f infra/compose/docker-compose.yml -f infra/compose/docker-compose.ollama.yml up --build

compose-vllm:
	docker compose -f infra/compose/docker-compose.yml -f infra/compose/docker-compose.vllm.yml up --build

compose-db:
	docker compose -f infra/compose/docker-compose.yml -f infra/compose/docker-compose.db.yml up --build

compose-monitoring:
	docker compose -f infra/compose/docker-compose.yml -f infra/compose/docker-compose.monitoring.yml up --build

build:
	docker build -t telcom-ai-server:dev -f infra/compose/server.Dockerfile .

build-plugins:
	docker build -t telcom-ai-server:plugins -f infra/compose/server-plugins.Dockerfile .

run:
	uvicorn services.server.main:app --host 0.0.0.0 --port 8080

k8s-apply:
	kubectl apply -f infra/k8s/

k8s-apply-all:
	kubectl apply -f infra/k8s/namespace.yaml && \
	kubectl apply -f infra/k8s/server-pvc.yaml && \
	kubectl apply -f infra/k8s/server-config.yaml && \
	kubectl apply -f infra/k8s/postgres.yaml && \
	kubectl apply -f infra/k8s/server-deployment.yaml && \
	kubectl apply -f infra/k8s/server-service.yaml && \
	kubectl apply -f infra/k8s/ingress.yaml

k8s-delete:
	kubectl delete -f infra/k8s/ --ignore-not-found
