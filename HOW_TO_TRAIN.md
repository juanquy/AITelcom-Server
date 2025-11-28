# How to Train Your Telcom AI

**A step-by-step guide to building a custom, fine-tuned AI assistant for your network operations.**

---

## 🎯 What You'll Achieve

By the end of this guide, you will have:
- ✅ A working AI assistant that understands YOUR network
- ✅ Automated training data collection from daily NOC operations
- ✅ A custom LoRA fine-tuned model specialized for your infrastructure
- ✅ Self-improving system that gets smarter over time

**Time Investment**: 
- Initial setup: 2-4 hours
- Weekly maintenance: 30 minutes (reviewing training data)
- Training runs: Automated (happens overnight)

---

## 📋 Prerequisites

### Hardware Requirements

**Minimum** (Budget ISP):
- Single GPU with 6GB+ VRAM (RTX 3060, RTX A2000)
- 16GB RAM
- 100GB free disk space

**Recommended** (Standard ISP):
- Single GPU with 12GB+ VRAM (RTX 5070 Ti, RTX 4060 Ti 16GB)
- 32GB RAM
- 200GB free disk space

**Optimal** (Large ISP/MSP):
- Multi-GPU setup (2-3x RTX A2000 12GB, or RTX 4090 24GB)
- 64GB RAM
- 500GB SSD storage

### Software
- Ubuntu 22.04+ (or compatible Linux)
- Python 3.11+
- CUDA 12.0+ (for NVIDIA GPUs)
- Telcom AI Server already installed and running

---

## Phase 1: Initial Setup (Day 1)

### Step 1: Configure Your Model

1. **Access the admin panel**:
   ```
   Navigate to: http://your-server:8080/admin/settings/llm
   ```

2. **Auto-detect your hardware**:
   - The system will scan your GPU and recommend a model tier
   - For RTX 5070 Ti (12GB): **Qwen 2.5 7B** recommended
   - For RTX 3060 (12GB): **Qwen 2.5 3B** recommended
   - For RTX 4090 (24GB): **Qwen 2.5 14B** or **Llama 3.1 8B** recommended

3. **Configure quantization**:
   - Select **4-bit quantization** (reduces VRAM by 60-70%)
   - This allows larger models on smaller GPUs with minimal quality loss

4. **Save and apply**:
   - Click "Apply Configuration"
   - System will download the model (may take 10-30 minutes first time)
   - Monitor VRAM usage on the dashboard

### Step 2: Enable Training Data Collection

1. **Navigate to**: `http://your-server:8080/admin/settings/training`

2. **Enable automatic logging**:
   ```
   ☑ Collect training data from conversations
   ☑ Log tool usage and outcomes
   ☐ Include PII (disable for privacy compliance)
   ```

3. **Set collection rules**:
   - **Auto-approve successful queries**: Optional (saves manual review time)
   - **Minimum confidence threshold**: 0.7 (only log when AI is confident)
   - **User feedback required**: Enabled (collect thumbs up/down)

4. **Configure storage**:
   - **Max conversations**: 10,000 (older data auto-archived)
   - **Storage location**: `data/training/conversations/`

---

## Phase 2: Bootstrapping (Weeks 1-4)

**Goal**: Let the AI learn from real usage while collecting training data.

### How the AI Already Knows Networking

Out of the box, models like **Qwen 2.5** and **Llama 3.1** have been trained on:
- 📚 Cisco/Juniper/Nokia documentation
- 📚 Network engineering forums and Stack Overflow
- 📚 RFC documents and protocol specifications
- 📚 Common troubleshooting workflows

**What it doesn't know yet**:
- ❌ How to use YOUR specific tools (Zabbix, NAPALM, Sandvine)
- ❌ Your network topology and device naming conventions
- ❌ When to call which tool for your operations

### Few-Shot Prompting (Zero Training Required)

The system uses **in-context learning** - it sees examples of correct tool usage before processing your query.

