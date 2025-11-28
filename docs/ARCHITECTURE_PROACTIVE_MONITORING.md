# Architecture: Proactive Network Monitoring with AI-Assisted Remediation

**Vision**: An autonomous AI assistant that continuously monitors ISP networks, detects issues proactively, and executes fixes after human approval.

---

## System Overview

```
┌────────────────────────────────────────────────────────────────┐
│                    OBSERVATION LAYER                           │
│  Continuous monitoring of multi-vendor network infrastructure  │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                     ANALYSIS LAYER                             │
│  AI-powered anomaly detection, correlation, and prediction     │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                   ADVISORY LAYER                               │
│  Natural language insights pushed to operators proactively     │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                 REMEDIATION LAYER (Human-Approved)             │
│  Automated fixes executed only after operator approval         │
└────────────────────────────────────────────────────────────────┘
```

---

## Layer 1: Observation (Continuous Data Collection)

### Multi-Vendor Data Sources

#### **Mikrotik Routers**
- **SNMP v2c/v3**: CPU, memory, interface stats, routing table size
- **RouterOS API**: Real-time bandwidth, firewall counters, DHCP leases
- **Polling Frequency**: 30 seconds (SNMP), 10 seconds (API for critical metrics)

#### **Fortinet Firewalls**
- **SNMP**: System resources, VPN tunnel status, security stats
- **FortiGate REST API**: Session count, threat events, policy hits
- **Polling Frequency**: 30 seconds

#### **Juniper Routers**
- **gNMI (Streaming Telemetry)**: Interface stats, optical power, routing protocol state
- **NETCONF**: Configuration state, chassis alarms
- **Polling Frequency**: 5 seconds (gNMI stream), on-demand (NETCONF)

#### **Nokia Switches**
- **gNMI**: Port statistics, LAG status, LLDP neighbors
- **NETCONF**: VLAN config, spanning-tree state
- **Polling Frequency**: 5 seconds (gNMI stream)

#### **Zabbix Integration**
- **API**: Active problems, historical triggers, maintenance windows
- **Webhook**: Real-time problem notifications
- **Polling Frequency**: 15 seconds (problems), event-driven (webhooks)

### Fiber Optic Health Monitoring

**Critical Metrics (per SFP/QSFP)**:
- Tx Power (dBm)
- Rx Power (dBm)
- Temperature (°C)
- Voltage (V)
- Bias Current (mA)

**Collection Method**:
- SNMP OIDs (DDM/DOM): `1.3.6.1.4.1.2636.3.60.1.1.1` (Juniper example)
- gNMI path: `/components/component[name=*]/optical-channel/state/`

**Alert Thresholds**:
```python
{
  "rx_power": {
    "normal": (-8, -15),      # dBm
    "warning": (-16, -20),
    "critical": (-21, -40)
  },
  "temperature": {
    "normal": (0, 70),        # °C
    "warning": (71, 80),
    "critical": (81, 100)
  }
}
```

### Data Storage

**TimescaleDB Schema** (time-series optimized PostgreSQL):

```sql
-- Device metrics table (hypertable, chunked by time)
CREATE TABLE device_metrics (
    time TIMESTAMPTZ NOT NULL,
    device_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT,
    tags JSONB
);

SELECT create_hypertable('device_metrics', 'time');

-- Optical health table
CREATE TABLE optical_metrics (
    time TIMESTAMPTZ NOT NULL,
    device_id TEXT NOT NULL,
    interface_name TEXT NOT NULL,
    tx_power DOUBLE PRECISION,
    rx_power DOUBLE PRECISION,
    temperature DOUBLE PRECISION,
    sfp_serial TEXT
);

SELECT create_hypertable('optical_metrics', 'time');

-- Anomaly events table
CREATE TABLE anomaly_events (
    id SERIAL PRIMARY KEY,
    detected_at TIMESTAMPTZ NOT NULL,
    device_id TEXT,
    metric_name TEXT,
    anomaly_type TEXT,  -- 'spike', 'drop', 'drift', 'pattern_break'
    severity TEXT,      -- 'info', 'warning', 'critical'
    baseline_value DOUBLE PRECISION,
    actual_value DOUBLE PRECISION,
    confidence DOUBLE PRECISION,
    root_cause TEXT,    -- AI-generated explanation
    operator_feedback TEXT, -- 'correct', 'incorrect', 'false_positive'
    resolved_at TIMESTAMPTZ
);
```

