#!/usr/bin/env python3
"""
AI Scientist — API test suite
==============================
Usage:
    python test_api.py           # fast tests only  (~5 s, no LLM calls)
    python test_api.py --full    # fast + full pipeline integration test (~6–8 min)

Requirements: httpx  (pip install httpx)
The backend must be running on http://localhost:8000
"""

import argparse
import asyncio
import json
import sys
import time
from typing import Any

import httpx

BASE = "http://localhost:8000"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

# A short, realistic hypothesis used for the integration test.
TEST_HYPOTHESIS = (
    "A paper-based lateral-flow immunoassay using colloidal-gold-labelled "
    "anti-CRP antibodies will detect C-reactive protein in fingerprick whole "
    "blood at concentrations below 10 mg/L within 15 minutes, providing a "
    "point-of-care alternative to laboratory ELISA for community sepsis screening."
)

_passed = 0
_failed = 0
_warnings = 0


def _ok(label: str, detail: str = ""):
    global _passed
    _passed += 1
    suffix = f"  {YELLOW}{detail}{RESET}" if detail else ""
    print(f"  {GREEN}✓{RESET}  {label}{suffix}")


def _fail(label: str, detail: str = ""):
    global _failed
    _failed += 1
    suffix = f"\n      {RED}{detail}{RESET}" if detail else ""
    print(f"  {RED}✗{RESET}  {label}{suffix}")


def _warn(label: str, detail: str = ""):
    global _warnings
    _warnings += 1
    print(f"  {YELLOW}⚠{RESET}  {label}  {YELLOW}{detail}{RESET}")


def _section(title: str):
    print(f"\n{BOLD}{CYAN}{title}{RESET}")
    print("─" * 60)


def _assert(condition: bool, label: str, detail: str = ""):
    if condition:
        _ok(label, detail)
    else:
        _fail(label, detail)
    return condition


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get(path: str, **kw) -> httpx.Response:
    return httpx.get(f"{BASE}{path}", timeout=15, **kw)


def post(path: str, body: Any = None, **kw) -> httpx.Response:
    return httpx.post(f"{BASE}{path}", json=body, timeout=15, **kw)


# ---------------------------------------------------------------------------
# FAST TESTS — no LLM involved
# ---------------------------------------------------------------------------

def test_health():
    _section("1. Health & reachability")
    try:
        r = get("/health")
        _assert(r.status_code == 200, "GET /health → 200")
    except httpx.ConnectError:
        _fail("Backend reachable at localhost:8000",
              "Connection refused — is the backend running?")
        sys.exit(1)


def test_session_creation():
    _section("2. Session creation (POST /sessions)")

    # Happy path
    r = post("/sessions", {"hypotheses": [TEST_HYPOTHESIS]})
    ok = _assert(r.status_code == 201, "POST /sessions → 201")
    if not ok:
        _fail("(skipping dependent checks)", r.text[:200])
        return None

    body = r.json()
    _assert("session_id" in body, "Response has session_id")
    _assert(body.get("hypothesis_count") == 1, "hypothesis_count == 1")
    _assert(len(body.get("hypothesis_ids", [])) == 1, "One hypothesis_id returned")

    session_id = body["session_id"]
    _ok("session_id captured", session_id[:8] + "…")

    # Batch session
    r2 = post("/sessions", {"hypotheses": [TEST_HYPOTHESIS, TEST_HYPOTHESIS + " (variant)"]})
    _assert(r2.status_code == 201, "Batch POST /sessions (2 hypotheses) → 201")
    _assert(r2.json().get("mode") == "batch", "mode == 'batch'")

    return session_id


def test_input_validation():
    _section("3. Input validation")

    # Empty list
    r = post("/sessions", {"hypotheses": []})
    _assert(r.status_code == 400, "Empty hypotheses list → 400")

    # Whitespace-only strings
    r = post("/sessions", {"hypotheses": ["   ", "\n"]})
    _assert(r.status_code == 400, "Whitespace-only hypotheses → 400")

    # Too many hypotheses (> 10)
    r = post("/sessions", {"hypotheses": ["h"] * 11})
    _assert(r.status_code == 400, "11 hypotheses → 400")

    # Missing body field
    r = post("/sessions", {})
    _assert(r.status_code == 422, "Missing 'hypotheses' field → 422")


