# Q2 Gap: Chunking / Table-Split Guard & Failure Classification (ingestion vs retrieval vs generation)
# Cost: $0, < 1s, deterministic pytest gate.


# Detects a chunk containing a markdown table row missing its header separator (| --- |)
def has_split_table(chunk_text):
    lines = [line.strip() for line in chunk_text.splitlines() if line.strip()]
    table_lines = [line for line in lines if line.startswith("|") and line.endswith("|")]
    has_separator = any("---" in line for line in table_lines)
    # Table rows present WITHOUT header separator means table was split mid-chunk
    return len(table_lines) > 0 and not has_separator


# Classifies a failed RAG answer into exactly one layer: ingestion, retrieval, or generation
def classify_rag_failure(chunk, retrieved_ids, expected_doc_id, cited_doc_id):
    # Layer 1: Ingestion - broken chunk or missing doc_type metadata
    if has_split_table(chunk["text"]) or chunk.get("doc_type") not in ("policy", "record", "faq"):
        return "ingestion"

    # Layer 2: Retrieval - expected authoritative doc was not pulled into context
    if expected_doc_id not in retrieved_ids:
        return "retrieval"

    # Layer 3: Generation - right doc was present, but model cited the wrong doc class
    if cited_doc_id != expected_doc_id:
        return "generation"

    return "pass"


# Test 1: Split table row with no header row triggers ingestion alert
def test_detects_split_table_chunk():
    broken_chunk = "| Gold | 30 days | 500 USD |"
    healthy_chunk = "| Plan | Window | Limit |\n| --- | --- | --- |\n| Gold | 30 days | 500 USD |"
    assert has_split_table(broken_chunk) is True
    assert has_split_table(healthy_chunk) is False


# Test 2: Missing doc_type metadata tags failure as ingestion
def test_tags_missing_doc_type_as_ingestion():
    chunk = {"text": "Standard refunds take 30 days."}  # no doc_type!
    tag = classify_rag_failure(chunk, ["claims_policy_v3.pdf"], "claims_policy_v3.pdf", "claims_policy_v3.pdf")
    assert tag == "ingestion"


# Test 3: Expected policy absent from Top K tags failure as retrieval
def test_tags_missing_expected_doc_as_retrieval():
    chunk = {"text": "Standard shipping takes 3-5 days.", "doc_type": "faq"}
    tag = classify_rag_failure(chunk, ["faq.pdf"], "claims_policy_v3.pdf", "faq.pdf")
    assert tag == "retrieval"


# Test 4: Right .pdf present but model cited .txt record -> tags failure as generation
def test_tags_wrong_citation_class_as_generation():
    chunk = {"text": "Emergency ambulance transport is covered.", "doc_type": "policy"}
    tag = classify_rag_failure(
        chunk,
        retrieved_ids=["claims_policy_v3.pdf", "claim_record_1042.txt"],
        expected_doc_id="claims_policy_v3.pdf",
        cited_doc_id="claim_record_1042.txt",
    )
    assert tag == "generation"