"""
Debugger Module
Combines static analysis, runtime/CI failure context, and OpenAI analysis
to detect bugs, suggest fixes, and generate diffs automatically.
"""

import ast
import difflib
from llm_utils import DEFAULT_MODEL, create_openai_client, strip_markdown_fences


def get_client():
    """Create and return an OpenAI client."""
    return create_openai_client()


def run_static_checks(source_code: str, language: str = "Python") -> list[str]:
    """
    Run deterministic local static checks before AI analysis.

    Returns a list of discovered static diagnostic messages.
    """
    findings: list[str] = []
    if language != "Python" or not source_code.strip():
        return findings

    try:
        tree = ast.parse(source_code)
    except SyntaxError as exc:
        lineno = getattr(exc, "lineno", None)
        line_info = f"line {lineno}" if lineno else "unknown line"
        findings.append(
            f"🔴 High — SyntaxError at {line_info}: {exc.msg}"
        )
        return findings

    for node in ast.walk(tree):
        # Catch common mutable default arguments in Python functions
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in list(node.args.defaults) + [
                d for d in node.args.kw_defaults if d is not None
            ]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(
                        f"🟡 Medium — Mutable default argument in `{node.name}` "
                        f"(line {node.lineno}); use `None` and initialize inside the function."
                    )
        # Catch bare except clauses
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(
                f"🟡 Medium — Bare `except:` at line {node.lineno}; "
                "catch specific exception types instead."
            )

    return findings


def detect_bugs(
    source_code: str,
    language: str = "Python",
    error_context: str = "",
) -> str:
    """
    Analyze code and return a bug report with suggested fixes.

    Args:
        source_code: The code to analyze.
        language: Programming language of the source code.
        error_context: Optional compiler, linter, or test failure output.

    Returns:
        A formatted bug report string.
    """
    if not source_code or not source_code.strip():
        raise ValueError("Source code must not be empty.")

    static_findings = run_static_checks(source_code, language)
    client = get_client()

    user_parts = [f"Analyze this {language} code for bugs:\n\n{source_code}"]
    if static_findings:
        user_parts.append(
            "Local static analyzer findings:\n" + "\n".join(f"- {f}" for f in static_findings)
        )
    if error_context and error_context.strip():
        user_parts.append(
            f"Runtime / CI failure logs to diagnose:\n\n{error_context.strip()}"
        )

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an expert {language} code reviewer and debugger. "
                    "Analyze the code (and any static findings or CI error logs) for:\n"
                    "1. Syntax errors\n"
                    "2. Logic bugs & off-by-one errors\n"
                    "3. Security vulnerabilities\n"
                    "4. Performance issues\n"
                    "5. Edge cases and error handling gaps\n\n"
                    "For each issue found, provide:\n"
                    "- Line/location & issue description\n"
                    "- Severity (🔴 High / 🟡 Medium / 🟢 Low)\n"
                    "- Root cause\n"
                    "- Suggested fix (concise code snippet)\n\n"
                    "If no bugs are found, say 'No bugs detected.'"
                ),
            },
            {
                "role": "user",
                "content": "\n\n".join(user_parts),
            },
        ],
        temperature=0.3,
    )

    ai_report = (response.choices[0].message.content or "").strip()

    if static_findings and "No bugs detected." in ai_report:
        static_section = "**Static Analysis Findings:**\n" + "\n".join(
            f"- {f}" for f in static_findings
        )
        return f"{static_section}\n\n{ai_report}"

    return ai_report


def fix_code(
    source_code: str,
    bug_report: str,
    language: str = "Python",
    error_context: str = "",
) -> str:
    """
    Automatically fix bugs in the code based on the bug report and optional logs.

    Args:
        source_code: The original buggy code.
        bug_report: The bug report describing issues found.
        language: Programming language.
        error_context: Optional failing test or build output.

    Returns:
        The fixed code as a string.
    """
    if not source_code or not source_code.strip():
        raise ValueError("Source code must not be empty.")

    client = get_client()

    user_parts = [
        f"Original code:\n\n{source_code}",
        f"Bug report:\n\n{bug_report or 'Fix any syntax, logic, or edge-case issues.'}",
    ]
    if error_context and error_context.strip():
        user_parts.append(f"CI/Test failure output:\n\n{error_context.strip()}")
    user_parts.append("Please fix all issues and return the corrected code.")

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an expert {language} developer. "
                    "Fix ALL the bugs described in the bug report while preserving "
                    "the public function/class signatures so existing tests continue to match. "
                    "Output ONLY the corrected code — no markdown fences, no explanations."
                ),
            },
            {
                "role": "user",
                "content": "\n\n".join(user_parts),
            },
        ],
        temperature=0.2,
    )

    content = response.choices[0].message.content
    return strip_markdown_fences(content)


def generate_diff(original_code: str, fixed_code: str, filename: str = "code") -> str:
    """Generate a unified diff between original_code and fixed_code."""
    orig_lines = original_code.splitlines(keepends=True)
    fixed_lines = fixed_code.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        fixed_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
    )
    return "".join(diff)
