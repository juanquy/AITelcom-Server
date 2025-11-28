# Calix Integration Guide

This document provides comprehensive information on integrating Calix equipment with the Telcom AI Server.

## Overview

The Telcom AI Server supports **three Calix management platforms**, enabling comprehensive network management for any Telcom company using Calix equipment:

1. **Calix Cloud** - Cloud-based management with REST API and OAuth 2.0
2. **Calix CMS** (Management System) - On-premises management with XML NBI and SNMP
3. **Calix SMx** (Service Management Connector) - AXOS device management with REST/JSON API

You can configure one, two, or all three platforms simultaneously. The system will automatically detect which platforms are available and route requests appropriately.

## Supported Platforms

### Calix Cloud

**Best for**: Cloud-managed deployments, subscriber management, traffic insights

**Features**:
- Device inventory and status
- Subscriber information management
- Traffic usage insights and analytics
- OAuth 2.0 secure authentication

**API Type**: REST API with JSON

### Calix CMS (Management System)

**Best for**: On-premises deployments, legacy systems, SNMP-based monitoring

**Features**:
- Device management via XML Northbound Interface (NBI)
- SNMP proxy for fault and event management
- Alarm retrieval and monitoring
- Full FCAPS support

**API Type**: XML NBI + SNMP

### Calix SMx (Service Management Connector)

**Best for**: AXOS systems, fiber networks, ONT management

**Features**:
- AXOS device status and configuration
- Service provisioning and management
- Performance metrics (FCAPS)
- ONT (Optical Network Terminal) monitoring
- Swagger-documented REST API

**API Type**: REST/JSON with Swagger documentation

## Configuration

### Environment Variables

Add the following configuration to your `.env` file based on which platforms you use:

#### Calix Cloud Configuration

```bash
# Calix Cloud (OAuth 2.0)
CALIX_CLOUD_BASE_URL=https://api.calix.cloud
CALIX_CLOUD_CLIENT_ID=your_client_id
CALIX_CLOUD_CLIENT_SECRET=your_client_secret
CALIX_CLOUD_ORG_ID=your_organization_id  # Optional
```

**How to obtain credentials**:
1. Log in to the Calix Developer Portal
2. Register your application
3. Request OAuth 2.0 credentials
4. Copy the Client ID and Client Secret

#### Calix CMS Configuration

```bash
# Calix CMS (XML NBI + SNMP)
CALIX_CMS_BASE_URL=https://cms.example.com
CALIX_CMS_USERNAME=admin
CALIX_CMS_PASSWORD=your_password
CALIX_CMS_SNMP_COMMUNITY=public  # Optional, defaults to "public"
```

**Requirements**:
- CMS must have XML NBI enabled
- User account must have API access permissions
- SNMP community string for SNMP queries (optional)

#### Calix SMx Configuration

```bash
# Calix SMx (REST/JSON API)
CALIX_SMX_BASE_URL=https://smx.example.com
CALIX_SMX_API_TOKEN=your_api_token
```

**How to obtain API token**:
1. Access your SMx web interface
2. Navigate to Settings → API Access
3. Generate a new API token
4. Copy the token (it will only be shown once)

### Multi-Platform Configuration

You can configure multiple platforms simultaneously:

```bash
# Configure all three platforms
CALIX_CLOUD_BASE_URL=https://api.calix.cloud
CALIX_CLOUD_CLIENT_ID=your_client_id
CALIX_CLOUD_CLIENT_SECRET=your_client_secret

CALIX_CMS_BASE_URL=https://cms.example.com
CALIX_CMS_USERNAME=admin
CALIX_CMS_PASSWORD=your_password

CALIX_SMX_BASE_URL=https://smx.example.com
CALIX_SMX_API_TOKEN=your_api_token
```

The system will automatically query all configured platforms and return the first successful result.

## Usage Examples

### Querying Devices

#### List All Calix Devices

Ask the AI assistant:
```
Show me all Calix devices
```

This will query all configured platforms and return a combined list.

#### Get Device Information

**Auto-detect platform**:
```
Show me details for Calix device ABC123
```

**Specify platform explicitly**:
```
Show me Calix Cloud device ABC123
Show me Calix CMS device XYZ789
Show me Calix SMx device DEF456
```

### Device Prefix Format

When querying devices programmatically or via the API, use these prefixes:

- `calix:DEVICE_ID` - Auto-detect platform
- `calix-cloud:DEVICE_ID` - Query Calix Cloud specifically
- `calix-cms:DEVICE_ID` - Query Calix CMS specifically
- `calix-smx:DEVICE_ID` - Query Calix SMx specifically
- `calix` - List all devices from all platforms

**Examples**:
```python
# Via Python API
network_tools.read_device_facts("calix:ABC123")
network_tools.read_device_facts("calix-cloud:ABC123")
network_tools.read_device_facts("calix-cms:XYZ789")
network_tools.read_device_facts("calix-smx:DEF456")
```

### Checking Interface Status

```
Check interface status on Calix device ABC123
```

The system will automatically use the most appropriate platform (SMx preferred for detailed interface data).

### Traffic Insights (Calix Cloud)

```
Show me traffic insights for Calix device ABC123
```