**Retention Policy**:
- Raw metrics: 90 days
- 5-minute aggregates: 1 year
- 1-hour aggregates: 5 years
- Anomaly events: Permanent (for ML training)

---

## Layer 2: AI Analysis Engine

### 2.1 Baseline Learning

**Purpose**: Establish "normal" behavior for every monitored metric.

**Algorithm**:
```python
# For each device metric
baseline = {
    "mean": rolling_avg(values, window_days=7),
    "std_dev": rolling_std(values, window_days=7),
    "min": percentile(values, 5),
    "max": percentile(values, 95),
    "daily_pattern": hourly_averages(values)  # Traffic peaks at 8PM, etc.
}
```

**Adaptive Learning**:
- Re-compute baselines every 24 hours
- Seasonal adjustments (weekend vs weekday patterns)
- Exclude known maintenance windows

### 2.2 Anomaly Detection

**Statistical Method** (Phase 1 - Immediate):
```python
def detect_anomaly(current_value, baseline):
    z_score = (current_value - baseline["mean"]) / baseline["std_dev"]
    
    if abs(z_score) > 3:
        severity = "critical"
    elif abs(z_score) > 2:
        severity = "warning"
    else:
        return None
    
    return {
        "type": "spike" if z_score > 0 else "drop",
        "severity": severity,
        "deviation": f"{abs(z_score):.1f} standard deviations"
    }
```

**Machine Learning Method** (Phase 2 - After 3 months data):
- **Isolation Forest**: Detects multi-dimensional anomalies
- **LSTM Autoencoder**: Predicts next value, flags large prediction errors
- **Prophet**: Time-series forecasting for capacity planning

### 2.3 Event Correlation

**Purpose**: Group related anomalies to identify root cause.

**Correlation Rules**:
1. **Temporal**: Events within 5 minutes → Likely related
2. **Topological**: Same device or adjacent devices → Likely shared cause
3. **Symptom Matching**: 
   - Low Rx power + Customer complaints → Fiber issue
   - High CPU + Packet loss → Router overload
   - Multiple Zabbix problems + Optical alarm → Hardware failure

**Correlation Engine**:
```python
def correlate_events(anomalies, time_window=300):
    clusters = []
    for anomaly in anomalies:
        # Find related events
        related = find_related(
            anomaly,
            time_window=time_window,
            topology=network_graph
        )
        if related:
            clusters.append(related)
    
    # For each cluster, determine root cause
    for cluster in clusters:
        root_cause = llm_analyze_cluster(cluster)
        yield {
            "events": cluster,
            "root_cause": root_cause,
            "confidence": calculate_confidence(cluster)
        }
```

### 2.4 LLM-Powered Root Cause Analysis

**Input to LLM**:
```python
prompt = f"""
You are a NOC engineer analyzing network anomalies.

Events detected in last 5 minutes:
1. Device: core-austin-01 (Juniper MX)
   Metric: interface ge-0/0/5 rx_power
   Baseline: -10 dBm, Current: -22 dBm
   Anomaly: Critical drop (4.2 std devs)

2. Device: zabbix-server
   Problem: "High packet loss to customer segment Austin-North"
   Started: 2 minutes ago

3. Device: core-austin-01
   Metric: interface ge-0/0/5 error_rate
   Baseline: 0.001%, Current: 2.3%
   Anomaly: Spike (15 std devs)

Network topology:
- core-austin-01 connects to edge switches in Austin area via ge-0/0/5
- Fiber ring: Austin North segment

Analyze these events and provide:
1. Root cause (most likely explanation)
2. Affected services
3. Recommended immediate action
4. Recommended long-term fix
"""

response = llm.chat(prompt)
```

