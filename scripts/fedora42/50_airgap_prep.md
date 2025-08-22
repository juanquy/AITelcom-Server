# Air-Gapped Prep (Fedora 42 + Containers)

This guide outlines how to stage RPMs, container images, and models without Internet access.

## RPMs
- On an Internet-connected mirror host (same Fedora version), run:
  - `dnf download --resolve akmod-nvidia xorg-x11-drv-nvidia-cuda docker-ce docker-ce-cli containerd.io nvidia-container-toolkit nvidia-container-toolkit-base`
  - Copy all RPMs to the air-gapped server at `/opt/rpms/` and install with `dnf install /opt/rpms/*.rpm`.

## Container Images
- On a connected host, pull images and save:
  - `docker pull python:3.11-slim`
  - `docker pull vllm/vllm-openai:latest`
  - `docker pull ollama/ollama:latest`
  - `docker save -o telcom-images.tar python:3.11-slim vllm/vllm-openai:latest ollama/ollama:latest`
- Transfer `telcom-images.tar` to the server and load:
  - `docker load -i telcom-images.tar`

## Models
- Download model weights to an encrypted external drive (check license compliance).
- Place on the server NVMe at `/models/model` (for vLLM) or let Ollama pull via local import if supported.

## Build Images Offline
- Build the server image on the connected host and save:
  - `docker build -t telcom-ai-server:dev -f infra/compose/server.Dockerfile .`
  - Optional plugins: `docker build -t telcom-ai-server:plugins -f infra/compose/server-plugins.Dockerfile .`
  - `docker save -o telcom-app-images.tar telcom-ai-server:dev telcom-ai-server:plugins`
- Load on server: `docker load -i telcom-app-images.tar`

## Private Registry (optional)
- Run a private registry in the air-gapped environment:
  - `docker run -d -p 5000:5000 --restart=always --name registry registry:2`
  - Tag and push images to `localhost:5000/...`

