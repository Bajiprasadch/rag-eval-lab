# Q1 Gap: Publishes an InfoSec & Quality Scorecard to GitHub Step Summary
import json
import os

summary_path = os.environ["GITHUB_STEP_SUMMARY"]
results_path = "rag-eval-results.json"

lines = [
    "## RAG PR Gate - InfoSec & Quality Scorecard",
    "",
    "| Metric | Value |",
    "| --- | --- |",
]

if os.path.exists(results_path):
    with open(results_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    stats = data.get("results", {}).get("stats", {})
    passed = stats.get("successes", 0)
    failed = stats.get("failures", 0)
    errors = stats.get("errors", 0)
    tokens = stats.get("tokenUsage", {}).get("total", 0)

    if failed > 0:
        verdict = "BLOCK - Real assertion/policy regression"
    elif errors > 0:
        verdict = "WARN - Transient provider error (503/429), 0 assertion failures"
    else:
        verdict = "PASS - All checks green"

    lines.append(f"| Verdict | **{verdict}** |")
    lines.append(f"| Passed | {passed} |")
    lines.append(f"| Assertion Failures | {failed} |")
    lines.append(f"| Provider Errors (Infra) | {errors} |")
    lines.append(f"| Total Tokens | {tokens} |")
else:
    lines.append("| Status | No rag-eval-results.json found |")

with open(summary_path, "a", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")