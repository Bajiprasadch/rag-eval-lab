# Q4 Gap: Top-k Token Budget Sweep & Clean Attempt vs. Retry-Sleep Timing
# Cost: $0, < 1s, deterministic pytest gate.


# Picks the smallest top-k meeting BOTH min_recall AND max_tokens ceiling
def select_optimal_topk(sweep_results, min_recall=1.0, max_tokens=1500):
    candidates = [
        r for r in sweep_results
        if r["recall"] >= min_recall and r["avg_tokens"] <= max_tokens
    ]
    if not candidates:
        return None
    # Return the cheapest / smallest k that satisfies both guardrails
    return min(candidates, key=lambda r: r["k"])


# Separates pure model latency from retry/backoff sleep (fixes LlmEvalTest bug)
def evaluate_latency(attempt_ms_list, retry_sleep_ms_list, sla_ms=7000):
    pure_model_ms = sum(attempt_ms_list)
    total_sleep_ms = sum(retry_sleep_ms_list)
    wall_clock_ms = pure_model_ms + total_sleep_ms
    return {
        "pure_model_ms": pure_model_ms,
        "retry_sleep_ms": total_sleep_ms,
        "wall_clock_ms": wall_clock_ms,
        "model_within_sla": pure_model_ms <= sla_ms,
        "rate_limited": total_sleep_ms > 0,
    }


# Test 1: Chooses k=3 (100% recall, 1100 tokens) instead of expensive k=5 (1850 tokens)
def test_selects_smallest_topk_within_token_budget():
    sweep = [
        {"k": 1, "recall": 0.50, "avg_tokens": 400},
        {"k": 2, "recall": 0.80, "avg_tokens": 750},
        {"k": 3, "recall": 1.00, "avg_tokens": 1100},  # Sweet spot!
        {"k": 5, "recall": 1.00, "avg_tokens": 1850},  # Over 1500-token FinOps cap
    ]
    best = select_optimal_topk(sweep, min_recall=1.0, max_tokens=1500)
    assert best is not None
    assert best["k"] == 3
    assert best["avg_tokens"] == 1100


# Test 2: Blocks release if only an over-budget top-k hits target recall
def test_blocks_topk_that_blows_token_budget():
    sweep = [
        {"k": 3, "recall": 0.75, "avg_tokens": 1100},
        {"k": 10, "recall": 1.00, "avg_tokens": 3600},  # Too expensive!
    ]
    assert select_optimal_topk(sweep, min_recall=1.0, max_tokens=1500) is None


# Test 3: Separates 15s HTTP 429 sleep from actual ~6.6s model latency
def test_separates_attempt_latency_from_retry_sleep():
    metrics = evaluate_latency(
        attempt_ms_list=[6603],
        retry_sleep_ms_list=[15000],
        sla_ms=7000,
    )
    assert metrics["wall_clock_ms"] == 21603
    assert metrics["pure_model_ms"] == 6603
    assert metrics["retry_sleep_ms"] == 15000
    assert metrics["model_within_sla"] is True
    assert metrics["rate_limited"] is True