**Expected LLM Output**:
```
Root Cause: Fiber degradation or cut on ge-0/0/5 (Austin North ring segment)
  - Rx power dropped 12 dBm (critical loss)
  - Correlates with customer packet loss reports
  - Error rate spike confirms link quality issue

Affected Services:
  - ~50 customers in Austin North area
  - Estimated downtime: Currently degraded, full outage imminent if Rx < -25 dBm

Recommended Immediate Action:
  1. Failover traffic to Austin South ring (if capacity available)
  2. Dispatch fiber tech to inspect ge-0/0/5 connection
  3. Check for dirty connectors at both ends
  4. Run OTDR test to locate fiber break if cleaning doesn't resolve

Recommended Long-term Fix:
  - If fiber cut: Repair/replace damaged segment
  - If connector issue: Clean and re-terminate
  - If cable aging: Schedule fiber replacement
  - Add redundant path if single point of failure
```

### 2.5 Predictive Maintenance

**Hardware Failure Prediction**:
```python
# Example: Predict SFP failure
def predict_sfp_failure(sfp_history):
    # Features: 30 days of metrics
    features = [
        trend(sfp_history["rx_power"], days=30),      # Gradual degradation?
        volatility(sfp_history["temperature"]),        # Unstable?
        spike_count(sfp_history["bias_current"])       # Laser issues?
    ]
    
    # Trained LSTM model
    failure_prob = lstm_model.predict(features)
    
    if failure_prob > 0.7:
        return {
            "alert": f"SFP likely to fail in next 48-72 hours ({failure_prob*100:.0f}% confidence)",
            "recommended_action": "Schedule proactive replacement during maintenance window"
        }
```

**Capacity Forecasting**:
```python
# Predict when link utilization will exceed 90%
forecast = prophet_model.predict(
    historical_data=interface_utilization[-90:],  # Last 90 days
    forecast_days=30
)

if forecast.crosses_threshold(0.9):
    return {
        "alert": f"Link will exceed 90% utilization in {forecast.days_until} days",
        "recommended_action": "Upgrade to 100G or implement traffic shaping"
    }
```

---

## Layer 3: Proactive Advisory System

### 3.1 Active Insights Dashboard

**Real-Time Alert Feed** (replaces passive monitoring):

```html
<!-- Dashboard Widget: /dashboard (main NOC view) -->
<div class="active-insights-widget">
  <h2>🔍 Active Insights (Live)</h2>
  
  <!-- Critical Alerts -->
  <div class="insight critical">
    <span class="time">12:34:15</span>
    <span class="icon">⚠️</span>
    <div class="content">
      <strong>Fiber degradation detected</strong>
      <p>Device: core-austin-01, Interface: ge-0/0/5</p>
      <p>Rx Power: -10 dBm → -22 dBm (12 dB loss in 10 min)</p>
      <p><strong>Root Cause:</strong> Likely fiber cut or severe connector contamination</p>
      <p><strong>Impact:</strong> 50 customers in Austin North (packet loss 15%)</p>
    </div>
    <div class="actions">
      <button class="btn-action" onclick="showRemediationPlan('alert-001')">
        View Remediation Plan
      </button>
      <button class="btn-dismiss">Acknowledge</button>
    </div>
  </div>
  
  <!-- Warning Alerts -->
  <div class="insight warning">
    <span class="time">12:28:03</span>
    <span class="icon">⚡</span>
    <div class="content">
      <strong>Predicted capacity issue</strong>
      <p>Device: dallas-core-wan, Interface: ae0</p>
      <p>Current: 78% utilization, Trending to 95% in 14 days</p>
      <p><strong>Recommended:</strong> Schedule 10G → 100G upgrade</p>
    </div>
    <div class="actions">
      <button class="btn-action">Create Change Ticket</button>
      <button class="btn-snooze">Snooze 7 days</button>
    </div>
  </div>
  
  <!-- Informational -->
  <div class="insight info">
    <span class="time">12:15:22</span>
    <span class="icon">ℹ️</span>
    <div class="content">
      <strong>Anomaly resolved automatically</strong>
      <p>Device: mikrotik-branch-12</p>
      <p>CPU spike (45% → 92%) was temporary BGP route recalculation</p>
      <p>Returned to baseline after 3 minutes. No action needed.</p>
    </div>
  </div>
</div>
```

