"""Template escaping guards.

The chat reply and the knowledge-base search results were dropped straight into
innerHTML. Both carry text that originates outside the app - uploaded documents,
device banners, log lines, Zabbix event names - so a document containing markup
ran script in the session of whoever read it. These assertions keep the escaped
rendering in place; the pages are also fetched to prove they still render.
"""

from pathlib import Path

from fastapi.testclient import TestClient

TEMPLATES = Path(__file__).resolve().parents[1] / "services" / "server" / "templates"


def read(name: str) -> str:
    return (TEMPLATES / name).read_text()


def test_chat_reply_renders_as_text():
    console = read("console.html")
    assert "replySpan.textContent = responseText" in console
    # The old sink: reply text concatenated into an HTML string.
    assert "reply.innerHTML = `<span" not in console
    assert "${responseText}" not in console


def test_approval_and_action_rows_escape_model_supplied_fields():
    console = read("console.html")
    assert "escapeHtml(String(ev.tool ?? ''))" in console
    assert "escapeHtml(String(it.tool ?? ''))" in console
    assert "escapeHtml(String(it.status ?? ''))" in console


def test_knowledge_base_search_escapes_document_content():
    kb = read("admin_knowledge_base.html")
    assert "${docs[i]}" not in kb
    assert "${esc(docs[i])}" in kb
    assert "${metas[i].source || 'Unknown'}" not in kb
    assert "esc(metas[i].source)" in kb


def test_device_rows_escape_fields():
    devices = read("devices.html")
    assert "${d.hostname}" not in devices
    assert "${esc(d.hostname)}" in devices
    assert "${esc(d.username)}" in devices
    assert "${esc(d.driver)}" in devices


def test_pages_still_render(client, session_cookie):
    client.cookies.set("session", session_cookie(auth_user="boss", auth_role="admin"))
    for path in ("/console", "/devices", "/admin/knowledge-base"):
        r = client.get(path)
        assert r.status_code == 200, f"{path} -> {r.status_code}"
        assert "<script" in r.text
