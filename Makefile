.PHONY: help compose-up compose-down build run k8s-apply k8s-delete

help:
	@echo "Targets: compose-up, compose-down, compose-ollama, compose-vllm, compose-db, compose-monitoring, build, build-plugins, run, k8s-apply, k8s-apply-all, k8s-delete"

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