### 3.2 Natural Language Explanations

**LLM-Generated Insights** (every alert):
- **What happened**: Simple description
- **Why it matters**: Business impact
- **What to do**: Actionable steps
- **Confidence level**: AI certainty (High/Medium/Low)

**Example**:
```json
{
  "alert_id": "A-2025-11-25-001",
  "title": "Fiber degradation on core-austin-01",
  "what": "Optical receive power on interface ge-0/0/5 dropped from -10 dBm to -22 dBm over 10 minutes.",
  "why": "This interface carries traffic for 50 customers in Austin North. Current 15% packet loss will escalate to full outage if power drops below -25 dBm.",
  "how_to_fix": [
    "1. Inspect fiber connectors at both ends (clean with alcohol wipes)",
    "2. If cleaning doesn't help, run OTDR to locate fiber break",
    "3. Temporary: Failover to Austin South ring (reduce load 20%)",
    "4. Permanent: Repair or replace damaged fiber segment"
  ],
  "confidence": "High (92%)",
  "urgency": "Critical - Act within 15 minutes"
}
```

---

## Layer 4: Automated Remediation (Human-Approved)

### 4.1 Safe Remediation Actions Library

**Philosophy**: Only automate **read-only** or **low-risk reversible** actions.

**Approved Actions** (No human approval needed):
1. **Restart stuck DHCP service** (Mikrotik)
2. **Clear interface statistics** (all vendors)
3. **Failover to backup path** (if pre-configured redundancy exists)
4. **Adjust QoS during congestion** (traffic shaping, not blocking)
5. **Clear ARP cache** (Mikrotik)

**Human-Approved Actions** (Require confirmation):
1. **Reload interface** (could cause brief outage)
2. **Modify BGP policy** (routing changes)
3. **Adjust firewall rules** (security impact)
4. **Configuration rollback** (restore previous config)
5. **Reboot device** (full outage)

### 4.2 Remediation Workflow

```
┌─────────────────────────────────────────────┐
│  1. AI Detects Issue                        │
│     "High CPU on mikrotik-branch-12"        │
└─────────────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  2. AI Analyzes & Proposes Fix              │
│     "Root cause: BGP route flapping         │
│      Recommended: Implement route damping"  │
└─────────────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  3. Generate Remediation Plan               │
│     - Configuration changes to apply        │
│     - Expected outcome                      │
│     - Rollback procedure                    │
│     - Risk level: MEDIUM                    │
└─────────────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  4. Request Human Approval                  │
│     Dashboard shows:                        │
│     ┌─────────────────────────────────────┐ │
│     │ Remediation Plan for mikrotik-12    │ │
│     │ Risk: MEDIUM | Downtime: None       │ │
│     │                                     │ │
│     │ Changes (dry-run validated):        │ │
│     │ ``` mikrotik                         │ │
│     │ /routing bgp instance               │ │
│     │ set default route-flap-damping=yes  │ │
│     │ ```                                 │ │
│     │                                     │ │
│     │ Expected: Reduce CPU to <30%        │ │
│     │ Rollback: Revert to config v142     │ │
│     │                                     │ │
│     │ [Approve] [Reject] [Defer]          │ │
│     └─────────────────────────────────────┘ │
└─────────────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  5. Execute (if approved)                   │
│     - Apply config via NETCONF/API          │
│     - Monitor for 5 minutes                 │
│     - Verify expected outcome               │
│     - Auto-rollback if metrics worsen       │
└─────────────────────────────────────────────┘
                   ↓
┌─────────────────────────────────────────────┐
│  6. Report Outcome                          │
│     "✅ Fix successful. CPU dropped to 18%. │
│      Route flapping stopped."               │
│                                             │
│     OR                                      │
│                                             │
│     "❌ Fix failed. Rolled back to v142.    │
│      Manual intervention required."         │
└─────────────────────────────────────────────┘
```

