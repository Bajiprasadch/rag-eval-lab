def apply_turn(state: dict, user_msg: str) -> dict:
    """Reference state-update logic simulating session filter tracking."""
    new_state = dict(state)
    msg = user_msg.lower()

    # Switching matter resets matter-specific currency
    if "matter b" in msg:
        new_state["matter"] = "Matter B"
        new_state["currency"] = "USD"
    elif "matter a" in msg:
        new_state["matter"] = "Matter A"
        new_state["currency"] = "EUR"

    # Explicit user corrections persist across turns
    if "approved" in msg and "unpaid" in msg:
        new_state["status"] = "approved"
        new_state["paid"] = False
    if "2026" in msg:
        new_state["year"] = 2026
    if "exclude child" in msg:
        new_state["primary_only"] = True

    return new_state


def test_cross_matter_currency_does_not_bleed():
    s = apply_turn({}, "Show total spend for Matter A (EUR) in 2025.")
    assert s["currency"] == "EUR"
    s = apply_turn(s, "Now show total spend for Matter B.")
    assert s["matter"] == "Matter B"
    assert s["currency"] == "USD"


def test_correction_persists_across_followup():
    s = apply_turn({}, "List all invoices for Firm X.")
    s = apply_turn(s, "Actually, only show approved but unpaid invoices for 2026.")
    s = apply_turn(s, "Break that down by matter.")
    assert s["status"] == "approved"
    assert s["paid"] is False
    assert s["year"] == 2026


def test_constraint_survives_long_session():
    s = apply_turn({}, "Always exclude child matter types.")
    for i in range(9):
        s = apply_turn(s, f"Follow-up question {i}")
    assert s["primary_only"] is True