"""
Tests for Code Generator, Test Generator, Debugger, and LLM Utilities.
These use mocked OpenAI calls so no API key is needed.
"""

from unittest.mock import MagicMock, patch
import pytest

from code_generator import generate_code
from debugger import detect_bugs, fix_code, generate_diff, run_static_checks
from llm_utils import strip_markdown_fences
from test_generator import generate_tests


def _mock_openai_response(content: str | None):
    """Helper to create a mock OpenAI API response."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = content
    return mock_response


# ── Markdown Fence Stripping Tests ───────────────────

def test_strip_markdown_fences_with_prose():
    """Test extracting code when surrounded by prose and fences."""
    raw = "Here is your code:\n```python\ndef add(a, b):\n    return a + b\n```\nHope this helps!"
    assert strip_markdown_fences(raw) == "def add(a, b):\n    return a + b"


def test_strip_markdown_fences_none():
    """Test None input returns empty string."""
    assert strip_markdown_fences(None) == ""


# ── Code Generator Tests ─────────────────────────────

@patch("code_generator.get_client")
def test_generate_code_returns_code(mock_get_client):
    """Test that generate_code returns the AI response."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "def add(a, b):\n    return a + b"
    )
    mock_get_client.return_value = mock_client

    result = generate_code("add two numbers")
    assert "def add" in result
    assert "return" in result


@patch("code_generator.get_client")
def test_generate_code_strips_markdown(mock_get_client):
    """Test that markdown fences are stripped from response."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "```python\ndef hello():\n    print('hi')\n```"
    )
    mock_get_client.return_value = mock_client

    result = generate_code("say hello")
    assert "```" not in result
    assert "def hello" in result


def test_generate_code_empty_prompt_raises():
    """Test that empty prompt raises ValueError."""
    with pytest.raises(ValueError):
        generate_code("   ")


# ── Test Generator Tests ─────────────────────────────

@patch("test_generator.get_client")
def test_generate_tests_returns_tests(mock_get_client):
    """Test that generate_tests returns test code."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "def test_add():\n    assert add(1, 2) == 3"
    )
    mock_get_client.return_value = mock_client

    result = generate_tests("def add(a, b): return a + b")
    assert "test_add" in result
    assert "assert" in result


@patch("test_generator.get_client")
def test_generate_tests_uses_language_and_module(mock_get_client):
    """Test that generate_tests targets the selected language and module_name."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "const assert = require('node:assert/strict');"
    )
    mock_get_client.return_value = mock_client

    generate_tests("function add(a, b) { return a + b; }", language="JavaScript", module_name="generated_code")
    system_prompt = mock_client.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    assert "JavaScript" in system_prompt
    assert "node:test" in system_prompt
    assert "generated_code" in system_prompt


# ── Debugger Tests ───────────────────────────────────

def test_run_static_checks_catches_syntax_and_mutable_default():
    """Test local AST static analysis catches syntax errors and mutable defaults."""
    syntax_issues = run_static_checks("def foo(:\n    pass")
    assert any("SyntaxError" in item for item in syntax_issues)

    mutable_issues = run_static_checks("def append_item(val, items=[]):\n    items.append(val)\n    return items\n")
    assert any("Mutable default" in item for item in mutable_issues)


@patch("debugger.get_client")
def test_detect_bugs_returns_report_with_error_context(mock_get_client):
    """Test that detect_bugs passes CI/runtime error context to OpenAI."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "🔴 High: Division by zero possible on line 1"
    )
    mock_get_client.return_value = mock_client

    result = detect_bugs("def div(a, b): return a / b", error_context="ZeroDivisionError")
    assert "Division by zero" in result
    user_msg = mock_client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
    assert "ZeroDivisionError" in user_msg


@patch("debugger.get_client")
def test_fix_code_returns_fixed(mock_get_client):
    """Test that fix_code returns corrected code."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_openai_response(
        "```python\ndef div(a, b):\n    if b == 0:\n        raise ValueError('Cannot divide by zero')\n    return a / b\n```"
    )
    mock_get_client.return_value = mock_client

    result = fix_code(
        "def div(a, b): return a / b",
        "Division by zero possible",
    )
    assert "```" not in result
    assert "ValueError" in result


def test_generate_diff():
    """Test unified diff generation between original and fixed code."""
    diff = generate_diff("def f():\n    return 1\n", "def f():\n    return 2\n")
    assert "-    return 1" in diff
    assert "+    return 2" in diff
