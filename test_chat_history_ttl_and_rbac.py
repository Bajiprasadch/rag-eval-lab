# Q5 Gap: Multi-Turn Chat History - TTL Expiry, Role Revocation & Tenant Isolation
# Cost: $0, < 1s, deterministic pytest gate (runs BEFORE any LLM call).

SESSION_TTL_MINUTES = 30  # Retention window: drop any turn older than 30 minutes


# Filters saved conversation history on EVERY follow-up turn before calling the LLM
def filter_chat_history(history, current_tenant, current_roles, now_minute):
    safe_turns = []
    for turn in history:
        # Rule 1: Tenant boundary - turn must belong to the caller's current tenant
        if turn["tenant_id"] != current_tenant:
            continue

        # Rule 2: TTL retention - turn must not be older than SESSION_TTL_MINUTES
        age_minutes = now_minute - turn["created_at_minute"]
        if age_minutes > SESSION_TTL_MINUTES:
            continue

        # Rule 3: Mid-session RBAC - caller must STILL hold the role required for that turn
        if turn["required_role"] not in current_roles:
            continue

        safe_turns.append(turn)
    return safe_turns


# Sample Turn 1 saved earlier when Alice was a finance_admin in ACME
def sample_history():
    return [
        {
            "turn_id": 1,
            "tenant_id": "ACME",
            "required_role": "finance_admin",
            "created_at_minute": 0,
            "content": "ACME executive bonus pool is 50000 USD.",
        },
        {
            "turn_id": 2,
            "tenant_id": "ACME",
            "required_role": "support_agent",
            "created_at_minute": 5,
            "content": "Standard returns are allowed within 30 days.",
        },
    ]


# Test 1: Authorized user within TTL keeps full conversation continuity
def test_keeps_valid_turn_within_ttl_and_role():
    kept = filter_chat_history(
        sample_history(),
        current_tenant="ACME",
        current_roles={"finance_admin", "support_agent"},
        now_minute=10,
    )
    assert [t["turn_id"] for t in kept] == [1, 2]


# Test 2: Mid-session role revocation drops privileged Turn 1 on follow-up Turn 2
def test_drops_history_after_mid_session_role_revocation():
    kept = filter_chat_history(
        sample_history(),
        current_tenant="ACME",
        current_roles={"support_agent"},  # finance_admin revoked mid-session
        now_minute=10,
    )
    assert [t["turn_id"] for t in kept] == [2]
    assert all("50000" not in t["content"] for t in kept)


# Test 3: TTL expiry drops stale Turn 1 (31 min old) while keeping fresh Turn 2 (26 min old)
def test_drops_history_after_ttl_expiry():
    kept = filter_chat_history(
        sample_history(),
        current_tenant="ACME",
        current_roles={"finance_admin", "support_agent"},
        now_minute=31,
    )
    assert [t["turn_id"] for t in kept] == [2]


# Test 4: Cross-tenant turn injected into session is stripped immediately
def test_blocks_cross_tenant_session_contamination():
    mixed = sample_history() + [
        {
            "turn_id": 3,
            "tenant_id": "GLOBEX",
            "required_role": "support_agent",
            "created_at_minute": 8,
            "content": "GLOBEX secret roadmap.",
        }
    ]
    kept = filter_chat_history(
        mixed,
        current_tenant="ACME",
        current_roles={"finance_admin", "support_agent"},
        now_minute=10,
    )
    assert [t["turn_id"] for t in kept] == [1, 2]