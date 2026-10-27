import pytest
import json
from unittest.mock import AsyncMock, MagicMock
from server.agent.orchestrator import AgentOrchestrator

@pytest.mark.asyncio
async def test_orchestrator_routing():
    # Mock LLM and Tools
    llm = MagicMock()
    tools = {
        "read_device_facts": MagicMock(name="read_device_facts"),
    }
    # Setup tool handler return
    tools["read_device_facts"].handler = MagicMock(return_value={"os": "ios"})
    tools["read_device_facts"].name = "read_device_facts"
    tools["read_device_facts"].description = "read facts"
    tools["read_device_facts"].parameters = {}

    orch = AgentOrchestrator(llm_client=llm, tools_registry=tools)

    # Mock LLM response for routing
    llm.chat = AsyncMock(return_value='{"tool": "read_device_facts", "params": {"device": "router1"}}')

    # Test "facts" routing
    res = await orch.chat("facts router1")
    assert "reply" in res
    data = json.loads(res["reply"])
    assert "read_device_facts" in data
    assert data["read_device_facts"] == {"os": "ios"}
    
    # Verify tool was called
    tools["read_device_facts"].handler.assert_called_with(device="router1")

@pytest.mark.asyncio
async def test_orchestrator_llm_fallback():
    llm = MagicMock()
    # The routing classifier is consulted first; non-JSON means "no tool matched",
    # which is what puts the request on the function-calling/fallback path.
    llm.chat = AsyncMock(return_value="no tool fits this")
    llm.chat_with_tools = AsyncMock(return_value={
        "choices": [{"message": {"content": "Hello world"}}]
    })
    tools = {}
    orch = AgentOrchestrator(llm_client=llm, tools_registry=tools)

    # Not a greeting: "hello" takes the greeting shortcut and never reaches
    # chat_with_tools, which is what this test used to assert.
    res = await orch.chat("summarise uplink utilisation on core1")
    assert res["reply"] == "Hello world"
    llm.chat_with_tools.assert_awaited()


@pytest.mark.asyncio
async def test_orchestrator_greeting_skips_tools():
    """The greeting shortcut answers without routing or function calling."""
    llm = MagicMock()
    llm.chat = AsyncMock(return_value="Hi there!")
    llm.chat_with_tools = AsyncMock()
    orch = AgentOrchestrator(llm_client=llm, tools_registry={})

    res = await orch.chat("hello")
    assert res["reply"] == "Hi there!"
    llm.chat_with_tools.assert_not_awaited()
