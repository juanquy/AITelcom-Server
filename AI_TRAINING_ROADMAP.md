# AI Training & Evolution Roadmap

## Building an Intelligent NOC Assistant for Fiber & Wireless ISPs

---

## 🎯 Vision

Create a **persistent, retroactive, and proactive AI system** that helps NOC technicians solve network issues using natural language and industry-standard networking terminology. The system learns from your network's behavior, historical incidents, and operational patterns without requiring expensive cloud services or extensive GPU resources.

---

## 🏗️ System Architecture

```mermaid
graph TD
    A[NOC Technician Query] --> B{Intent Detection}
    B --> C[Context Gathering Layer]
    
    C --> D[Vector DB<br/>Documentation & Runbooks]
    C --> E[Zabbix<br/>Real-time Alarms]
    C --> F[NAPALM<br/>Device Status]
    C --> G[Database<br/>Historical Incidents]
    
    D --> H[Context Assembly]
    E --> H
    F --> H
    G --> H
    
    H --> I[LLM Analysis<br/>Qwen 2.5 / Llama 3.1]
    I --> J[Tool Execution<br/>If Needed]
    J --> K[Response Generation]
    K --> L[WebUI Display]
    
    L --> M{User Feedback}
    M -->|Thumbs Up/Down| N[Training Data Collection]
    N --> O[Optional: LoRA Fine-tuning]
    O -.->|Improved Model| I
    
    style I fill:#4CAF50
    style D fill:#2196F3
    style N fill:#FF9800
```

### **Key Components**

#### 1. **RAG (Retrieval-Augmented Generation) Layer**

- **Vector Database**: ChromaDB or FAISS
- **Stores**: Network topology, runbooks, past incidents, vendor docs
- **Updates**: Real-time (no retraining needed)
- **Resource**: ~500MB RAM

#### 2. **Real-Time Data Sources**

- **Zabbix**: Alarms, metrics, host status
- **NAPALM**: Device facts, interface status, configurations
- **Database**: Historical patterns, anomaly baselines
- **Flow Data**: Traffic analysis, top applications

#### 3. **LLM Core**

- **Base Model**: Qwen 2.5 7B or Llama 3.1 8B
- **Quantization**: 4-bit (reduces VRAM 60-70%)
- **VRAM Usage**: 4-8GB
- **Inference Speed**: 1-3 seconds per response

#### 4. **Tool System**

- **Read Tools**: Execute immediately (device facts, alarms, metrics)
- **Act Tools**: Require approval (configuration changes, reboots)
- **Approval Workflow**: Stored in `pending_actions` table

---

## 📅 Implementation Phases

### **Phase 1: RAG Foundation** (Weeks 1-4)

**Goal**: Enable AI to use YOUR network documentation

#### Week 1-2: Vector Database Setup

**Tasks**:

- [ ] Install ChromaDB or FAISS
- [ ] Create document ingestion pipeline
- [ ] Build embedding service (sentence-transformers)
- [ ] Create admin UI for document upload

**Documents to Upload**:

- Network topology diagrams (PDF, images)
- Device inventory spreadsheets
- Troubleshooting runbooks (Markdown, Word docs)
- Past incident reports
- Vendor-specific quirks and procedures
- Escalation contacts and procedures

**Code Changes**:

```python
# New file: services/server/rag/vector_store.py
class VectorStore:
    def add_document(self, text: str, metadata: dict)
    def search(self, query: str, top_k: int = 5)
    def update_document(self, doc_id: str, text: str)
```

**WebUI**:

- `/admin/knowledge-base` - Upload/manage documents
- Document preview and metadata editing
- Search testing interface

**Estimated Time**: 40-60 hours (1-2 weeks with AI coding agent)

#### Week 3-4: RAG Integration

**Tasks**:

- [ ] Modify `AgentOrchestrator` to query vector DB
- [ ] Add context assembly logic
- [ ] Implement relevance scoring
- [ ] Add citation tracking (show which docs were used)