**How it works**:
```
System Prompt (sent with every query):

You are a NOC assistant. Available tools:

1. zabbix_check_problems(host: str)
   Use when: User asks "Is device X down?" or "Check alarms"
   Example: "Is core-austin offline?" → zabbix_check_problems(host="core-austin")

2. read_device_facts(device: str)  
   Use when: User asks for device info, model, uptime
   Example: "Show me router details" → read_device_facts(device="router-name")

[15-20 more examples...]

User Query: "Why is the Dallas router down?"
```

The AI learns the pattern and selects the correct tool!

### Collecting Quality Data

**Week 1-4 Focus**: Use the system normally, let it log everything.

**Best practices**:
1. **Use it daily**: More queries = more training data
2. **Give feedback**: Thumbs up/down on every response
3. **Vary your questions**: Ask in different ways ("router down" vs "device offline" vs "no ping")
4. **Test edge cases**: Unusual queries help the model generalize

**Target**: Collect **500+ conversations** before first training run.

---

## Phase 3: Review & Approve Data (Week 5)

### Step 1: Access Training Data Review

Navigate to: `http://your-server:8080/admin/training`

You'll see a dashboard:
```
┌─────────────────────────────────────────────┐
│ Training Data Overview                      │
├─────────────────────────────────────────────┤
│ Total Conversations: 523                    │
│ Pending Review: 412                         │
│ Approved: 89                                │
│ Rejected: 22                                │
│ Ready for Training: ✅ (500+ approved)       │
└─────────────────────────────────────────────┘
```

### Step 2: Review Individual Conversations

For each conversation, you'll see:
- **User Query**: "Is core-router-1 down?"
- **AI Decision**: Selected tool `zabbix_check_problems`
- **Parameters**: `{"host": "core-router-1"}`
- **Result**: Successful (returned alarm data)
- **AI Response**: "Core-router-1 has 2 active alarms..."
- **User Feedback**: 👍 (thumbs up)

**Actions**:
- ✅ **Approve**: Correct tool selection and good response
- ❌ **Reject**: Wrong tool or bad response
- ✏️ **Edit**: Correct the tool/params manually (becomes "gold standard" example)

### Step 3: Bulk Operations (Save Time)

**Approve all successful queries with positive feedback**:
```
Filters:
☑ Tool call succeeded
☑ User thumbs up
☐ Show only failed queries

[Approve All: 267 conversations]
```

**Quick review strategy** (30 minutes/week):
1. Auto-approve successful + positive feedback queries (90% of data)
2. Manually review failed queries (learn from mistakes)
3. Edit 5-10 examples to perfect them (high-quality examples boost performance)

---

## Phase 4: Train Your First Model (Week 5)

### Step 1: Initiate Training

From the training dashboard:
```
┌─────────────────────────────────────────────┐
│ LoRA Training Configuration                 │
├─────────────────────────────────────────────┤
│ Approved Conversations: 512                 │
│ Training / Validation Split: 80% / 20%      │
│                                             │
│ LoRA Settings (Advanced):                   │
│   Rank (r): 8                               │
│   Alpha: 16                                 │
│   Dropout: 0.05                             │
│   Epochs: 3                                 │
│                                             │
│ ⏱ Estimated Training Time: 2.5 hours        │
│ 💾 Estimated Disk Usage: 12 MB              │
│                                             │
│         [Start Training] [Schedule]         │
└─────────────────────────────────────────────┘
```

**Click "Start Training"** or **"Schedule"** for overnight run.

### Step 2: Monitor Progress

Training progress dashboard:
```
Training LoRA Adapter v1...
━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 45% (Epoch 2/3)

Metrics:
  Loss: 0.342 (decreasing ✓)
  Tool Selection Accuracy: 91.2%
  Validation Accuracy: 88.7%
  
GPU Usage:
  VRAM: 8.2 GB / 12 GB
  Temp: 68°C

Estimated completion: 1h 23m
```

