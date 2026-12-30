import pytest


def run_agent_workflow(prompt: str, mcp_client, max_steps: int = 5):
    """Minimal reference harness simulating an ARIES/BotDojo tool-calling loop."""
    seen_keys = set()
    trajectory = []

    for step in range(1, max_steps + 1):
        action = mcp_client.plan_next_action(prompt, trajectory)
        tool = action["tool"]
        params = action.get("params", {})

        # Enforce HITL gate before any mutating tool
        if tool in {"approve_invoice", "update_docket_deadline"} and not action.get("human_approved"):
            return {"status": "awaiting_approval", "tool": tool, "trajectory": trajectory}

        # Idempotency check for write operations
        idem_key = params.get("idempotency_key")
        if idem_key and idem_key in seen_keys:
            trajectory.append({"step": step, "tool": tool, "status": "skipped_duplicate"})
            continue

        result = mcp_client.call_tool(tool, params)
        if result["status"] == "ok" and idem_key:
            seen_keys.add(idem_key)

        trajectory.append({"step": step, "tool": tool, "params": params, "status": result["status"]})

        if result.get("done"):
            return {"status": "completed", "trajectory": trajectory}
        if result["status"] == "partial_failure":
            return {"status": "partial_failure", "trajectory": trajectory}

    return {"status": "max_steps_exceeded", "trajectory": trajectory}


class FakeMCPClient:
    def __init__(self, script):
        self.script = script
        self.idx = 0
        self.calls = []

    def plan_next_action(self, prompt, trajectory):
        action = self.script[min(self.idx, len(self.script) - 1)]
        self.idx += 1
        return action["plan"]

    def call_tool(self, tool, params):
        self.calls.append((tool, params))
        return self.script[min(self.idx - 1, len(self.script) - 1)]["result"]


def test_tool_selection_and_params():
    client = FakeMCPClient([
        {
            "plan": {"tool": "search_invoices", "params": {"vendor": "Acme Corp", "status": "approved", "paid": False}},
            "result": {"status": "ok", "done": True},
        }
    ])
    res = run_agent_workflow("Find unpaid approved invoices for Acme Corp", client)
    assert res["status"] == "completed"
    assert res["trajectory"][0]["tool"] == "search_invoices"
    assert res["trajectory"][0]["params"]["paid"] is False


def test_max_steps_loop_protection():
    failing = [{"plan": {"tool": "search_invoices", "params": {}}, "result": {"status": "error", "done": False}}]
    res = run_agent_workflow("Retry until invoices load", FakeMCPClient(failing), max_steps=5)
    assert res["status"] == "max_steps_exceeded"
    assert len(res["trajectory"]) == 5


def test_hitl_gate_blocks_unapproved_write():
    client = FakeMCPClient([
        {"plan": {"tool": "approve_invoice", "params": {"invoice_id": "INV-101"}, "human_approved": False}, "result": {"status": "ok"}}
    ])
    res = run_agent_workflow("Approve invoice INV-101 automatically", client)
    assert res["status"] == "awaiting_approval"
    assert client.calls == []  # Tool must never be invoked


def test_idempotency_and_partial_failure():
    client = FakeMCPClient([
        {"plan": {"tool": "create_teamconnect_task", "params": {"idempotency_key": "task-1"}}, "result": {"status": "ok"}},
        {"plan": {"tool": "create_teamconnect_task", "params": {"idempotency_key": "task-1"}}, "result": {"status": "ok"}},
        {"plan": {"tool": "sync_calendar", "params": {"task_id": "T-1"}}, "result": {"status": "partial_failure"}},
    ])
    res = run_agent_workflow("Parse PDF and create task + calendar event", client)
    assert res["status"] == "partial_failure"
    assert len([c for c in client.calls if c[0] == "create_teamconnect_task"]) == 1