**Code Changes**:

```python
# Modified: services/server/agent/orchestrator.py
def build_system_prompt(self):
    # Add RAG context
    relevant_docs = self.vector_store.search(user_query, top_k=3)
    context = f"Relevant documentation:\n{relevant_docs}\n\n"
    # ... existing prompt ...
```

**WebUI**:

- Show "Sources Used" in chat responses
- Highlight relevant document sections

**Estimated Time**: 30-40 hours (1 week with AI coding agent)

---

### **Phase 2: Enhanced Prompting** (Weeks 5-6)

**Goal**: Teach AI your specific terminology and procedures

#### ISP-Specific Prompt Engineering

**Tasks**:

- [ ] Create 30-50 example Q&A pairs
- [ ] Add fiber optic troubleshooting patterns
- [ ] Add wireless link troubleshooting patterns
- [ ] Include your device naming conventions
- [ ] Add escalation procedures

**Example Additions**:

```python
FIBER_TROUBLESHOOTING = """
When user reports fiber link issues:
1. Check optical power levels (should be -15dBm to -25dBm)
2. If power < -25dBm: Likely fiber cut or dirty connector
3. Check Zabbix for interface down alarms
4. Review last 24h for flapping patterns
5. If persistent: Create field tech ticket

Example:
User: "Dallas-Austin fiber is down"
Steps:
- zabbix_check_item(host="dallas-core", key="optical.power.rx")
- check_interface_status(device="dallas-core", interface="ge-0/0/5")
- Propose: Clean connectors, check fiber path, dispatch tech
"""
```

**Estimated Time**: 20-30 hours (3-4 days)

---

### **Phase 3: Training Infrastructure** (Weeks 7-12)

**Goal**: Build optional fine-tuning capability for future use

#### Week 7-8: Data Collection System

**Tasks**:

- [ ] Enable conversation logging
- [ ] Add user feedback UI (thumbs up/down)
- [ ] Create training data review dashboard
- [ ] Build approval/rejection workflow

**Database Schema**:

```sql
CREATE TABLE training_conversations (
    id SERIAL PRIMARY KEY,
    user_query TEXT,
    ai_response TEXT,
    tools_used JSONB,
    user_feedback VARCHAR(32), -- thumbs_up, thumbs_down, neutral
    approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP
);
```

**WebUI**:

- `/admin/training/review` - Review conversations
- Bulk approve/reject
- Edit examples for quality

**Estimated Time**: 40-50 hours (1-2 weeks)

#### Week 9-10: LoRA Training Pipeline

**Tasks**:

- [ ] Install training dependencies (transformers, peft, bitsandbytes)
- [ ] Create training script
- [ ] Build progress monitoring UI
- [ ] Implement model versioning

**Code Structure**:

```python
# New file: services/server/training/lora_trainer.py
class LoRATrainer:
    def prepare_dataset(self, conversations: List[dict])
    def train(self, config: TrainingConfig)
    def validate(self, test_set: List[dict])
    def save_adapter(self, path: str)
```

**WebUI**:

- `/admin/training/start` - Configure and start training
- Real-time progress dashboard
- Model comparison metrics

**Estimated Time**: 60-80 hours (2-3 weeks)

#### Week 11-12: Model Deployment System

**Tasks**:

- [ ] Build adapter loading system
- [ ] Create A/B testing framework
- [ ] Implement rollback mechanism
- [ ] Add performance monitoring

**Features**:

- Hot-reload adapters (no downtime)
- Route 10% of traffic to new model
- Auto-rollback if error rate spikes
- Version history and comparison

**Estimated Time**: 40-50 hours (1-2 weeks)

---

## 💰 Resource Requirements

### **Hardware**

| Component | Minimum | Recommended | Optimal |
|-----------|---------|-------------|---------|
| GPU VRAM | 6GB (RTX 3060) | 12GB (RTX 4060 Ti) | 24GB (RTX 4090) |
| System RAM | 16GB | 32GB | 64GB |
| Storage | 100GB SSD | 200GB SSD | 500GB NVMe |

