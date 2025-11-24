import pytest
import os
from unittest.mock import MagicMock, patch
from server.tools.network import NetworkTools

def test_simulation_mode():
    # Enable simulation
    with patch.dict(os.environ, {"SIMULATION_MODE": "1"}):
        nt = NetworkTools()
        
        # Test facts simulation
        facts = nt.read_device_facts("router1")
        assert facts["hostname"] == "router1"
        assert "vendor" in facts
        assert "uptime" in facts
        
        # Test interface simulation
        intf = nt.check_interface_status("router1", "Gi1")
        assert intf["is_up"] is True
        assert intf["speed"] == 1000
        
        # Test LLDP simulation
        lldp = nt.get_lldp_neighbors("router1")
        assert "GigabitEthernet1" in lldp
        assert lldp["GigabitEthernet1"][0]["hostname"] == "core-switch-01"

def test_explicit_sim_device():
    # Disable global simulation but use sim- prefix
    with patch.dict(os.environ, {"SIMULATION_MODE": "0"}):
        nt = NetworkTools()
        
        facts = nt.read_device_facts("sim-router")
        assert facts["hostname"] == "sim-router"
        assert "vendor" in facts

def test_stub_fallback():
    # Disable simulation
    with patch.dict(os.environ, {"SIMULATION_MODE": "0"}):
        nt = NetworkTools()
        
        facts = nt.read_device_facts("unknown-device")
        assert "note" in facts
        assert "stubbed" in facts["note"]
