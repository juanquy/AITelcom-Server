# ISP-Specific Prompting Examples (Condensed)
## Fiber Optic & Wireless Troubleshooting Patterns

"""
Condensed ISP-specific troubleshooting patterns for fiber and wireless networks.
"""

# Condensed ISP Knowledge
ISP_KNOWLEDGE_BASE = """
## ISP Troubleshooting Quick Reference

**Fiber Issues**: Check optical power (-15 to -25dBm normal). If <-25dBm: fiber cut/dirty connector. Tools: zabbix_check_item(key="optical.power.rx")

**Wireless Issues**: Check signal (>-70dBm) and SNR (>20dB). If weak: misalignment/interference. Tools: zabbix_check_item(key="wireless.signal")

**BGP Issues**: Check session state and interface. If up but BGP down: MD5/firewall. Tools: read_device_facts, check_interface_status

**Device Names**: {location}-{role}-{number} (e.g., dallas-core-01, austin-edge-02)

**Escalation**: Level 1 (15min) → Level 2 (1hr) → Level 3. Critical: multi-site outages, core failures, >100 customers affected.
"""

def get_isp_prompts() -> str:
    """Return condensed ISP-specific prompting examples."""
    return ISP_KNOWLEDGE_BASE
