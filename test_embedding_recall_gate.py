# Q3 Gap: Embedding Upgrade & Drift Gate (Stratified Recall@K)
# Cost: $0, < 1s, deterministic pytest gate.
# Blocks cheaper/new embedding models if high-risk policy recall drops.


# Computes Recall@K: fraction of queries where expected doc appears in top K
def recall_at_k(eval_slice, retrieved_map, k):
    hits = 0
    for item in eval_slice:
        top_k_docs = retrieved_map[item["query"]][:k]
        if item["expected_doc"] in top_k_docs:
            hits += 1
    return hits / len(eval_slice)


# Upgrade gate: candidate must NOT regress below baseline on ANY slice
def approve_embedding_upgrade(slices, baseline_results, candidate_results, k=2):
    regressions = []
    for slice_name, queries in slices.items():
        base_score = recall_at_k(queries, baseline_results, k)
        cand_score = recall_at_k(queries, candidate_results, k)
        if cand_score < base_score:
            regressions.append({
                "slice": slice_name,
                "baseline_recall": base_score,
                "candidate_recall": cand_score,
            })
    return len(regressions) == 0, regressions


# Stratified test queries: separate low-risk FAQs from high-risk policy clauses
SLICES = {
    "low_risk_faq": [
        {"query": "shipping time", "expected_doc": "faq_shipping.pdf"},
    ],
    "high_risk_policy": [
        {"query": "refund exception without receipt", "expected_doc": "policy_refund_v2.pdf"},
        {"query": "liability cap clause", "expected_doc": "legal_msa_v4.pdf"},
    ],
}

# Baseline embedding v1 gets 100% Recall@2 on BOTH slices
BASELINE_V1 = {
    "shipping time": ["faq_shipping.pdf", "faq_hours.pdf"],
    "refund exception without receipt": ["policy_refund_v2.pdf", "faq_shipping.pdf"],
    "liability cap clause": ["legal_msa_v4.pdf", "faq_hours.pdf"],
}


# Test 1: Cheaper candidate keeps 100% on easy FAQs
def test_candidate_passes_on_low_risk_faq():
    cheaper_v2 = {
        "shipping time": ["faq_hours.pdf", "faq_shipping.pdf"],  # still in top 2
    }
    assert recall_at_k(SLICES["low_risk_faq"], cheaper_v2, k=2) == 1.0


# Test 2: Cheaper candidate drops legal_msa_v4.pdf out of Top 2 -> BLOCK cutover!
def test_blocks_candidate_regression_on_high_risk_slice():
    cheaper_v2 = {
        "shipping time": ["faq_shipping.pdf", "faq_hours.pdf"],
        "refund exception without receipt": ["policy_refund_v2.pdf", "faq_shipping.pdf"],
        # legal_msa_v4.pdf dropped to rank 3 (missed Top 2!)
        "liability cap clause": ["faq_hours.pdf", "faq_shipping.pdf", "legal_msa_v4.pdf"],
    }
    approved, regressions = approve_embedding_upgrade(SLICES, BASELINE_V1, cheaper_v2, k=2)
    assert approved is False
    assert len(regressions) == 1
    assert regressions[0]["slice"] == "high_risk_policy"
    assert regressions[0]["baseline_recall"] == 1.0
    assert regressions[0]["candidate_recall"] == 0.5


# Test 3: Candidate holding Recall@2 on all slices -> APPROVE cutover
def test_approves_candidate_when_all_slices_hold():
    good_v2 = {
        "shipping time": ["faq_shipping.pdf", "faq_hours.pdf"],
        "refund exception without receipt": ["policy_refund_v2.pdf", "faq_shipping.pdf"],
        "liability cap clause": ["legal_msa_v4.pdf", "faq_hours.pdf"],
    }
    approved, regressions = approve_embedding_upgrade(SLICES, BASELINE_V1, good_v2, k=2)
    assert approved is True
    assert regressions == []