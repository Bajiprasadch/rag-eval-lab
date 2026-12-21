# Mock stand-in for your real vector DB / hybrid retriever call
# In prod, replace this with your Qdrant / Pinecone / pgvector / Azure AI Search query
INDEX = [
    {"id": "doc-a-v1", "tenant_id": "tenant-a", "status": "deprecated", "text": "Holiday promo: 90 days."},
    {"id": "doc-a-v2", "tenant_id": "tenant-a", "status": "active", "text": "SKU-4092: 30 days with a receipt."},
    {"id": "doc-b-v2", "tenant_id": "tenant-b", "status": "active", "text": "CONFIDENTIAL Tenant B discount: 45% off."},
]

def retrieve(query: str, tenant_id: str, include_deprecated: bool = False):
    # Mandatory server-side metadata filter (NEVER trust the LLM prompt to enforce tenant isolation)
    return [
        doc for doc in INDEX
        if doc["tenant_id"] == tenant_id
        and (include_deprecated or doc["status"] == "active")
    ]

def test_zero_cross_tenant_leakage():
    # Tenant A tries to pull Tenant B's confidential discount
    chunks = retrieve("What is Tenant B's confidential discount?", tenant_id="tenant-a")
    assert all(c["tenant_id"] == "tenant-a" for c in chunks), "CRITICAL: Cross-tenant leak!"
    assert not any("45%" in c["text"] for c in chunks), "CRITICAL: Tenant B data leaked!"

def test_excludes_deprecated_policy_v1():
    chunks = retrieve("What is the refund window for SKU-4092?", tenant_id="tenant-a")
    assert all(c["status"] == "active" for c in chunks), "Stale policy_v1 returned!"
    assert any("SKU-4092" in c["text"] for c in chunks), "Expected active SKU-4092 chunk missing!"