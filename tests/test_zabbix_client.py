import pytest
from unittest.mock import MagicMock, patch
from server.integrations.zabbix_client import ZabbixClient

@pytest.fixture
def mock_httpx():
    with patch("httpx.post") as mock:
        yield mock

def test_zabbix_client_rpc(mock_httpx):
    # Setup mock response
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"result": ["problem1"]}
    mock_resp.status_code = 200
    mock_httpx.return_value = mock_resp

    client = ZabbixClient("http://zabbix", "token")
    res = client.get_active_problems()
    
    assert res == ["problem1"]
    # Verify payload structure
    call_args = mock_httpx.call_args
    assert call_args[1]["json"]["method"] == "problem.get"
    assert call_args[1]["json"]["auth"] == "token"

def test_zabbix_client_error(mock_httpx):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"error": "Auth failed"}
    mock_resp.status_code = 200
    mock_httpx.return_value = mock_resp

    client = ZabbixClient("http://zabbix", "token")
    with pytest.raises(Exception, match="Zabbix API Error"):
        client.get_active_problems()