def test_session_not_found():
    _section("4. 404 handling")

    fake_id = "00000000-0000-0000-0000-000000000000"

    r = get(f"/sessions/{fake_id}")
    _assert(r.status_code == 404, "GET /sessions/<nonexistent> → 404")

    r = get(f"/pipeline/{fake_id}/results")
    _assert(r.status_code == 404, "GET /pipeline/<nonexistent>/results → 404")

    r = post("/pipeline/run", {"session_id": fake_id})
    _assert(r.status_code == 404, "POST /pipeline/run with nonexistent session → 404")


def test_library():
    _section("5. Library endpoint")
    r = get("/library")
    ok = _assert(r.status_code == 200, "GET /library → 200")
    if ok:
        body = r.json()
        _assert("items" in body, "Response has 'items' key")
        items = body.get("items", [])
        _ok(f"Library contains {len(items)} completed experiment(s)")
        if items:
            first = items[0]
            for key in ("hypothesis_id", "raw_text", "experiment_type"):
                _assert(key in first, f"Library item has '{key}' field")


def test_feedback_validation():
    _section("6. Feedback validation (POST /feedback)")

    fake_plan_id = "00000000-0000-0000-0000-000000000000"

    # Non-existent plan
    r = post("/feedback", {
        "plan_id": fake_plan_id,
        "experiment_type": "biosensor",
        "section": "protocol",
        "original_content": {},
        "correction": "test",
        "rating": 3,
    })
    _assert(r.status_code == 404, "Feedback for nonexistent plan → 404")

    # Invalid section
    r = post("/feedback", {
        "plan_id": fake_plan_id,
        "experiment_type": "biosensor",
        "section": "invalid_section",
        "original_content": {},
        "correction": "test",
        "rating": 3,
    })
    _assert(r.status_code in (400, 404, 422),
            "Feedback with invalid section → 4xx")


def test_recommendations_validation():
    _section("7. Recommendations validation")

    # Empty hypothesis_ids
    r = post("/recommendations/from-library", {
        "hypothesis_ids": [],
        "n_experiments": 3,
    })
    _assert(r.status_code in (409, 422, 400),
            "Empty hypothesis_ids → 4xx")


# ---------------------------------------------------------------------------
# FULL INTEGRATION TEST — runs the real pipeline
# ---------------------------------------------------------------------------

async def _stream_pipeline(session_id: str, timeout: int = 480) -> list[dict]:
    """Subscribe to SSE and collect all events until 'complete' or timeout."""
    events: list[dict] = []
    deadline = time.time() + timeout

    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("GET", f"{BASE}/pipeline/{session_id}/stream") as resp:
            buffer = ""
            async for chunk in resp.aiter_text():
                if time.time() > deadline:
                    _warn("SSE stream", f"Timed out after {timeout}s")
                    break
                buffer += chunk
                while "\n\n" in buffer:
                    event_block, buffer = buffer.split("\n\n", 1)
                    for line in event_block.splitlines():
                        if line.startswith("data:"):
                            raw = line[len("data:"):].strip()
                            try:
                                events.append(json.loads(raw))
                            except json.JSONDecodeError:
                                pass
                if events and events[-1].get("type") in ("session_complete", "complete"):
                    break
                # Also stop on status=complete event
                for e in events[-3:]:
                    if e.get("status") == "complete":
                        return events
    return events


