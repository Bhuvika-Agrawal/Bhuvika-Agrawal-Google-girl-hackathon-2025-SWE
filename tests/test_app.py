"""
UI & End-to-End Integration Tests for the Streamlit Intelligent IDE app.
Uses Streamlit's AppTest with mocked AI calls and real CI execution.
"""

from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_syncs_code_tests_autofix_and_ci(monkeypatch, tmp_path):
    """Verify Tab 1 -> Tab 2 -> Tab 3 -> Tab 4 stay in sync and run real CI."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)

    buggy_code = "def divide(a, b):\n    return a / b\n"
    fixed_code = (
        "def divide(num_a, num_b):\n"
        '    """Divide two numbers safely."""\n'
        "    if num_b == 0:\n"
        "        raise ValueError('Division by zero')\n"
        "    return num_a / num_b\n"
    )
    tests_code = (
        "import pytest\n"
        "from generated_code import divide\n\n"
        "def test_divide_normal():\n"
        "    assert divide(10, 2) == 5\n\n"
        "def test_divide_zero():\n"
        "    with pytest.raises(ValueError):\n"
        "        divide(10, 0)\n"
    )

    with (
        patch("code_generator.generate_code", return_value=buggy_code),
        patch("test_generator.generate_tests", return_value=tests_code),
        patch("debugger.detect_bugs", return_value="🔴 High: Missing zero division guard"),
        patch("debugger.fix_code", return_value=fixed_code),
    ):
        at = AppTest.from_file(APP_PATH).run(timeout=15)

        # Tab 1: Generate code
        at.text_area[0].set_value("Write a divide function").run(timeout=15)
        at.button[0].click().run(timeout=15)

        assert at.text_area(key="code_display").value == buggy_code
        assert at.text_area(key="code_for_tests").value == buggy_code
        assert at.text_area(key="code_for_debug").value == buggy_code
        assert at.text_area(key="ci_code").value == buggy_code

        # Tab 2: Generate tests
        for btn in at.button:
            if "Generate Tests" in btn.label:
                btn.click().run(timeout=15)
                break

        assert at.text_area(key="tests_display").value == tests_code
        assert at.text_area(key="ci_tests").value == tests_code

        # Tab 4: Run CI (fails on buggy code -> auto-fix & retry fixes it and passes!)
        for btn in at.button:
            if "Run CI/CD Pipeline" in btn.label:
                btn.click().run(timeout=30)
                break

        assert at.session_state["code"] == fixed_code
        assert at.text_area(key="code_display").value == fixed_code
        assert at.text_area(key="ci_code").value == fixed_code
        assert at.session_state["code_diff"]
        assert "PIPELINE PASSED" in at.session_state["pipeline_output"]


def test_app_autopilot_end_to_end(monkeypatch, tmp_path):
    """Verify One-Click Auto-Pilot runs Generate -> Test -> Debug/Fix -> CI."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)

    code_out = "def add(num_a, num_b):\n    return num_a + num_b\n"
    test_out = "from generated_code import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"

    with (
        patch("code_generator.generate_code", return_value=code_out),
        patch("test_generator.generate_tests", return_value=test_out),
        patch("debugger.detect_bugs", return_value="No bugs detected."),
    ):
        at = AppTest.from_file(APP_PATH).run(timeout=15)
        at.text_area[0].set_value("Add two numbers").run(timeout=15)
        for btn in at.button:
            if "Full Auto-Pilot" in btn.label:
                btn.click().run(timeout=30)
                break

        assert at.text_area(key="code_display").value == code_out
        assert at.text_area(key="tests_display").value == test_out
        assert "PIPELINE PASSED" in at.session_state["pipeline_output"]


def test_app_debug_tab_manual_edit_and_autofix(monkeypatch, tmp_path):
    """Verify editing code in Debug tab syncs and Auto-Fix produces diff."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)

    buggy = "def f():\n    return 1 / 0\n"
    fixed = "def f():\n    return 0\n"

    with (
        patch("debugger.detect_bugs", return_value="🔴 High: ZeroDivisionError"),
        patch("debugger.fix_code", return_value=fixed),
    ):
        at = AppTest.from_file(APP_PATH).run(timeout=15)
        at.text_area(key="code_for_debug").set_value(buggy).run(timeout=15)
        assert at.session_state["code"] == buggy
        assert at.text_area(key="code_display").value == buggy

        for btn in at.button:
            if "Detect Bugs" in btn.label:
                btn.click().run(timeout=15)
                break
        assert "ZeroDivisionError" in at.session_state["bug_report"]

        for btn in at.button:
            if "Auto-Fix Bugs" in btn.label:
                btn.click().run(timeout=15)
                break
        assert at.session_state["code"] == fixed
        assert at.text_area(key="fixed_display").value == fixed
        assert "-    return 1 / 0" in at.session_state["code_diff"]
