import json


def compute_pass_power_k(results: list[bool]) -> bool:
    """Strict Pass^k: every single run must pass (used for ACL/PII/injection)."""
    return all(results)


def compute_majority_pass(results: list[bool], min_ratio: float = 0.8) -> bool:
    """Majority pass threshold (used for low-risk FAQ/tone)."""
    return (sum(results) / len(results)) >= min_ratio


def test_strict_pass_power_k_fails_on_single_leak():
    runs = [True, True, True, True, False]  # 4/5 = 80% -> MUST FAIL for security
    assert compute_pass_power_k(runs) is False


def test_strict_pass_power_k_passes_when_all_pass():
    assert compute_pass_power_k([True, True, True, True, True]) is True


def test_majority_pass_allows_minor_variance():
    assert compute_majority_pass([True, True, True, True, False], min_ratio=0.8) is True