### **Software Stack**

- **Base**: Ubuntu 22.04, Python 3.11+, CUDA 12.0+
- **LLM**: Ollama or vLLM
- **Vector DB**: ChromaDB (lightweight) or FAISS (faster)
- **Training**: PyTorch, Transformers, PEFT, BitsAndBytes

### **Ongoing Costs**

- **Electricity**: ~$20-40/month (GPU running 24/7)
- **Storage**: Grows ~1GB/month (logs, embeddings)
- **No cloud costs**: Everything runs on-premises

---

## ⏱️ Timeline Estimates

### **With AI Coding Agent (e.g., Cursor, GitHub Copilot, Antigravity)**

| Phase | Human Time | AI Agent Time | Total Calendar Time |
|-------|------------|---------------|---------------------|
| Phase 1: RAG Foundation | 10-15 hours | 60-80 hours | 2-3 weeks |
| Phase 2: Enhanced Prompts | 8-12 hours | 20-30 hours | 3-5 days |
| Phase 3: Training Infrastructure | 20-30 hours | 140-180 hours | 4-6 weeks |
| **Total** | **38-57 hours** | **220-290 hours** | **8-12 weeks** |

### **Without AI Coding Agent (Traditional Development)**

| Phase | Developer Time | Total Calendar Time |
|-------|----------------|---------------------|
| Phase 1: RAG Foundation | 80-120 hours | 3-4 weeks |
| Phase 2: Enhanced Prompts | 30-40 hours | 1 week |
| Phase 3: Training Infrastructure | 200-250 hours | 6-8 weeks |
| **Total** | **310-410 hours** | **10-13 weeks** |

**Key Insight**: AI coding agents reduce human effort by **80-85%** but still require human oversight for architecture decisions, testing, and quality control.

---

## 🚀 Quick Wins (First 2 Weeks)

### **Immediate Improvements (No Code Changes)**

1. **Enhance System Prompt** (2 hours)
   - Add 20 fiber troubleshooting examples
   - Add 20 wireless troubleshooting examples
   - Include your device naming patterns

2. **Create Runbook Library** (4-6 hours)
   - Document top 10 common issues
   - Create troubleshooting flowcharts
   - Upload to `/data/runbooks/`

3. **Configure Zabbix Integration** (2-3 hours)
   - Verify all critical devices are monitored
   - Set up alarm severity levels
   - Test Zabbix API connectivity

### **Expected Results**

- ✅ AI can answer 60-70% of common queries accurately
- ✅ Provides relevant troubleshooting steps
- ✅ Cites your documentation when available

---

## 📊 Success Metrics

### **Month 1 (RAG Only)**

- Tool selection accuracy: **75-85%**
- User satisfaction: **60-70%** positive feedback
- Response time: **2-4 seconds**
- Questions answered without escalation: **40-50%**

### **Month 3 (RAG + Enhanced Prompts)**

- Tool selection accuracy: **85-90%**
- User satisfaction: **75-85%** positive feedback
- Response time: **1-3 seconds**
- Questions answered without escalation: **60-70%**

### **Month 6+ (RAG + Optional Fine-Tuning)**

- Tool selection accuracy: **92-96%**
- User satisfaction: **85-90%** positive feedback
- Response time: **0.5-2 seconds**
- Questions answered without escalation: **70-80%**
- MTTI/MTTR improvement: **30-50%**

---

## 🛠️ Development Approach

### **Recommended: Iterative with AI Coding Agent**

#### Week 1-2: RAG MVP

```bash
# With AI agent (e.g., Cursor)
1. Prompt: "Implement ChromaDB vector store with document upload API"
2. Review generated code
3. Test with sample documents
4. Deploy to dev environment
```

#### Week 3-4: Integration

```bash
# With AI agent
1. Prompt: "Integrate vector store into AgentOrchestrator"
2. Add citation tracking
3. Test with real NOC queries
4. Iterate based on feedback
```

