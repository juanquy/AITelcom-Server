import pytest
from unittest.mock import MagicMock, patch
from server.integrations.zabbix_client import ZabbixClient

@pytest.fixture
def mock_httpx():
    with patch("httpx.post") as mock:
        yield mock

def test_zabbix_history(mock_httpx):
    # Setup mock response
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"result": [{"itemid": "1", "clock": "100", "value": "10.5"}]}
    mock_resp.status_code = 200
    mock_httpx.return_value = mock_resp

    client = ZabbixClient("http://zabbix", "token")
    res = client.get_history(["1"], limit=5)
    
    assert len(res) == 1
    assert res[0]["value"] == "10.5"
    
    # Verify payload
    call_args = mock_httpx.call_args
    assert call_args[1]["json"]["method"] == "history.get"
    assert call_args[1]["json"]["params"]["itemids"] == ["1"]
    assert call_args[1]["json"]["params"]["limit"] == 5
