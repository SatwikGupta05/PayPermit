import json

from paypermit.demo import format_transcript, main, run_demo


def test_demo_ok():
    result = run_demo()
    assert result.ok
    assert len(result.steps) == 3
    assert result.summary["scenarios"] == 17
    assert result.summary["settled"] == 14
    assert result.summary["blocked"] == 7
    assert result.summary["receipts"] == 14
    assert result.summary["post_repair_ok"] is True


def test_transcript_mentions_proof_repair_and_counterexample():
    text = format_transcript(run_demo())
    assert "counterexample" in text.lower()
    assert "narrow-mandate" in text
    assert "After the repair" in text


def test_demo_json(capsys):
    code = main(["--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(payload["steps"]) == 3
    assert payload["summary"]["ok"] is True


def test_demo_out_writes_transcript(tmp_path):
    out = tmp_path / "transcript.txt"
    code = main(["--out", str(out)])
    assert code == 0
    text = out.read_text()
    assert "PayPermit scripted demo" in text
    assert "narrow-mandate" in text