### ONT Monitoring (Calix SMx)

```
Show me ONT status for Calix device ABC123
```

### Alarm Monitoring (Calix CMS)

```
Show me active alarms for Calix devices
```

## API Reference

### Calix Cloud Client

**Methods**:
- `get_device(device_id)` - Get device details
- `list_devices(limit=50)` - List all devices
- `get_subscriber_info(subscriber_id)` - Get subscriber information
- `get_traffic_insights(device_id, time_range="24h")` - Get traffic data

### Calix CMS Client

**Methods**:
- `get_device_info(device_id)` - Query device via XML NBI
- `list_managed_devices()` - List all CMS-managed devices
- `get_snmp_data(device_id, oid)` - Query SNMP data
- `get_alarms(device_id=None)` - Retrieve active alarms

### Calix SMx Client

**Methods**:
- `get_device_status(device_id)` - Get AXOS device status
- `list_services(device_id)` - List provisioned services
- `get_performance_metrics(device_id, metric_type="all")` - Get performance data
- `get_ont_status(device_id, ont_id=None)` - Get ONT status
- `list_devices(limit=50)` - List all SMx-managed devices

## Architecture

The Calix integration follows a modular architecture:

```
CalixTools (Unified Wrapper)
    ├── CalixCloudClient (OAuth 2.0 + REST)
    ├── CalixCMSClient (Basic Auth + XML NBI + SNMP)
    └── CalixSMxClient (Token Auth + REST/JSON)
```

**Auto-detection logic**:
1. If platform is specified (e.g., `calix-cloud:`), use that platform
2. If no platform specified, try all configured platforms in order:
   - Calix Cloud
   - Calix CMS
   - Calix SMx
3. Return the first successful result

## Troubleshooting

### Authentication Errors

**Calix Cloud - "OAuth token acquisition failed"**:
- Verify `CALIX_CLOUD_CLIENT_ID` and `CALIX_CLOUD_CLIENT_SECRET` are correct
- Check that your application is approved in the Calix Developer Portal
- Ensure the base URL is correct (usually `https://api.calix.cloud`)

**Calix CMS - "HTTP 401 Unauthorized"**:
- Verify username and password are correct
- Check that the user has API access permissions in CMS
- Ensure XML NBI is enabled on your CMS instance

**Calix SMx - "HTTP 401 Unauthorized"**:
- Verify the API token is valid and not expired
- Check that API access is enabled in SMx settings
- Regenerate the token if necessary

### Connection Errors

**"Connection timeout" or "Connection refused"**:
- Verify the base URL is correct and accessible
- Check firewall rules allow connections from the Telcom AI Server
- Ensure the Calix platform is running and accessible
- Test connectivity: `curl -v https://your-calix-url/api/v1/health`

### Device Not Found

**"Device not found on any platform"**:
- Verify the device ID is correct
- Check that the device is managed by at least one configured platform
- Try querying each platform explicitly to determine which one manages the device
- Ensure the device is online and communicating with the management platform

### XML Parsing Errors (CMS)

**"XML parse error"**:
- The CMS XML response may be malformed
- Check CMS logs for errors
- Verify the XML NBI API version is compatible
- Contact Calix support if the issue persists

## Best Practices

1. **Use Platform-Specific Prefixes**: When you know which platform manages a device, use the specific prefix (`calix-cloud:`, `calix-cms:`, `calix-smx:`) for faster queries

2. **Configure Only What You Need**: Only configure the platforms you actually use to avoid unnecessary API calls

3. **Monitor API Rate Limits**: Be aware of API rate limits on each platform:
   - Calix Cloud: Typically 100 requests/minute per organization
   - Calix CMS: Depends on server capacity
   - Calix SMx: Typically 60 requests/minute

4. **Use Caching**: The Telcom AI Server caches device information to reduce API calls

5. **Secure Your Credentials**: 
   - Never commit `.env` files to version control
   - Use environment-specific configuration
   - Rotate API tokens regularly
   - Use read-only credentials when possible

## Integration with Monitoring

The Calix integration works seamlessly with the proactive monitoring system:

- **SNMP Monitoring**: Calix CMS can provide SNMP data for devices
- **Anomaly Detection**: Device metrics are analyzed for anomalies
- **AI Root Cause Analysis**: The LLM can explain Calix-specific issues
- **Proactive Alerts**: Get notified before Calix device issues escalate

## Support

For issues specific to:
- **Calix Cloud**: Contact Calix Cloud support or check the Developer Portal
- **Calix CMS**: Refer to the CMS R15.x Northbound Interface API Guide
- **Calix SMx**: Refer to the SMx R22.x API Interface documentation

For Telcom AI Server integration issues:
- Check the server logs: `journalctl -u telcom-server -f`
- Enable debug logging: Set `LOG_LEVEL=DEBUG` in `.env`
- Review this documentation
- Check the main README for general troubleshooting

## Additional Resources

- [Calix Developer Portal](https://developer.calix.com)
- [Calix Cloud API Documentation](https://developer.calix.com/cloud-api)
- [Calix CMS NBI Guide](https://www.calix.com/support)
- [Calix SMx API Documentation](https://www.calix.com/platforms/smx)
