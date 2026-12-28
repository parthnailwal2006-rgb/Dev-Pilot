# Phase 13: Security & Hardening Self-Audit

**Date:** 2026-12-28
**Branch:** `main`
**Scope:** `backend/app`, `backend/tests`, `local-runner/runner`, `local-runner/tests`, `frontend/src`, dependency manifests, and git secret hygiene.

---

## 1. Static Analysis Summary

| Component | Tool | Command | Result |
| --- | --- | --- | --- |
| Backend | `ruff` | `ruff check app tests` | **Pass** (fixed 1 `I001` import-sorting error in `backend/tests/test_hardening_fixes.py`) |
| Backend | `mypy` | `mypy app` | **Pass** (`0` issues across `49` source files) |
| Backend | `bandit` | `bandit -r app` | **Pass** (`0` findings, `0` `#nosec`, `6,150` lines scanned) |
| Local Runner | `ruff` | `ruff check runner tests` | **Pass** (`0` issues) |
| Local Runner | `mypy` | `mypy runner` | **Pass** (`0` issues across `8` source files) |
| Local Runner | `bandit` | `bandit -r runner` | **Pass** (`0` findings, `4` reviewed `#nosec B108` container-internal `/tmp` flags in `runner/executor.py`, `1,895` lines scanned) |
| Frontend | `eslint` | `npm run lint` | **Pass** (`0` errors, `0` warnings) |
| Frontend | `vite` | `npm run build` | **Pass** (`dist/` built cleanly in `2.52s`) |

## 2. Test Suite Verification

| Component | Command | Result |
| --- | --- | --- |
| Backend | `pytest -q` | **182 passed** (`3.87s`) |
| Local Runner | `pytest -q` | **59 passed** (`1.16s`) |
| Frontend | `npm test` | **6 passed** (`4.10s`) |

## 3. Dependency Vulnerability Audits

| Component | Tool | Result | Notes |
| --- | --- | --- | --- |
| Frontend | `npm audit --audit-level=high` | **0 vulnerabilities** | Clean |
| Local Runner | `pip-audit -r requirements.txt` | **2 advisories in 1 dev-only package** | `pytest 8.4.2` (`PYSEC-2026-1845`, fixed in `9.0.3`; dev/test only) |
| Backend | `pip-audit -r requirements.txt` | **40 advisories across 10 packages** | See remediation table below |

### Backend `pip-audit` Findings (Deferred Major-Version Upgrades)

Major-version upgrades were intentionally deferred in this audit pass to avoid unverified breaking API changes across LangChain/LangGraph/cryptography prior to Phase 14 deployment:

| Package | Installed | Advisory IDs | Fix Version(s) | Scope / Pin |
| --- | --- | --- | --- | --- |
| `cryptography` | `44.0.3` | `PYSEC-2026-2141`, `PYSEC-2026-35`, `PYSEC-2026-3552`, `PYSEC-2026-3553`, `PYSEC-2026-3554`, `GHSA-537c-gmf6-5ccf` | `46.0.5`–`50.0.0` | Runtime (`<45.0.0` pin) |
| `langchain-core` | `0.3.86` | `PYSEC-2026-2193`, `PYSEC-2026-2562` | `1.2.11`–`1.2.22` | Runtime (`<1.0.0` pin) |
| `langgraph` | `0.6.11` | `PYSEC-2026-83` | `1.0.10` | Runtime (`<1.0.0` pin) |
| `langgraph-checkpoint-postgres` | `2.0.25` | `PYSEC-2026-3635`, `CVE-2026-115883` | `3.1.1`–`3.1.3` | Runtime (`<3.0.0` pin) |
| `langchain-nvidia-ai-endpoints` | `0.3.19` | `GHSA-g28h-2cmm-rj9x` | `1.4.2` | Runtime (`<1.0.0` pin) |
| `langchain-openai` | `0.3.35` | `PYSEC-2026-76` | `1.1.14` | Runtime (`<1.0.0` pin) |
| `langgraph-checkpoint` | `2.1.2` | `PYSEC-2026-1527`, `PYSEC-2026-2573`, `PYSEC-2026-2574` | `3.0.0`–`4.1.1` | Transitive (LangGraph) |
| `langgraph-sdk` | `0.2.15` | `PYSEC-2026-2194`, `PYSEC-2026-2575`, `PYSEC-2026-4240` | `0.3.15`–`0.4.4` | Transitive (LangGraph) |
| `orjson` | `3.13.0` | `PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406` | *(none published)* | Transitive |
| `pytest` | `8.4.2` | `PYSEC-2026-1845` | `9.0.3` | Dev/test only (`<9.0.0` pin) |

**Follow-up recommendation (before public/production launch):** Schedule a dedicated dependency-upgrade PR to migrate `cryptography` to `>=49`, `langgraph` + `langchain-core` + provider packages to `1.x`, `langgraph-checkpoint-postgres` to `>=3.1.3`, and `pytest` to `>=9.0.3`, then re-run full tests and `pip-audit`.

## 4. Secret & `.env` Hygiene

- `git ls-files` confirmed only `local-runner/.env.example` is tracked.
- `git status --ignored -s` confirmed `backend/.env` and `frontend/.env` are ignored by `.gitignore`.
- Regex scan over all tracked files for `ghp_`, `gho_`, `github_pat_`, `gsk_`, `nvapi-`, `AIza`, `sk-`, `lsv2_`, `AKIA`, and PEM private key headers returned **only 2 synthetic test fixtures** in `backend/tests/test_eval.py` (used to verify trace secret redaction).

## 5. Reviewed `#nosec` Annotations

All 4 `#nosec B108` suppressions in `local-runner/runner/executor.py` are strictly inside isolated Docker container arguments (`--tmpfs /tmp:rw,noexec,nosuid,size=128m` and `ruff --cache-dir /tmp/.ruff_cache`). Containers run with `--network none`, `--read-only`, `--user 1000:1000`, `--cap-drop ALL`, `--security-opt no-new-privileges`, memory/CPU/PID caps, and `:ro` workspace mounts.

## 6. Phase 13 Completion Checklist

- [x] `ruff`, `mypy`, and `bandit` pass on `backend/app` (and `ruff` passes on `backend/tests`).
- [x] `ruff`, `mypy`, and `bandit` pass on `local-runner/runner` (and `ruff` passes on `local-runner/tests`).
- [x] `npm run lint`, `npm test`, `npm run build`, and `npm audit --audit-level=high` pass on `frontend`.
- [x] No `.env` file or real secret is tracked in git.
- [ ] Upgrade major-version Python dependencies flagged by `pip-audit` (tracked above as a follow-up before production launch).