async def test_full_pipeline():
    _section("8. Full pipeline integration test  ⏳ (this is slow)")
    print(f"  {YELLOW}Hypothesis:{RESET} {TEST_HYPOTHESIS[:80]}…\n")

    # 1. Create session
    r = post("/sessions", {"hypotheses": [TEST_HYPOTHESIS]})
    if not _assert(r.status_code == 201, "Create session"):
        return
    session_id = r.json()["session_id"]
    hypothesis_id = r.json()["hypothesis_ids"][0]

    # 2. Trigger pipeline
    r = post("/pipeline/run", {"session_id": session_id})
    if not _assert(r.status_code == 202, "Trigger pipeline → 202"):
        return

    # 3. Stream events
    print(f"  {YELLOW}Streaming SSE events (up to 8 min)…{RESET}")
    t0 = time.time()
    events = await _stream_pipeline(session_id, timeout=480)
    elapsed = time.time() - t0
    _ok(f"Stream finished", f"{elapsed:.0f}s, {len(events)} events received")

    statuses = [e.get("status") for e in events]
    for stage in ("parsing", "qc_running", "qc_done", "planning", "plan_done"):
        _assert(stage in statuses, f"Stage '{stage}' appeared in SSE stream")

    failed_events = [e for e in events if e.get("status") == "failed"]
    _assert(len(failed_events) == 0, "No 'failed' events in stream",
            str(failed_events[0]) if failed_events else "")

    # 4. Poll final results
    r = get(f"/pipeline/{session_id}/results")
    _assert(r.status_code == 200, "GET /pipeline/results → 200")
    results = r.json()
    _assert(results.get("session_status") == "complete", "Session status == complete",
            f"Got: {results.get('session_status')}")

    items = results.get("results", [])
    _assert(len(items) == 1, "One result returned")
    if not items:
        return

    item = items[0]

    # QC
    qc = item.get("qc_result", {})
    _assert("novelty_signal" in qc, "QC result has novelty_signal")
    _assert(isinstance(qc.get("evidence_score"), (int, float)), "QC evidence_score is numeric")
    _assert(isinstance(qc.get("references"), list), "QC references is a list")

    # Plan
    plan = item.get("plan", {})
    _assert(bool(plan), "Plan is present")
    _assert(isinstance(plan.get("protocol"), list) and len(plan["protocol"]) > 0,
            "Plan has protocol steps", f"{len(plan.get('protocol', []))} steps")
    _assert(isinstance(plan.get("materials"), list) and len(plan["materials"]) > 0,
            "Plan has materials")
    budget = plan.get("budget", {})
    _assert("total_estimate" in budget, "Budget has total_estimate",
            budget.get("total_estimate", "missing"))
    _assert(isinstance(plan.get("timeline"), list), "Plan has timeline")

    # Score
    score = item.get("score", {})
    _assert(bool(score), "Score is present")
    for field in ("novelty_score", "evidence_score", "cost_score", "risk_score", "overall_rank"):
        _assert(field in score, f"Score has '{field}'")

    # 5. Feedback submission
    plan_id = plan.get("plan_id")
    if plan_id:
        _section("9. Feedback submission (live plan)")
        fb_body = {
            "plan_id": plan_id,
            "experiment_type": item.get("experiment_type", "biosensor"),
            "section": "protocol",
            "original_content": {"steps": plan["protocol"][:1]},
            "correction": "First step duration should be 30 minutes, not 60 minutes.",
            "rating": 3,
            "comment": "Automated test feedback",
        }
        r = post("/feedback", fb_body)
        _assert(r.status_code == 201, "POST /feedback → 201")
        if r.status_code == 201:
            fb = r.json()
            _assert("id" in fb, "Feedback response has id")

    # 6. Library now contains our result
    _section("10. Library updated after pipeline")
    r = get("/library")
    _assert(r.status_code == 200, "GET /library → 200")
    lib_ids = [i["hypothesis_id"] for i in r.json().get("items", [])]
    _assert(hypothesis_id in lib_ids, "New hypothesis appears in library")

    # 7. Recommendation from library
    _section("11. Library recommendation")
    r = post("/recommendations/from-library", {
        "hypothesis_ids": [hypothesis_id],
        "n_experiments": 1,
    })
    _assert(r.status_code == 200, "POST /recommendations/from-library → 200")
    if r.status_code == 200:
        rec = r.json()
        _assert("selected" in rec, "Recommendation has 'selected'")
        _assert("rationale" in rec, "Recommendation has 'rationale'")
        _assert(len(rec.get("selected", [])) >= 1, "At least one experiment selected")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="AI Scientist API test suite")
    parser.add_argument("--full", action="store_true",
                        help="Also run the full pipeline integration test (slow, uses LLM API)")
    args = parser.parse_args()

    print(f"\n{BOLD}AI Scientist — API Test Suite{RESET}")
    print(f"Target: {CYAN}{BASE}{RESET}")
    print(f"Mode:   {CYAN}{'fast + full integration' if args.full else 'fast only'}{RESET}\n")

    # Fast tests (always run)
    test_health()
    session_id = test_session_creation()
    test_input_validation()
    test_session_not_found()
    test_library()
    test_feedback_validation()
    test_recommendations_validation()

    # Integration test (opt-in)
    if args.full:
        asyncio.run(test_full_pipeline())
    else:
        print(f"\n{YELLOW}ℹ  Full pipeline test skipped. Run with --full to include it.{RESET}")

    # Summary
    total = _passed + _failed
    print(f"\n{'─' * 60}")
    print(f"{BOLD}Results:{RESET}  "
          f"{GREEN}{_passed} passed{RESET}  "
          f"{RED}{_failed} failed{RESET}  "
          f"{YELLOW}{_warnings} warnings{RESET}  "
          f"({total} checks)")
    if _failed:
        print(f"{RED}Some tests failed.{RESET}")
        sys.exit(1)
    else:
        print(f"{GREEN}All tests passed.{RESET}")
        sys.exit(0)


if __name__ == "__main__":
    main()
