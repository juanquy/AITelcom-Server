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
    llm.chat_with_tools = AsyncMock(return_value={
        "choices": [{"message": {"content": "Hello world"}}]
    })
    tools = {}
    orch = AgentOrchestrator(llm_client=llm, tools_registry=tools)

    res = await orch.chat("hello")
    assert res["reply"] == "Hello world"
