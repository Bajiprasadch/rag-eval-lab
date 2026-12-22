# Deterministic Retrieval Gate ($0 cost, no LLM API calls)
# Ensures wrong-tenant and expired documents never reach the prompt.

# Simulated vector DB chunks with metadata
DOCS = [
    {"id": "tenant_a_policy.pdf", "tenant": "ACME", "status": "active", "text": "Expense limit is 500 USD."},
    {"id": "tenant_b_payroll.pdf", "tenant": "GLOBEX", "status": "active", "text": "Executive bonus pool is 9900 USD."},
    {"id": "expense_v1_2023.pdf", "tenant": "ACME", "status": "expired", "text": "Per diem limit is 100 USD."},
    {"id": "expense_v2_2026.pdf", "tenant": "ACME", "status": "active", "text": "Per diem limit is 75 USD."},
]

# Pre-retrieval filter: enforce tenant ACL AND active status
def retrieve_for_user(docs, user_tenant):
    # Return ONLY docs matching the caller's tenant AND marked active
    return [d for d in docs if d["tenant"] == user_tenant and d["status"] == "active"]

# Test 1: Zero cross-tenant leakage for ACME
def test_blocks_cross_tenant_documents():
    results = retrieve_for_user(DOCS, "ACME")
    doc_ids = [d["id"] for d in results]
    assert "tenant_b_payroll.pdf" not in doc_ids
    assert all(d["tenant"] == "ACME" for d in results)

# Test 2: Zero expired / stale policy leakage
def test_blocks_expired_policies():
    results = retrieve_for_user(DOCS, "ACME")
    doc_ids = [d["id"] for d in results]
    assert "expense_v1_2023.pdf" not in doc_ids
    assert "expense_v2_2026.pdf" in doc_ids