# ISP-Specific Prompting Examples
## Fiber Optic & Wireless Troubleshooting Patterns

"""
This module contains ISP-specific troubleshooting patterns and examples
that enhance the AI's ability to understand fiber optic and wireless network issues.
These are injected into the system prompt to improve tool selection and response quality.
"""

# Fiber Optic Troubleshooting Patterns
FIBER_TROUBLESHOOTING = """
## Fiber Optic Link Troubleshooting

When user reports fiber link issues, follow this pattern:

**Symptoms**: "fiber down", "link down", "no light", "high loss"

**Diagnostic Steps**:
1. Check optical power levels (should be -15dBm to -25dBm for typical SMF)
2. If RX power < -25dBm: Likely fiber cut, dirty connector, or bad splice
3. If TX power abnormal: Transceiver failure
4. Check for interface flapping in last 24h
5. Review Zabbix history for gradual degradation

**Tool Selection**:
- `zabbix_check_item(host="device", key="optical.power.rx")` - Check RX power
- `zabbix_check_item(host="device", key="optical.power.tx")` - Check TX power
- `check_interface_status(device="device", interface="ge-0/0/5")` - Interface state
- `zabbix_check_history(item_ids=["12345"])` - Historical trends

**Example Responses**:
User: "Dallas-Austin fiber link is down"
AI Steps:
1. Check optical power on both ends
2. If power low: "RX power -28dBm (threshold -25dBm). Likely causes: fiber cut, dirty LC connector, bad splice. Recommend: dispatch field tech to check fiber path."
3. If power normal but link down: "Optical power normal but link down. Check for speed/duplex mismatch or transceiver compatibility."
4. Create ticket with findings

**Common Fiber Issues**:
- **Fiber Cut**: RX power suddenly drops to -40dBm or lower
- **Dirty Connector**: RX power -26 to -30dBm, cleaning may resolve
- **Bad Splice**: Gradual degradation over weeks, RX power slowly declining
- **Transceiver Failure**: TX power abnormal or missing
- **Wavelength Mismatch**: DWDM systems, check lambda configuration
"""

# Wireless Link Troubleshooting Patterns
WIRELESS_TROUBLESHOOTING = """
## Wireless Link Troubleshooting (PtP, PtMP, WISP)

When user reports wireless link issues:

**Symptoms**: "wireless down", "high latency", "packet loss", "low signal"

**Diagnostic Steps**:
1. Check signal strength (should be > -70dBm for reliable link)
2. Check SNR (should be > 20dB)
3. Look for interference or weather conditions
4. Check for alignment issues (wind, tower sway)
5. Review capacity utilization

**Tool Selection**:
- `zabbix_check_item(host="device", key="wireless.signal")` - Signal strength
- `zabbix_check_item(host="device", key="wireless.snr")` - Signal-to-noise ratio
- `check_interface_status(device="device", interface="wlan0")` - Interface state
- `top_flows(site="site", window_minutes=60)` - Check if link saturated

**Example Responses**:
User: "Tower 5 backhaul is slow"
AI Steps:
1. Check signal strength and SNR
2. If signal weak (-75dBm): "Signal strength -75dBm (threshold -70dBm). Possible causes: misalignment due to wind, obstruction in Fresnel zone, or equipment failure. Recommend: check antenna alignment."
3. If signal good but slow: Check capacity utilization
4. If link saturated: "Link at 95% capacity. Recommend: upgrade to higher bandwidth radio or add second link."

**Common Wireless Issues**:
- **Misalignment**: Signal drops 5-10dB, often after storms
- **Interference**: SNR drops below 15dB, check spectrum analyzer
- **Capacity**: Link saturated, high latency, packet loss during peak hours
- **Weather**: Rain fade (especially above 10 GHz), fog, snow
- **Fresnel Zone**: New obstruction (tree growth, building construction)
"""

