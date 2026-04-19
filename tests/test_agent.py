from types import SimpleNamespace

import src.agent as agent


def test_run_agent_without_groq_key_returns_local_fallback(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(agent, "agent_executor", None)

    result = agent.run_agent("Donne les KPI de Pompe_01")

    assert "Aucune cle GROQ_API_KEY detectee" in result


def test_run_agent_with_groq_key_uses_executor(monkeypatch):
    class FakeExecutor:
        def invoke(self, payload):
            assert len(payload["messages"]) == 1
            assert payload["messages"][0].content == "Donne les KPI de Pompe_01"
            return {"messages": [SimpleNamespace(content="Analyse terminee.")]}

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(agent, "agent_executor", FakeExecutor())

    result = agent.run_agent("Donne les KPI de Pompe_01")

    assert result == "Analyse terminee."