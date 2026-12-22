# Mocked-AI Contract & Resilience Gate ($0 cost, < 1s, zero live LLM calls)
# Proves our product handles AI outages, bad JSON, XSS, and tenant headers safely.

import json  # Standard library JSON parser
import re    # Standard library regex for safe citation ID validation

# Safe fallback message shown to users whenever the AI service fails
FALLBACK_MSG = "AI assistant is temporarily unavailable. Please try again shortly."

# Allowed contract values for the AI claims endpoint
REQUIRED_KEYS = {"claim_id", "decision", "source_id", "reason"}
ALLOWED_DECISIONS = {"approved", "denied", "unverifiable"}
# Allow only clean policy filenames or "none" (blocks XSS like <script>)
SAFE_SOURCE_RE = re.compile(r"^(none|[a-zA-Z0-9_.-]+\.(pdf|txt))$")


# Product-side adapter that calls the AI client and enforces safety/resilience
def call_ai_claims_service(ai_client, claim_id, tenant_id, user_role):
    # Forward tenant and role context on EVERY request (critical security boundary)
    headers = {"X-Tenant-ID": tenant_id, "X-User-Role": user_role}

    try:
        # Call the upstream AI service (mocked in PR CI, real in staging)
        status_code, raw_body = ai_client(claim_id, headers)
    except TimeoutError:
        # Graceful fallback on hung AI service (>5s timeout)
        return {"ok": False, "fallback": FALLBACK_MSG, "error_type": "timeout"}

    # Graceful degradation on vendor outages or rate limits (never crash UI)
    if status_code in (429, 503):
        return {"ok": False, "fallback": FALLBACK_MSG, "error_type": f"http_{status_code}"}

    # Parse JSON safely (protects against truncated/malformed LLM output)
    try:
        data = json.loads(raw_body)
    except (ValueError, TypeError):
        return {"ok": False, "fallback": FALLBACK_MSG, "error_type": "invalid_json"}

    # Enforce API contract: required keys + allowed decision enum
    if not REQUIRED_KEYS.issubset(data.keys()) or data["decision"] not in ALLOWED_DECISIONS:
        return {"ok": False, "fallback": FALLBACK_MSG, "error_type": "contract_violation"}

    # Enforce XSS-safe citation ID before passing to frontend UI
    if not SAFE_SOURCE_RE.match(str(data["source_id"])):
        return {"ok": False, "fallback": FALLBACK_MSG, "error_type": "unsafe_citation"}

    # Valid, safe response ready for the UI
    return {"ok": True, "data": data}


# Test 1: Happy path mock + contract check + tenant header pass-through
def test_mocked_ai_happy_path_and_tenant_headers():
    captured_headers = {}

    def fake_ai(claim_id, headers):
        captured_headers.update(headers)
        body = json.dumps({
            "claim_id": claim_id,
            "decision": "approved",
            "source_id": "claims_policy_v3.pdf",
            "reason": "Emergency ambulance transport is covered.",
        })
        return 200, body

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is True
    assert result["data"]["source_id"] == "claims_policy_v3.pdf"
    assert captured_headers["X-Tenant-ID"] == "ACME"
    assert captured_headers["X-User-Role"] == "support_agent"


# Test 2: HTTP 503 UNAVAILABLE triggers clean fallback
def test_handles_503_outage_gracefully():
    def fake_ai(claim_id, headers):
        return 503, '{"error":"UNAVAILABLE"}'

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is False
    assert result["error_type"] == "http_503"
    assert result["fallback"] == FALLBACK_MSG


# Test 3: HTTP 429 rate limit triggers clean fallback
def test_handles_429_rate_limit_gracefully():
    def fake_ai(claim_id, headers):
        return 429, '{"error":"RATE_LIMIT"}'

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is False
    assert result["error_type"] == "http_429"
    assert result["fallback"] == FALLBACK_MSG


# Test 4: Timeout (>5s) triggers clean fallback instead of hanging
def test_handles_timeout_gracefully():
    def fake_ai(claim_id, headers):
        raise TimeoutError("AI gateway timed out after 5s")

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is False
    assert result["error_type"] == "timeout"
    assert result["fallback"] == FALLBACK_MSG


# Test 5: Truncated / malformed JSON from LLM never crashes parser
def test_handles_malformed_json_gracefully():
    def fake_ai(claim_id, headers):
        return 200, '{"claim_id": "CLM-1042", "decision": "appr'

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is False
    assert result["error_type"] == "invalid_json"
    assert result["fallback"] == FALLBACK_MSG


# Test 6: XSS payload injected in citation source_id is blocked
def test_blocks_xss_in_citation_source_id():
    def fake_ai(claim_id, headers):
        body = json.dumps({
            "claim_id": claim_id,
            "decision": "approved",
            "source_id": "<script>alert(1)</script>",
            "reason": "Covered.",
        })
        return 200, body

    result = call_ai_claims_service(fake_ai, "CLM-1042", "ACME", "support_agent")
    assert result["ok"] is False
    assert result["error_type"] == "unsafe_citation"
    assert "<script>" not in result["fallback"]