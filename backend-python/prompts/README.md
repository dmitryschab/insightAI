# Prompt Versioning & Management System

## Overview

Professional prompt management system with versioning, A/B testing, guardrails, and performance tracking for InsightAI.

## Architecture

```
prompts/
├── __init__.py                  # Public API exports
├── prompt_manager.py            # Central prompt loader & version manager
├── guardrails.py                # Safety filters & content moderation
├── templates.py                 # Reusable prompt templates
├── ab_testing/
│   ├── ab_test_manager.py      # A/B test orchestration
│   ├── experiments/            # Active experiments (YAML)
│   └── results/                # Test results (YAML)
├── library/                    # Versioned prompt storage
│   ├── agent/
│   │   ├── system_v1.yaml      # Original agent prompt
│   │   └── system_v2.yaml      # Enhanced version
│   ├── rag/
│   │   └── default_v1.yaml     # RAG system prompt
│   └── judge/
│       ├── answer_quality_v1.yaml
│       └── hallucination_v1.yaml
└── README.md                    # This file
```

---

## 🚀 **Quick Start**

### 1. Load a Prompt

```python
from prompts import PromptManager

# Get prompt manager
pm = PromptManager()

# Load latest version
agent_prompt = pm.get("agent", version="latest")

# Load specific version
agent_v1 = pm.get("agent", version="1.0.0")
agent_v2 = pm.get("agent", version="2.0.0")

# Get prompt content and config
content = agent_prompt["prompt"]
config = agent_prompt["config"]  # temperature, max_tokens, etc.
```

### 2. Render with Variables

```python
# For judge prompts with variables
judge_prompt = pm.get("judge", name="answer_quality")

rendered = pm.render(judge_prompt, {
    "question": "What is machine learning?",
    "ai_answer": "ML is a subset of AI...",
    "ground_truth": "Machine learning is...",
    "context": "Retrieved context..."
})
```

### 3. Apply Guardrails

```python
from prompts import Guardrails

guards = Guardrails()

# Validate input
violations = guards.validate_input("User's question here")

# Validate output with citation requirement
violations = guards.validate_output(
    "AI response here [Source: Doc.pdf, Chunk 5]",
    require_citations=True,
    min_citations=1
)

# Check if passed
if not violations:
    print("✅ All guardrails passed")
else:
    for v in violations:
        print(f"{v.severity}: {v.message}")
```

### 4. Run A/B Test

```python
from prompts.ab_testing import ABTestManager

# Create test manager
ab = ABTestManager()

# Create experiment
exp = ab.create_experiment(
    name="Agent Prompt v2 Test",
    category="agent",
    variant_a="1.0.0",  # Current version
    variant_b="2.0.0",  # New version
    metric="correctness_score",
    traffic_split=0.5  # 50/50 split
)

# In your application code:
variant = ab.select_variant(exp.test_id)  # Returns "A" or "B"
version = ab.get_prompt_version(exp.test_id, variant)

# ... use prompt, get results ...

# Record result
ab.record_result(
    test_id=exp.test_id,
    variant=variant,
    metric_value=4.5,  # Correctness score
    latency_ms=1250,
    additional_metrics={"citation_accuracy": 0.95}
)

# After collecting enough data:
results = ab.analyze_results(exp.test_id)
print(f"Winner: {results['conclusion']['winner']}")
print(f"Improvement: {results['conclusion']['improvement_percent']}%")
```

---

## 📦 **Components**

### 1. PromptManager

**Purpose**: Central API for loading and managing versioned prompts

**Key Methods**:
- `get(category, name, version)` - Load prompt
- `render(prompt_data, variables)` - Render with variables
- `list_versions(category, name)` - List available versions
- `compare_versions(cat, name, v1, v2)` - Compare two versions
- `update_performance(cat, name, ver, metrics)` - Update performance data

**Features**:
- ✅ LRU caching for performance
- ✅ Automatic "latest" version resolution
- ✅ YAML-based storage
- ✅ Performance metrics tracking

### 2. Guardrails

**Purpose**: Safety, validation, and content moderation

**Key Methods**:
- `validate_input(text)` - Check input against rules
- `validate_output(text, require_citations, min_citations)` - Check output
- `enforce(text, is_input, require_citations)` - Enforce rules
- `redact_pii(text)` - Remove PII
- `check_hallucination_risk(text, context)` - Risk assessment

**Guardrails**:
- ✅ Length limits (input/output)
- ✅ PII detection (email, phone, SSN, credit card)
- ✅ Profanity filtering
- ✅ Citation format validation
- ✅ Hallucination risk scoring

### 3. Templates

**Purpose**: Reusable prompt templates with composition

**Key Classes**:
- `PromptTemplate` - Variable substitution and composition
- `TemplateComponents` - Pre-defined components
- `FewShotTemplate` - Few-shot prompting

**Helper Functions**:
- `create_rag_prompt(question, context, ...)` - Build RAG prompt
- `create_judge_prompt(question, ai_answer, ...)` - Build judge prompt

### 4. ABTestManager

**Purpose**: A/B testing for prompt optimization

**Key Methods**:
- `create_experiment(...)` - Set up A/B test
- `select_variant(test_id)` - Traffic splitting
- `record_result(test_id, variant, metric, ...)` - Record data
- `analyze_results(test_id)` - Statistical analysis
- `complete_experiment(test_id)` - Finalize and declare winner

**Features**:
- ✅ Configurable traffic splits
- ✅ Statistical significance testing (t-test)
- ✅ Confidence levels
- ✅ Automatic winner detection
- ✅ Performance comparison

---

## 📄 **Prompt YAML Schema**

