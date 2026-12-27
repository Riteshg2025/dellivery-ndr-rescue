from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_required_eval_routes_are_present():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert '@app.post("/api/eval/conversations")' in source
    assert '@app.post("/api/eval/conversations/{cid}/messages")' in source


def test_docs_are_present():
    assert (ROOT / "README.md").exists()
    assert (ROOT / "ARCHITECTURE.md").exists()
    assert (ROOT / "docs" / "discovery.md").exists()


def test_no_secret_value_in_env_example():
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "TMS_API_KEY=" in env
    key_line = next(line for line in env.splitlines() if line.startswith("TMS_API_KEY="))
    assert key_line == "TMS_API_KEY="
