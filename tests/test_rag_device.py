import sys
import types

from server.rag.embeddings import _resolve_device


def _fake_torch(available):
    return types.SimpleNamespace(
        cuda=types.SimpleNamespace(is_available=lambda: available))


def test_cpu_when_no_gpu(monkeypatch):
    """Regression: the model was pinned to device='cuda', so importing the app on
    a machine without an NVIDIA driver died in torch._C._cuda_init()."""
    monkeypatch.delenv("RAG_DEVICE", raising=False)
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(False))
    assert _resolve_device() == "cpu"


def test_cuda_used_when_available(monkeypatch):
    monkeypatch.delenv("RAG_DEVICE", raising=False)
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(True))
    assert _resolve_device() == "cuda"


def test_rag_device_env_override(monkeypatch):
    monkeypatch.setenv("RAG_DEVICE", "cpu")
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(True))
    assert _resolve_device() == "cpu"


def test_broken_torch_degrades_to_cpu(monkeypatch):
    """A missing or broken torch must slow embeddings down, not stop the server
    from starting - the RAG service is built while importing the app."""
    monkeypatch.delenv("RAG_DEVICE", raising=False)
    monkeypatch.setitem(sys.modules, "torch", None)   # makes `import torch` raise
    assert _resolve_device() == "cpu"