### 4.3 Safety Mechanisms

**Pre-Execution Validation**:
```python
def validate_remediation_plan(plan):
    checks = []
    
    # 1. Syntax validation
    if not validate_config_syntax(plan.config_changes, plan.device_type):
        checks.append("FAIL: Invalid syntax")
    
    # 2. Dry-run on device (NETCONF candidate config)
    if not device.commit_check(plan.config_changes):
        checks.append("FAIL: Device rejected config")
    
    # 3. Change window check
    if not in_maintenance_window() and plan.risk_level == "HIGH":
        checks.append("BLOCK: High-risk change outside maintenance window")
    
    # 4. Dependency check
    if has_dependent_services(plan.device_id):
        checks.append("WARN: Other services depend on this device")
    
    return checks
```

**Auto-Rollback**:
```python
def execute_with_rollback(plan, timeout=300):
    # Save current config
    backup = device.get_running_config()
    
    try:
        # Apply changes
        device.apply_config(plan.config_changes)
        
        # Monitor metrics for 5 minutes
        for i in range(timeout):
            current_metrics = get_device_metrics(plan.device_id)
            
            # If metrics worse than before, rollback
            if metrics_degraded(current_metrics, plan.baseline_metrics):
                device.restore_config(backup)
                return {"status": "rolled_back", "reason": "Metrics degraded"}
            
            time.sleep(1)
        
        # Success
        return {"status": "success"}
    
    except Exception as e:
        # Any error: immediate rollback
        device.restore_config(backup)
        return {"status": "error", "reason": str(e)}
```

**Audit Trail**:
```sql
CREATE TABLE remediation_audit (
    id SERIAL PRIMARY KEY,
    executed_at TIMESTAMPTZ NOT NULL,
    operator_id TEXT,          -- Who approved
    device_id TEXT,
    anomaly_id INTEGER REFERENCES anomaly_events(id),
    plan_description TEXT,
    config_changes TEXT,        -- Full diff
    approval_method TEXT,       -- 'manual', 'auto' (for low-risk)
    execution_result TEXT,      -- 'success', 'failed', 'rolled_back'
    outcome_notes TEXT
);
```

---

## Implementation Phases

### Phase 1: Foundation (Weeks 1-2) - COMPLETED ✅
- [x] Research completed
- [x] TimescaleDB setup
- [x] SNMP poller (Python/Telegraph)
- [x] Basic anomaly detection (Z-score)
- [x] Active Insights dashboard widget (Integrated into Console)

### Phase 2: Multi-Vendor Integration (Weeks 3-4) - COMPLETED ✅
- [x] NAPALM integration for all vendor types
- [x] gNMI collector (Juniper/Nokia)
- [x] Fiber optic DDM monitoring
- [x] Event correlation engine

### Phase 3: AI Analysis (Weeks 5-6)
- [ ] LLM root cause analysis
- [ ] Natural language alert generation
- [ ] Operator feedback collection
- [ ] Baseline learning refinement

### Phase 4: Remediation (Weeks 7-8)
- [ ] Safe actions library
- [ ] Human approval workflow
- [ ] Dry-run validation
- [ ] Auto-rollback mechanism

### Phase 5: Learning & Optimization (Ongoing)
- [ ] Collect remediation outcomes
- [ ] Train LoRA on network-specific patterns
- [ ] Improve prediction accuracy
- [ ] Expand safe actions library

---

## Success Metrics (6 Months)

- **Proactive Detection**: 80%+ of issues caught before customer reports
- **False Positive Rate**: <10% (AI alerts that are noise)
- **Remediation Success**: 90%+ of approved actions resolve issue
- **MTTI**: <3 minutes (Mean Time to Innocence)
- **MTTR**: <15 minutes (Mean Time to Repair)
- **Operator Time Saved**: 3-4 hours/day

---

**Next**: Implementation starts with Phase 1 foundation.
