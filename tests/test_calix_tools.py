"""
Unit tests for Calix vendor integration
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from services.server.tools.vendors.calix import (
    CalixCloudClient,
    CalixCMSClient,
    CalixSMxClient,
    CalixTools,
    CalixCloudConfig,
    CalixCMSConfig,
    CalixSMxConfig,
)


class TestCalixCloudClient:
    """Tests for Calix Cloud REST API client"""
    
    def test_initialization(self):
        """Test CalixCloudClient initialization"""
        config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
            org_id="test_org",
        )
        client = CalixCloudClient(config)
        assert client.base_url == "https://api.calix.cloud"
        assert client.config.client_id == "test_client"
    
    @patch('httpx.Client')
    def test_get_device_success(self, mock_client):
        """Test successful device retrieval"""
        config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
            access_token="test_token",
        )
        client = CalixCloudClient(config)
        
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "device_id": "ABC123",
            "model": "GigaSpire",
            "status": "online",
        }
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = client.get_device("ABC123")
        assert result["device_id"] == "ABC123"
        assert result["status"] == "online"
    
    @patch('httpx.Client')
    def test_get_device_error(self, mock_client):
        """Test device retrieval with error"""
        config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
            access_token="test_token",
        )
        client = CalixCloudClient(config)
        
        # Mock error response
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.text = "Device not found"
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = client.get_device("INVALID")
        assert "error" in result
        assert result["error"] == "HTTP 404"


class TestCalixCMSClient:
    """Tests for Calix CMS XML NBI + SNMP client"""
    
    def test_initialization(self):
        """Test CalixCMSClient initialization"""
        config = CalixCMSConfig(
            base_url="https://cms.example.com",
            username="admin",
            password="password",
            snmp_community="public",
        )
        client = CalixCMSClient(config)
        assert client.base_url == "https://cms.example.com"
        assert client.config.username == "admin"
    
    @patch('httpx.Client')
    def test_get_device_info_success(self, mock_client):
        """Test successful device info retrieval via XML NBI"""
        config = CalixCMSConfig(
            base_url="https://cms.example.com",
            username="admin",
            password="password",
        )
        client = CalixCMSClient(config)
        
        # Mock XML response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = """<?xml version="1.0"?>
        <device>
            <device-id>XYZ789</device-id>
            <model>E7-2</model>
            <status>active</status>
        </device>"""
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.post.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = client.get_device_info("XYZ789")
        assert "device" in result or "device-id" in result


class TestCalixSMxClient:
    """Tests for Calix SMx REST/JSON API client"""
    
    def test_initialization(self):
        """Test CalixSMxClient initialization"""
        config = CalixSMxConfig(
            base_url="https://smx.example.com",
            api_token="test_token",
        )
        client = CalixSMxClient(config)
        assert client.base_url == "https://smx.example.com"
        assert client.config.api_token == "test_token"
    
    @patch('httpx.Client')
    def test_get_device_status_success(self, mock_client):
        """Test successful device status retrieval"""
        config = CalixSMxConfig(
            base_url="https://smx.example.com",
            api_token="test_token",
        )
        client = CalixSMxClient(config)
        
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "device_id": "DEF456",
            "type": "AXOS",
            "status": "operational",
            "uptime": 86400,
        }
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = client.get_device_status("DEF456")
        assert result["device_id"] == "DEF456"
        assert result["type"] == "AXOS"


class TestCalixTools:
    """Tests for unified CalixTools wrapper"""
    
    def test_initialization_with_all_platforms(self):
        """Test CalixTools initialization with all three platforms"""
        cloud_config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
        )
        cms_config = CalixCMSConfig(
            base_url="https://cms.example.com",
            username="admin",
            password="password",
        )
        smx_config = CalixSMxConfig(
            base_url="https://smx.example.com",
            api_token="test_token",
        )
        
        tools = CalixTools(
            cloud_config=cloud_config,
            cms_config=cms_config,
            smx_config=smx_config,
        )
        
        assert tools.cloud is not None
        assert tools.cms is not None
        assert tools.smx is not None
    
    def test_initialization_with_single_platform(self):
        """Test CalixTools initialization with only one platform"""
        cloud_config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
        )
        
        tools = CalixTools(cloud_config=cloud_config)
        
        assert tools.cloud is not None
        assert tools.cms is None
        assert tools.smx is None
    
    @patch('httpx.Client')
    def test_get_device_with_platform_specified(self, mock_client):
        """Test device retrieval with specific platform"""
        cloud_config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
            access_token="test_token",
        )
        
        tools = CalixTools(cloud_config=cloud_config)
        
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"device_id": "ABC123", "status": "online"}
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = tools.get_device("ABC123", platform="cloud")
        assert result["device_id"] == "ABC123"
    
    def test_get_device_no_platform_configured(self):
        """Test device retrieval with no platforms configured"""
        tools = CalixTools()
        
        result = tools.get_device("ABC123")
        assert "error" in result
        assert "not found" in result["error"].lower()
    
    @patch('httpx.Client')
    def test_list_devices_all_platforms(self, mock_client):
        """Test listing devices from all platforms"""
        cloud_config = CalixCloudConfig(
            base_url="https://api.calix.cloud",
            client_id="test_client",
            client_secret="test_secret",
            access_token="test_token",
        )
        smx_config = CalixSMxConfig(
            base_url="https://smx.example.com",
            api_token="test_token",
        )
        
        tools = CalixTools(cloud_config=cloud_config, smx_config=smx_config)
        
        # Mock responses
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"devices": [{"id": "1"}, {"id": "2"}]}
        
        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = mock_response
        mock_client.return_value = mock_http_client
        
        result = tools.list_devices()
        assert "cloud" in result
        assert "smx" in result


class TestCalixNetworkToolsIntegration:
    """Tests for Calix integration with NetworkTools"""
    
    @patch('services.server.tools.vendors.calix.CalixCloudClient')
    def test_device_prefix_routing(self, mock_cloud_client):
        """Test device prefix routing (calix:, calix-cloud:, etc.)"""
        # This would test the integration in network.py
        # Actual implementation depends on NetworkTools structure
        pass
    
    def test_auto_detection_logic(self):
        """Test platform auto-detection when no prefix specified"""
        # This would test the auto-detection logic
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