#### Week 5-12: Training System (Optional)

```bash
# With AI agent
1. Prompt: "Implement conversation logging with approval workflow"
2. Prompt: "Create LoRA training pipeline with progress monitoring"
3. Test with synthetic data
4. Deploy when ready for real training
```

### **Quality Assurance**

- **Unit Tests**: AI generates, human reviews
- **Integration Tests**: Human designs scenarios, AI implements
- **User Acceptance Testing**: NOC techs test with real issues
- **Performance Testing**: Automated load testing

---

## 🎓 Training the AI (When Ready)

### **Data Collection (Months 1-6)**

**Target**: 500-1000 approved conversations

**What to Log**:

- User query (exact wording)
- Tools called and parameters
- Results returned
- AI response
- User feedback (thumbs up/down)
- Resolution outcome (issue solved? escalated?)

**Quality Criteria**:

- ✅ Correct tool selection
- ✅ Accurate information
- ✅ Helpful response
- ✅ Positive user feedback

### **Fine-Tuning Process (Week 1-2)**

1. **Prepare Dataset** (4-6 hours)
   - Filter approved conversations
   - Balance tool distribution
   - Create train/validation split (80/20)

2. **Configure Training** (2-3 hours)
   - LoRA rank: 8-16
   - Learning rate: 2e-4
   - Epochs: 2-3
   - Batch size: 4-8 (based on VRAM)

3. **Train Model** (2-6 hours, automated)
   - Monitor loss curves
   - Check validation accuracy
   - Early stopping if overfitting

4. **Validate** (2-4 hours)
   - Test on held-out queries
   - Compare to base model
   - A/B test with 10% of traffic

5. **Deploy** (1 hour)
   - Load LoRA adapter
   - Monitor error rates
   - Rollback if issues detected

---

## 🔒 Safety & Compliance

### **Data Privacy**

- **PII Filtering**: Remove customer names, IPs, phone numbers
- **Anonymization**: Hash device IDs in training data
- **Retention**: Auto-delete logs after 90 days (configurable)

### **Change Control**

- **Read Tools**: Execute immediately (safe, read-only)
- **Act Tools**: Require approval workflow
- **Audit Trail**: All actions logged with user ID and timestamp

### **Rollback Procedures**

- Keep last 3 model versions
- One-click rollback in admin UI
- Automatic rollback if error rate > 10%

---

## 📚 Next Steps

### **Immediate (This Week)**

1. ✅ Review and approve this roadmap
2. ✅ Decide on Phase 1 start date
3. ✅ Assign team members (1 developer + 1 NOC lead)
4. ✅ Prepare initial documentation for RAG upload

### **Week 1**

1. Set up development environment
2. Install ChromaDB
3. Create document upload UI
4. Upload first 10 runbooks

### **Week 2**

1. Integrate RAG into agent
2. Test with real queries
3. Gather feedback from NOC team
4. Iterate on prompts

### **Month 2**

1. Enhance prompts with ISP-specific examples
2. Monitor usage and accuracy
3. Collect feedback for improvements

### **Month 3-6**

1. Continue data collection
2. Build training infrastructure (if approved)
3. Prepare for first fine-tuning run (optional)

---

## 💬 Questions?

**Q: Do we need fine-tuning at all?**  
A: No! RAG + good prompts gets you 80-90% of the value. Fine-tuning is optional for the last 10-20% improvement.

**Q: Can we start with just Phase 1?**  
A: Absolutely! That's the recommended approach. Phases 2-3 are optional enhancements.

**Q: What if our GPU is too small?**  
A: Use 4-bit quantization (reduces VRAM by 70%) or smaller models (Qwen 2.5 3B works on 4GB VRAM).

**Q: How do we measure success?**  
A: Track: (1) User satisfaction, (2) Questions answered without escalation, (3) MTTI/MTTR improvement.

---

*Built for fiber & wireless ISPs who want enterprise AI without enterprise costs.*
