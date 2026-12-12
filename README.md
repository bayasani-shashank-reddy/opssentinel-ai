# OpsSentinel AI — Multi-Agent Incident Investigation & Response System

**Team:** Aavishpa (`Bayasani Shashank Reddy`, `Dhannarapu Aashritha`, `Gatla Vipul`, `J Pavan Tej`)  
**Competition:** Code Relay 5.0 (IIT Bhubaneswar — WebnD)  
**Track:** Web2 Track — Agentic AI & Automation (`Sub-Track 04: Incident Response Agent`)  
**Tagline:** *Detect. Investigate. Recommend. Verify.*

---

## Overview
OpsSentinel AI is an auditable multi-agent incident response prototype built around TrueForge's safety-first agentic architecture. It ingests simulated alerts, noisy logs, and system metrics; runs specialized sub-agents; pauses at a **compulsory Human Approval Gate** before any mutating action; verifies simulated recovery inside an **AST-validated Python diagnostic sandbox**; and persists cross-run lessons in SQLite memory.

## TrueForge Core Capabilities Implemented (6 / 6)
1. **Tool Approval (Compulsory):** Hard state pause (`AWAITING_APPROVAL`) before `remediation_mcp.execute_action`, supporting `Approve`, `Reject`, and `Request Modification`.
2. **Sub-Agents:** `OrchestratorAgent` + 6 typed specialists (`MonitoringAgent`, `LogAnalysisAgent`, `MetricsAnalysisAgent`, `RootCauseAnalysisAgent`, `RemediationAgent`, `VerificationAgent`).
3. **Memory:** Cross-run SQLite `incident_memory` surfaces past fixes and blocks repeating remediations that failed verification.
4. **Context Engineering:** `ContextCompactor` deduplicates 140+ log lines (>90% reduction); `SkillRegistry` defers loading `SKILL.md` runbooks until matched.
5. **MCP Tools & Skills:** 7 typed MCP-schema tools across 6 servers + 3 modular `SKILL.md` packs (`skills/`).
6. **Sandboxed Code Execution:** AST-allowlisted verification script executed in isolated `python -I` subprocess before marking any incident `RESOLVED`.

## Quick Start

### 1. Backend (FastAPI)
```bash
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (React + TypeScript + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173`.

### 3. Automated Tests
```bash
pytest -v tests/test_opssentinel.py
```

## Environment Variables (`.env.example`)
No paid API key is required. Leave `GEMINI_API_KEY` empty to run the deterministic evidence-weighted fallback, or supply a Gemini API key to enable live `gemini-2.5-flash` RCA synthesis.

## Competition Disclosures
- All telemetry, logs, metrics, and infrastructure actions operate on 100% synthetic simulated state.
- No secrets or API keys are committed.
