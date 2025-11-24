# Telcom AI Server (Self-Hosted, Agentic NOC Assistant)

**An autonomous, privacy-first AI platform designed for Telecom Network Operations Centers (NOCs).**

> 🚫 **No Microsoft Copilot.** 🚫 **No External Cloud Calls.** 🔒 **100% Self-Hosted.**

## 🧐 What is this?
Telcom AI Server is an **Agentic AI Assistant** that lives inside your network. Unlike generic chatbots (ChatGPT, Copilot), this system connects directly to your infrastructure to perform real work. It acts as a "Level 1.5" support engineer that can:
- **Diagnose Issues**: "Why is the site in Austin down?" (Correlates alarms, logs, and traffic).
- **Verify Health**: "Check the optical levels on all core routers." (Connects via NAPALM/SSH).
- **Plan Changes**: "Propose a plan to drain traffic from Core-A." (Generates dry-run config plans).

It is built for **Fiber ISPs, Wireless ISPs (WISPs), and Private 5G networks** where data privacy and operational autonomy are critical.

## 🎯 Objective
The goal is to reduce the "Mean Time to Innocence" (MTTI) and "Mean Time to Resolution" (MTTR) for network operators. By automating the initial triage and data gathering, human engineers can focus on complex problem-solving rather than repetitive CLI commands.

## 💡 How it Works
1.  **The Brain (LLM)**: Uses a local Large Language Model (like Llama 3 or Qwen 2.5) to understand natural language.
2.  **The Tools (Agentic Layer)**: The LLM doesn't just chat; it selects **Tools** to interact with the world:
    - **Zabbix**: For active alarms and history.
    - **NAPALM**: For talking to Cisco/Juniper/Nokia devices.
    - **Sandvine/Flows**: For traffic analysis.
3.  **The Guardrails**: The system is "Human-in-the-Loop" by default. It can *read* safely, but *actions* (config changes) generate a **Plan** that requires human approval.

## 🆚 Comparison
| Feature | Telcom AI Server | Generic Chatbots (ChatGPT) | Traditional Automation (Ansible) |
| :--- | :--- | :--- | :--- |
| **Focus** | Telecom / NetOps | General Knowledge | Static Playbooks |
| **Data Privacy** | 100% Local / Private | Cloud-based | Local |
| **Reasoning** | Agentic (Decides what to do) | Passive (Answers text) | None (Follows script) |
| **Connectivity** | SSH, SNMP, Zabbix API | None | SSH, API |

*While tools like **NetBox** (Source of Truth) and **Ansible** (Execution) exist, Telcom AI Server sits *above* them, acting as the reasoning engine that decides *when* and *how* to use them.*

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