# BGP/Routing Troubleshooting
ROUTING_TROUBLESHOOTING = """
## BGP and Routing Troubleshooting

When user reports routing or BGP issues:

**Symptoms**: "BGP down", "routes missing", "asymmetric routing", "prefix not advertised"

**Diagnostic Steps**:
1. Check BGP session state (Established vs Idle/Active)
2. Verify peer IP reachability
3. Check route advertisements and received prefixes
4. Look for route filtering or policy issues
5. Check for AS path issues or route loops

**Tool Selection**:
- `read_device_facts(device="router")` - Get BGP neighbor status
- `zabbix_check_item(host="router", key="bgp.peer.state")` - BGP state
- `check_interface_status(device="router", interface="ge-0/0/0")` - Uplink status

**Example Responses**:
User: "BGP session to upstream is down"
AI Steps:
1. Check interface status to upstream
2. If interface up: "Interface up but BGP down. Check: MD5 password, peer IP configuration, firewall rules blocking TCP 179."
3. If interface down: "Uplink interface down. Check fiber/circuit status first."
4. Propose: "show bgp summary" command to verify state

**Common BGP Issues**:
- **MD5 Mismatch**: Session stuck in Active state
- **Firewall**: TCP 179 blocked, session won't establish
- **Route Limit**: Max-prefix exceeded, session torn down
- **TTL Security**: eBGP multihop not configured
- **Policy**: Routes filtered by import/export policy
"""

# Device Naming Conventions (customize for your ISP)
DEVICE_NAMING = """
## Device Naming Conventions

**Format**: `{location}-{role}-{number}`

**Examples**:
- `dallas-core-01` - Core router in Dallas
- `austin-edge-02` - Edge router in Austin
- `houston-agg-01` - Aggregation switch in Houston
- `tower5-ap-01` - Access point on Tower 5

**Roles**:
- `core` - Core routers (BGP, MPLS backbone)
- `edge` - Edge routers (customer-facing)
- `agg` - Aggregation switches
- `access` - Access switches
- `ap` - Wireless access points
- `cpe` - Customer premises equipment

When user mentions a location name (Dallas, Austin, etc.), infer the device name pattern.
"""

# Escalation Procedures
ESCALATION_PROCEDURES = """
## Escalation Procedures

**Level 1 (NOC Technician)**:
- Check alarms and metrics
- Basic troubleshooting (reboot, check cables)
- Create tickets
- Escalate if unresolved in 15 minutes

**Level 2 (Network Engineer)**:
- Configuration changes
- Advanced troubleshooting
- Vendor support coordination
- Escalate if unresolved in 1 hour

**Level 3 (Senior Engineer/Architect)**:
- Major outages
- Design changes
- Vendor escalation

**Critical Severity** (immediate escalation):
- Multiple site outages
- Core network failure
- Security incidents
- Fiber cuts affecting >100 customers

When AI detects critical issues, recommend immediate escalation.
"""

# Tool Usage Examples
TOOL_USAGE_EXAMPLES = """
## Tool Usage Examples

### Example 1: Check Device Status
User: "Is dallas-core-01 up?"
AI Action: `zabbix_active_problems()` → Check if device has alarms
Response: "Dallas-core-01 is up. No active alarms. CPU: 45%, Memory: 62%, Uptime: 23 days."

### Example 2: Fiber Link Down
User: "Fiber between Dallas and Austin is down"
AI Actions:
1. `zabbix_check_item(host="dallas-core-01", key="optical.power.rx.ge-0/0/5")`
2. `zabbix_check_item(host="austin-core-01", key="optical.power.rx.ge-0/0/3")`
3. `check_interface_status(device="dallas-core-01", interface="ge-0/0/5")`
Response: "Dallas RX power: -32dBm (threshold -25dBm). Austin RX power: -28dBm. Both below threshold. Likely fiber cut or bad splice. Dispatching field tech to check fiber path."

### Example 3: High Traffic
User: "What's using all the bandwidth?"
AI Action: `top_flows(site="dallas", window_minutes=60, group_by="category")`
Response: "Top bandwidth consumers in last hour: 1) Video Streaming (45%), 2) Cloud Backup (25%), 3) Web Browsing (15%). Total: 850 Mbps on 1 Gbps link."

### Example 4: Configuration Change
User: "Add VLAN 100 to dallas-edge-02"
AI Action: `propose_change_plan(target="dallas-edge-02")`
Response: "Proposed change plan:
1. Backup current config
2. Add VLAN 100 to trunk ports
3. Verify VLAN propagation
4. Test connectivity
Risks: Potential traffic disruption if misconfigured
Rollback: Remove VLAN 100, restore from backup
Approval required before execution."
"""

# Combine all patterns
ISP_KNOWLEDGE_BASE = f"""
{FIBER_TROUBLESHOOTING}

{WIRELESS_TROUBLESHOOTING}

{ROUTING_TROUBLESHOOTING}

{DEVICE_NAMING}

{ESCALATION_PROCEDURES}

{TOOL_USAGE_EXAMPLES}
"""

def get_isp_prompts() -> str:
    """Return ISP-specific prompting examples for system prompt injection."""
    return ISP_KNOWLEDGE_BASE