### Step 3: Validate New Model

After training completes:
```
┌─────────────────────────────────────────────┐
│ LoRA Adapter v1 - Training Complete ✓       │
├─────────────────────────────────────────────┤
│ Training Accuracy: 92.1%                    │
│ Validation Accuracy: 89.3%                  │
│ Test Accuracy: 88.9%                        │
│                                             │
│ Improvement vs Base Model: +12.4%           │
│                                             │
│ Status: Ready for deployment                │
│                                             │
│   [Deploy to Production] [A/B Test] [Reject]│
└─────────────────────────────────────────────┘
```

**Decision criteria**:
- ✅ **Deploy**: Validation accuracy >85% and >5% improvement
- 🧪 **A/B Test**: Test on 20% of traffic first
- ❌ **Reject**: Accuracy <80% (collect more data)

### Step 4: Deploy and Test

1. **Click "Deploy to Production"**
2. System hot-reloads the model (no downtime)
3. **Test with real queries**:
   - Ask 10-20 common questions
   - Verify responses are accurate
   - Check response time (should be similar or faster)

**Rollback if needed**:
- Admin panel shows all previous versions
- One-click rollback to previous adapter

---

## Phase 5: Continuous Improvement (Ongoing)

### Automated Retraining

**Configure automatic retraining**:

```
┌─────────────────────────────────────────────┐
│ Automated Training Schedule                 │
├─────────────────────────────────────────────┤
│ Trigger Conditions (any):                   │
│  ☑ 500+ new approved conversations          │
│  ☑ Weekly on Sundays at 2:00 AM             │
│  ☐ Monthly on 1st of month                  │
│                                             │
│ Safety Checks:                              │
│  ☑ Require validation accuracy >85%         │
│  ☑ Auto-rollback if error rate spikes       │
│  ☑ Notify admins before deployment          │
│                                             │
│             [Enable Automation]             │
└─────────────────────────────────────────────┘
```

### Monitor Performance Over Time

**System tracks**:
- Tool selection accuracy (per tool)
- User satisfaction (thumbs up/down ratio)
- Response time (latency)
- Error rate

**Monthly review** (10 minutes):
1. Check accuracy trends (should improve over time)
2. Identify problematic tool calls (need more examples)
3. Review user feedback for patterns

---

## 🎓 Advanced Topics

### 1. Creating Gold Standard Examples

**Purpose**: Manually perfect 20-30 examples to boost training quality.

**How**:
1. Find common query types (e.g., "check router status")
2. Create perfect examples with ideal responses
3. Mark as "gold standard" in training UI
4. System weights these examples more during training

**Example**:
```json
{
  "query": "Is the Austin core router down?",
  "correct_tool": "zabbix_check_problems",
  "correct_params": {"host": "core-austin-01"},
  "ideal_response": "Checking Zabbix... Core-austin-01 has 2 active problems: [P1] Interface ge-0/0/5 down (Started: 14:23), [P3] High CPU usage 92% (Started: 14:20). The interface failure likely caused the CPU spike. Recommend checking fiber connection on ge-0/0/5.",
  "weight": 5.0  // 5x importance vs normal examples
}
```

### 2. Multi-Model Strategy

**For users with multiple GPUs**:

**GPU 1**: Production model (stable)  
**GPU 2**: Experimental new adapter (gets 10% of traffic)  
**GPU 3**: Training new version

**Benefits**:
- Test new models safely
- Zero downtime during training
- Compare performance side-by-side

### 3. Domain-Specific Adapters

**Create specialized adapters for different tasks**:

- **Adapter A**: Alarm triage (trained on alarm correlation data)
- **Adapter B**: Configuration changes (trained on change plans)
- **Adapter C**: Traffic analysis (trained on flow queries)

**System routes queries** to the best adapter based on intent.

### 4. Fine-Tuning for Your Vendors

**If you primarily use specific vendors**:

Collect 200+ examples for each:
- **Cisco-specific** adapter (IOS-XE, IOS-XR commands)
- **Juniper-specific** adapter (JunOS syntax)
- **Nokia-specific** adapter (SR-OS commands)

Trained models will know vendor quirks and CLI nuances.

### 5. Training on Proactive Insights

**Leverage the Anomaly Detection System**:

The "Proactive Insights" tab generates rich training data:
1. **Anomaly Detected**: System flags a CPU spike.
2. **AI Analysis**: LLM generates a root cause explanation.
3. **Operator Feedback**: You mark it as "Correct" or "False Positive".

**How to use this**:
- Filter training data for `source: anomaly_detection`
- **Correct** examples teach the model valid reasoning patterns.
- **False Positives** (with your corrections) teach the model to ignore noise.
- This creates a feedback loop where the monitoring system gets smarter about *your* specific network baselines.

---

## 🚨 Troubleshooting

### "Training fails with OOM (Out of Memory)"

**Solutions**:
1. Reduce batch size in training config (4 → 2)
2. Enable gradient checkpointing (saves VRAM)
3. Use 8-bit quantization instead of 4-bit
4. Reduce LoRA rank (8 → 4)

### "New model is worse than base model"

**Causes**:
- Not enough training data (<200 examples)
- Poor quality data (many wrong examples)
- Overfitting (too many epochs)

**Fixes**:
1. Collect 300+ more conversations
2. Re-review training data, reject bad examples
3. Reduce epochs (3 → 2)
4. Add validation checks

### "Training takes too long (>8 hours)"

**Optimizations**:
1. Reduce dataset size (use top 1000 best examples)
2. Increase batch size if VRAM allows (4 → 8)
3. Enable Flash Attention 2
4. Use mixed precision training (FP16)

### "Model selects wrong tools frequently"

**Diagnosis**:
1. Check tool distribution in training data
   - If 90% is `zabbix_check_problems`, model overfits to it
2. Balance dataset (equal examples per tool)
3. Add more varied phrasings for each tool

**Fix**:
- Manually create 30 examples for underrepresented tools
- Retrain with balanced dataset

---

## 📊 Success Metrics

### After 1st Training (Week 5)
- ✅ Tool selection accuracy: **85-90%**
- ✅ User satisfaction: **70-80%** positive feedback
- ✅ Improvement vs base: **+10-15%**

### After 3 Months (3-4 retraining cycles)
- ✅ Tool selection accuracy: **92-95%**
- ✅ User satisfaction: **85-90%** positive feedback
- ✅ Response time: **<2 seconds**
- ✅ NOC efficiency: **30-40%** reduction in manual CLI lookups

### After 6 Months (Production Maturity)
- ✅ Tool selection accuracy: **95-98%**
- ✅ User satisfaction: **90%+** positive feedback
- ✅ Auto-resolves: **20-30%** of queries without human intervention
- ✅ MTTI/MTTR: **40-50%** improvement

---

## 💡 Best Practices Summary

1. **Start Small**: Begin with base model + few-shot prompting
2. **Use It Daily**: More usage = better training data
3. **Review Weekly**: 30 min/week reviewing conversations
4. **Train Monthly**: Until you have 2000+ examples, then quarterly
5. **Monitor Metrics**: Track accuracy trends over time
6. **Balance Data**: Ensure all tools have sufficient examples
7. **Test Before Deploy**: Always A/B test new models
8. **Keep Backups**: Maintain last 3 adapter versions for rollback

---

## 🎯 Next Steps

1. ✅ Complete Phase 1: Configure your model
2. ✅ Enable training data collection
3. ✅ Use the system for 4 weeks
4. ✅ Review and approve 500+ conversations
5. ✅ Train your first LoRA adapter
6. ✅ Deploy and measure improvement
7. ✅ Set up automated retraining

**Questions?** Check the [main README](README.md) or visit the [discussions forum](#).

---

*Built with ❤️ for small ISPs who can't afford expensive cloud AI services.*
