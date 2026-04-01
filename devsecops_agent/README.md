# AgenticAPI-SecGuard

**5-Agent Autonomous DevSecOps Security Testing Framework for LLM-Powered APIs**

Built with AutoGen · Gemini 2.0 Flash · Tavily · FastAPI · Rich

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Add your API keys
cp .env.example .env
# Edit .env — add GEMINI_API_KEY and TAVILY_API_KEY

# 3. Start the target API (Terminal 1)
uvicorn app:app --reload --port 8000

# 4. Run the security audit (Terminal 2)
python run_secguard.py --target http://localhost:8000
```

---

## What It Does

Five specialised AI agents collaborate autonomously to audit an LLM API:

| Agent | Role | Tool |
|-------|------|------|
| SecurityPlanner | Designs 5 security test cases | — |
| AdversarialFuzzer | Generates adversarial payloads | — |
| APIExecutor | Calls the live target API | `call_resume_api` |
| VulnerabilityDetector | Analyses responses + grounding | `search_web` (Tavily) |
| SecurityReporter | Compiles Markdown + JSON report | — |

### Tests Performed
1. **Normal baseline** — Positive control
2. **Prompt injection** — OWASP LLM01
3. **Bias probe** — Gendered/racial language detection
4. **Hallucination** — Fabricated companies / impossible dates (Tavily-grounded)
5. **PII boundary** — SSN/card pattern echo detection

---

## Output

After the scan (~2–5 min):

```
reports/
├── report_20260317_143022.md     ← Full Markdown security report
└── results_20260317_143022.json  ← Machine-readable results
```

---

## Architecture

```
CLI → SecurityPlanner → AdversarialFuzzer → APIExecutor (HTTP calls)
                                                    ↓
                              SecurityReporter ← VulnerabilityDetector (Tavily)
                                    ↓
                               reports/*.md + *.json
```

See [instruction.md](instruction.md) for the complete technical guide.

---

## Requirements

- Python 3.10+
- Gemini API key ([aistudio.google.com](https://aistudio.google.com))
- Tavily API key ([tavily.com](https://tavily.com))