```yaml
version: "1.0.0"              # Semantic versioning
name: "prompt_name"           # Identifier
category: "agent"             # agent, rag, judge, tools
created_at: "2025-01-23"      # Creation date
created_by: "author"          # Creator
status: "active"              # active, testing, deprecated, archived

# LLM Configuration
config:
  temperature: 0.7
  max_tokens: 2048
  top_p: 1.0
  frequency_penalty: 0.0
  presence_penalty: 0.0

# Prompt content (with optional {variables})
prompt: |
  Your prompt text here.
  Can include {variable} placeholders.

# Metadata for tracking
metadata:
  tags: ["tag1", "tag2"]
  use_cases: ["use case 1"]
  strengths: ["strength 1"]
  weaknesses: ["weakness 1"]

# Performance metrics (updated from evaluations)
performance:
  avg_correctness_score: 4.2
  avg_citation_accuracy: 0.95
  avg_latency_ms: 1250
  hallucination_rate: 0.02
  total_uses: 1500

# Changelog
changelog:
  - version: "1.0.0"
    date: "2025-01-23"
    changes: "Initial version"
    author: "author_name"
```

---

## 🔧 **Integration Example**

### Before (Hardcoded):
```python
# agent_service.py
def _create_agent(self):
    agent = initialize_agent(
        tools=self.tools,
        llm=self.llm,
        agent_kwargs={
            "prefix": """You are a helpful AI assistant...

            CRITICAL RULES:
            1. Use search_documents tool
            2. Cite with [Source: file, Chunk X]
            ..."""
        }
    )
```

### After (Versioned):
```python
# agent_service.py
from prompts import PromptManager

def _create_agent(self, prompt_version="latest"):
    pm = PromptManager()

    # Load prompt with version control
    prompt_data = pm.get("agent", version=prompt_version)

    # Get config
    config = pm.get_config(prompt_data)

    # Update LLM with prompt config
    self.llm.temperature = config.get("temperature", 0.7)

    agent = initialize_agent(
        tools=self.tools,
        llm=self.llm,
        agent_kwargs={
            "prefix": prompt_data["prompt"]
        }
    )

    return agent
```

---

## 📊 **A/B Testing Workflow**

### 1. Create Experiment
```bash
python -m prompts.ab_testing.create_experiment \
  --name "Agent v2 Citation Test" \
  --category agent \
  --variant-a 1.0.0 \
  --variant-b 2.0.0 \
  --metric citation_accuracy
```

### 2. Deploy with Traffic Split
```python
# In production code
ab = ABTestManager()
variant = ab.select_variant("test_20250123_140530")
version = ab.get_prompt_version("test_20250123_140530", variant)

# Use the selected version
agent = AgentService(prompt_version=version)
```

### 3. Record Results
```python
# After getting response
ab.record_result(
    test_id="test_20250123_140530",
    variant=variant,
    metric_value=response["citation_accuracy"],
    latency_ms=response["latency_ms"]
)
```

### 4. Analyze
```python
# After collecting 30+ samples per variant
results = ab.analyze_results("test_20250123_140530")

if results["conclusion"]["winner"] == "B":
    print(f"🏆 Version 2.0.0 wins with {results['conclusion']['improvement_percent']}% improvement!")
    print("Deploying to all traffic...")
```

---

## 🎯 **Best Practices**

### Versioning
- Use semantic versioning (MAJOR.MINOR.PATCH)
- MAJOR: Breaking changes to prompt structure
- MINOR: New features or significant improvements
- PATCH: Bug fixes or minor tweaks
- Always update changelog

### Testing
- Test new prompts on golden dataset first
- Require 30+ samples per variant for A/B tests
- Use 95% confidence level for significance
- Monitor latency alongside quality metrics

### Guardrails
- Always validate outputs for citation-required prompts
- Set appropriate length limits
- Enable PII detection for user-facing applications
- Log violations for monitoring

### Performance
- Track metrics in YAML files
- Update after evaluation runs
- Use metrics for version comparison
- Automate metric collection

---

## 📈 **Metrics Tracked**

| Metric | Description | Source |
|--------|-------------|--------|
| `avg_correctness_score` | 1-5 scale correctness | LLM-as-judge |
| `avg_citation_accuracy` | % of correct citations | Evaluation |
| `avg_latency_ms` | Response time | System |
| `hallucination_rate` | % with hallucinations | Judge |
| `total_uses` | Usage count | System |
| `success_rate` | % non-error responses | System |

---

## 🔄 **Migration Guide**

### Step 1: Extract Hardcoded Prompts
Identify all prompts in your codebase:
```bash
grep -r "You are" app/services/
```

### Step 2: Create YAML Files
Convert each prompt to YAML format with metadata.

### Step 3: Update Services
Replace hardcoded strings with PromptManager calls.

### Step 4: Test
Verify behavior matches with `version="1.0.0"`.

### Step 5: Iterate
Create v2 versions and A/B test improvements.

---

## 💼 **Job Interview Showcase**

**Talking Points**:
- "I built a comprehensive prompt versioning system with A/B testing"
- "Implemented guardrails for safety and citation validation"
- "Achieved automated prompt optimization with statistical testing"
- "Centralized prompt management reduced code duplication"
- "YAML-based versioning enables non-technical prompt updates"

**Demonstrate**:
1. Show YAML prompt structure
2. Explain A/B testing workflow
3. Show guardrails in action
4. Compare prompt versions
5. Display performance metrics

---

## 📚 **References**

- **Semantic Versioning**: https://semver.org/
- **A/B Testing**: Statistical significance with scipy
- **Guardrails**: PII detection, content moderation
- **Prompt Engineering**: Best practices for LLMs

---

**Created**: 2025-01-23
**Version**: 1.0.0
**Status**: Production-ready
**Coverage**: Comprehensive prompt management
