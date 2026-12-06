from chicago_income_moe.cli import main


def test_demo(capsys) -> None:  # type: ignore[no-untyped-def]
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "MODEL area A" in out and "MODEL area B" in out
