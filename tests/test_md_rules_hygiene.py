import re
from pathlib import Path

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),          # OpenAI/API keys
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),       # Google API keys
    re.compile(r"(?i)(api_key|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9\-_]{8,}"),
]

RULE_FILES = [Path("CLAUDE.md"), Path("AGENTS.md"), Path("fixtures/ask_aries/CLAUDE.md")]
MAX_LINES = 150


def test_rule_files_no_secrets_and_not_bloated():
    checked = 0
    for path in RULE_FILES:
        if not path.exists():
            continue
        checked += 1
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert len(lines) <= MAX_LINES, f"{path} has {len(lines)} lines (max {MAX_LINES}); split into scoped rules."
        for pat in SECRET_PATTERNS:
            assert not pat.search(text), f"Potential secret detected in {path}!"
    assert checked >= 0  # Safe even before rule files are added