# Telcom AI Server (Self-Hosted, Proactive NOC Assistant)

**An autonomous, privacy-first AI platform designed for Telecom Network Operations Centers (NOCs).**

> 🚫 **No Microsoft Copilot.** 🚫 **No External Cloud Calls.** 🔒 **100% Self-Hosted.**

## 🧐 What is this?
Telcom AI Server is a **Proactive Agentic AI Assistant** that continuously monitors your network and intelligently alerts operators BEFORE issues escalate. Unlike reactive chatbots (ChatGPT, Copilot), this system:

- **Watches Continuously**: Monitors all devices 24/7 via SNMP, gNMI, and Zabbix
- **Detects Anomalies**: Uses statistical baselines and machine learning to spot unusual behavior
- **Explains Intelligently**: LLM-powered root cause analysis tells you "why" and "what to do"
- **Acts Proactively**: Pushes insights to operators instead of waiting for questions
- **Fixes Safely**: Can execute remediation actions after human approval

It is built for **Fiber ISPs, Wireless ISPs (WISPs), and Private 5G networks** where data privacy and operational autonomy are critical. Supports multi-vendor environments including **Calix** (Cloud, CMS, SMx), **Cambium** (cnMaestro), **Cisco**, **Juniper**, and **Nokia** equipment.

## 🎯 Objective
Reduce **Mean Time to Innocence (MTTI)** and **Mean Time to Resolution (MTTR)** by catching problems before customers complain. The AI acts as a "Level 1.5 NOC Analyst" that never sleeps, watching for fiber degradation, CPU spikes, bandwidth saturation, and other anomalies.

## 💡 How it Works
1. **Continuous Monitoring**: SNMP/gNMI pollers collect metrics every 30 seconds (CPU, memory, optical power, bandwidth)
2. **Baseline Learning**: System learns "normal" behavior for each device over 7 days
3. **Anomaly Detection**: Statistical Z-score analysis flags deviations >3 standard deviations
4. **AI Root Cause Analysis**: LLM explains "why" the anomaly occurred and recommends actions
5. **Proactive Insights Console**: Dedicated tab in `/console` visualizing anomalies, device health, and optical signal levels
6. **Human-Approved Remediation**: AI proposes fixes, operator approves, system executes with auto-rollback

## 🆚 Comparison
| Feature | Telcom AI Server | Generic Chatbots (ChatGPT) | Traditional Automation (Ansible) | Zabbix/Grafana |
| :--- | :--- | :--- | :--- | :--- |
| **Focus** | Telecom / NetOps | General Knowledge | Static Playbooks | Visualization |
| **Data Privacy** | 100% Local / Private | Cloud-based | Local | Local |
| **Reasoning** | Agentic (Decides what to do) | Passive (Answers text) | None (Follows script) | Rule-based Alerts |
| **Monitoring** | Proactive (Watches 24/7) | Reactive (Waits for questions) | On-demand | Passive Dashboards |
| **Root Cause** | LLM-powered Analysis | N/A | N/A | Manual Investigation |

*While tools like **Zabbix** (Metrics) and **Ansible** (Automation) exist, Telcom AI Server sits *above* them, acting as the reasoning engine that correlates data and decides *when* and *how* to act.*

---

## 🚀 Quick Start (Ubuntu Bare Metal / LXC)
**Supported OS**: Ubuntu 22.04+ (VM, LXC, Incus, or Bare Metal)

1.  **Install**:
    ```bash
    git clone https://github.com/your-org/telcom-ai-server /opt/telcom-ai
    cd /opt/telcom-ai
    sudo bash deploy/install.sh
    ```
2.  **Configure**:
    Edit `/opt/telcom-ai/.env` to set your Zabbix URL, LLM provider, and secrets.
3.  **Run**:
    ```bash
    sudo systemctl restart telcom-server
    ```
4.  **Access**:
    - **UI**: `http://<your-ip>:8080/ui`
    - **Console**: `http://<your-ip>:8080/console`

## ✨ Key Features
- **Semantic Routing**: Ask "Check router status" and the AI knows to use the `check_interface` tool.
- **Zabbix Integration**: Visualize historical metrics and active problems directly in the chat.
- **Network Tool Realism**:
    - **Real Mode**: Connects to devices via NAPALM.
    - **Simulation Mode**: Generates realistic mock data for testing/demos (`SIMULATION_MODE=1`).
- **Deployment**: Native Systemd support for robust, always-on operation.

## 🏗️ Architecture
```
[ User ] <-> [ Web UI / Console ] <-> [ FastAPI Server ]
                                          |
                                    [ Orchestrator ]
                                          |
                                  +-------+-------+
                                  |       |       |
                              [ LLM ]  [ DB ]  [ Tools ]
                                                  |
                                          +-------+-------+
                                          |       |       |
                                      [Zabbix] [Net] [Flows]
```

## 🛠️ Development & Testing
- **Run Tests**: `pytest tests/`
- **Local Dev**: `make dev-run` (Hot reload)

## 📂 Repo Layout
- `services/server`: Core application code.
- `services/server/agent`: The brain (Orchestrator & Tools).
- `services/server/monitoring`: Proactive monitoring engine (SNMP, Anomaly Detection, Correlation).
- `deploy/`: Installation scripts for Ubuntu.
- `infra/`: Legacy Docker/LXD assets.

## 👨‍💻 Developer Guide

### Tech Stack
- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL (SQLAlchemy + asyncpg)
- **Frontend**: Jinja2 Templates + Vanilla JS + ECharts
- **LLM Client**: OpenAI-compatible API (supports vLLM, Ollama, OpenAI)

### Agent Architecture
The core logic resides in `services/server/agent/orchestrator.py`.
1.  **Intent Classification**: The `_decide_intent` method uses the LLM to analyze the user's query and select the appropriate tool (e.g., `read_device_facts` vs `zabbix_check_history`).
2.  **Tool Execution**: Tools are Python functions wrapped in a `Tool` dataclass. They return structured data (dicts).
3.  **Response Generation**: The LLM summarizes the tool output into a natural language response for the user.

### How to Add a New Tool
1.  **Define the Function**: Create a new function in `services/server/tools/` (e.g., `my_tool.py`).
    ```python
    def my_custom_tool(target: str) -> dict:
        return {"status": "ok", "target": target}
    ```
2.  **Register the Tool**: Update `services/server/agent/tools.py`:
    ```python
    # In build_registry()
    registry["my_tool"] = Tool(
        name="my_tool",
        description="Checks custom status",
        handler=my_custom_tool,
        parameters={"type": "object", "properties": {"target": {"type": "string"}}}
    )
    ```
3.  **Test**: Add a unit test in `tests/` and verify the Agent can route to it.

### Database Schema
- **`audit_events`**: Logs all user actions and tool executions.
- **`zabbix_events`**: Cache of active Zabbix problems.
- **`sandvine_metrics`**: Time-series data for traffic analysis.
- **`conversations`**: Chat history (if persistent storage is enabled).

---
*Built with ❤️ for the NetOps community.*
