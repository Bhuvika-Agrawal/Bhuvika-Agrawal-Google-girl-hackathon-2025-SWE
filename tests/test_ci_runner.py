"""
Tests for the CI Runner module.
These tests verify build checks, linting, test execution, and pipeline logic
WITHOUT needing an OpenAI API key.
"""

import os
import shutil
import pytest
from ci_runner import (
    get_language_filenames,
    run_build_check,
    run_linter,
    run_pipeline,
    run_tests,
    save_file,
)


# ── save_file & filename helpers ─────────────────────

def test_save_file_success(tmp_path):
    """Test that save_file writes content correctly."""
    filepath = str(tmp_path / "test_output.py")
    result = save_file("print('hello')", filepath)
    assert "✅" in result
    assert os.path.exists(filepath)
    with open(filepath, encoding="utf-8") as f:
        assert f.read() == "print('hello')"


def test_save_file_creates_nested_directories(tmp_path):
    """Test that save_file creates missing parent directories."""
    filepath = str(tmp_path / "nested" / "dir" / "code.py")
    result = save_file("x = 42", filepath)
    assert "✅" in result
    with open(filepath, encoding="utf-8") as f:
        assert "42" in f.read()


def test_get_language_filenames():
    """Test default file paths per language."""
    assert get_language_filenames("Python")[0].endswith(".py")
    assert get_language_filenames("JavaScript")[0].endswith(".js")
    assert get_language_filenames("Java")[0].endswith(".java")
    assert get_language_filenames("C++")[0].endswith(".cpp")


# ── run_build_check tests ────────────────────────────

def test_run_build_check_valid_python(tmp_path):
    """Test build check succeeds on valid Python syntax."""
    filepath = str(tmp_path / "valid.py")
    save_file("def add(a: int, b: int) -> int:\n    return a + b\n", filepath)
    result = run_build_check(filepath, language="Python")
    assert result["passed"] is True


def test_run_build_check_syntax_error_python(tmp_path):
    """Test build check fails on Python syntax errors."""
    filepath = str(tmp_path / "broken.py")
    save_file("def add(a, b)\n    return a + b\n", filepath)
    result = run_build_check(filepath, language="Python")
    assert result["passed"] is False


# ── run_linter tests ─────────────────────────────────

def test_run_linter_clean_code(tmp_path):
    """Test linter passes on clean Python code."""
    filepath = str(tmp_path / "clean.py")
    save_file(
        '"""Module."""\n\n\ndef add(num_a, num_b):\n'
        '    """Add two numbers."""\n    return num_a + num_b\n',
        filepath,
    )
    result = run_linter(filepath)
    assert isinstance(result, dict)
    assert result["passed"] is True
    assert "output" in result


def test_run_linter_fails_on_syntax_error(tmp_path):
    """Test linter fails when code has syntax or fatal errors."""
    filepath = str(tmp_path / "bad_syntax.py")
    save_file("def broken(:\n    pass\n", filepath)
    result = run_linter(filepath)
    assert result["passed"] is False


def test_run_linter_missing_file():
    """Test linter with non-existent file."""
    result = run_linter("nonexistent_file.py")
    assert result["passed"] is False
    assert "not found" in result["output"]


# ── run_tests tests ──────────────────────────────────

def test_run_tests_passing(tmp_path):
    """Test running a passing test file in a temp directory."""
    filepath = str(tmp_path / "test_sample.py")
    save_file("def test_pass():\n    assert 1 + 1 == 2\n", filepath)
    result = run_tests(filepath)
    assert result["passed"] is True
    assert "passed" in result["output"]


def test_run_tests_imports_sibling_module(tmp_path):
    """Test that generated_tests.py can import from sibling generated_code.py."""
    code_path = str(tmp_path / "generated_code.py")
    test_path = str(tmp_path / "generated_tests.py")
    save_file("def multiply(a, b):\n    return a * b\n", code_path)
    save_file(
        "from generated_code import multiply\n\n"
        "def test_multiply():\n    assert multiply(3, 4) == 12\n",
        test_path,
    )
    result = run_tests(test_path)
    assert result["passed"] is True


def test_run_tests_failing(tmp_path):
    """Test running a failing test file."""
    filepath = str(tmp_path / "test_fail.py")
    save_file("def test_fail():\n    assert 1 == 2\n", filepath)
    result = run_tests(filepath)
    assert result["passed"] is False


def test_run_tests_missing_file():
    """Test running tests on non-existent file."""
    result = run_tests("nonexistent_test.py")
    assert result["passed"] is False


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js not installed")
def test_pipeline_javascript_passing(tmp_path):
    """Test full CI pipeline for JavaScript when Node.js is available."""
    code_path = str(tmp_path / "generated_code.js")
    test_path = str(tmp_path / "generated_tests.js")
    save_file("function add(a, b) { return a + b; }\nmodule.exports = { add };\n", code_path)
    save_file(
        "const test = require('node:test');\n"
        "const assert = require('node:assert/strict');\n"
        "const { add } = require('./generated_code');\n"
        "test('add works', () => { assert.equal(add(2, 3), 5); });\n",
        test_path,
    )
    report = run_pipeline(code_path, test_path, language="JavaScript")
    assert "PIPELINE PASSED" in report


# ── run_pipeline tests ───────────────────────────────

def test_pipeline_passing(tmp_path):
    """Test full pipeline with valid code and passing tests."""
    code_path = str(tmp_path / "generated_code.py")
    test_path = str(tmp_path / "generated_tests.py")

    save_file("def add(num_a, num_b):\n    return num_a + num_b\n", code_path)
    save_file(
        "from generated_code import add\n\n"
        "def test_add():\n    assert add(1, 2) == 3\n",
        test_path,
    )

    report = run_pipeline(code_path, test_path)
    assert "CI/CD PIPELINE" in report
    assert "Build & Syntax Check" in report
    assert "Running Tests" in report
    assert "PIPELINE PASSED" in report


def test_pipeline_fails_on_syntax_error_in_source(tmp_path):
    """Test pipeline fails when source file has a syntax error even if test is standalone."""
    code_path = str(tmp_path / "code.py")
    test_path = str(tmp_path / "test_code.py")

    save_file("def add(a, b)\n    return a + b\n", code_path)
    save_file("def test_ok():\n    assert True\n", test_path)

    report = run_pipeline(code_path, test_path)
    assert "PIPELINE FAILED" in report


def test_pipeline_with_failing_tests(tmp_path):
    """Test pipeline reports failure when tests fail."""
    code_path = str(tmp_path / "code.py")
    test_path = str(tmp_path / "test_code.py")

    save_file("def add(a, b):\n    return a + b\n", code_path)
    save_file("def test_fail():\n    assert False\n", test_path)

    report = run_pipeline(code_path, test_path)
    assert "PIPELINE FAILED" in report
