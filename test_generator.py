"""
Test Generator Module
Uses OpenAI to automatically generate unit tests for given source code.
"""

from llm_utils import DEFAULT_MODEL, create_openai_client, strip_markdown_fences

_LANGUAGE_TEST_GUIDANCE = {
    "Python": (
        "Write comprehensive pytest unit tests for the given Python code.",
        "If a target module name is provided, import the symbols under test from it; "
        "otherwise make the test file self-contained.",
    ),
    "JavaScript": (
        "Write comprehensive Node.js unit tests using built-in "
        "'node:test' and 'node:assert/strict'.",
        "If a target module path is provided, import from it using require('./<module>'); "
        "otherwise include the target functions cleanly so `node --test` can run directly.",
    ),
    "Java": (
        "Write comprehensive Java unit tests using standard Java assertions "
        "or a runnable main() test suite.",
        "Keep the test class compilable with `javac` without external "
        "third-party JAR dependencies.",
    ),
    "C++": (
        "Write comprehensive C++ unit tests using <cassert> and a main() test runner.",
        "Keep the test file compilable with `g++ -std=c++17` without external dependencies.",
    ),
}


def get_client():
    """Create and return an OpenAI client."""
    return create_openai_client()


def generate_tests(
    source_code: str,
    language: str = "Python",
    module_name: str | None = None,
) -> str:
    """
    Generate unit tests for the given source code.

    Args:
        source_code: The code to write tests for.
        language: Programming language of the source code.
        module_name: Optional module/file stem that the tests should import from
            (e.g. 'generated_code') so CI tests the actual source file.

    Returns:
        Generated test code as a string.
    """
    if not source_code or not source_code.strip():
        raise ValueError("Source code must not be empty.")

    client = get_client()

    framework_instruction, default_import_rule = _LANGUAGE_TEST_GUIDANCE.get(
        language,
        (
            f"Write comprehensive unit tests in {language} for the given code.",
            "Keep the test suite runnable with standard tooling.",
        ),
    )

    if module_name:
        if language == "Python":
            import_rule = (
                f"Import the functions/classes to test directly from `{module_name}` "
                f"(e.g., `from {module_name} import ...`) so tests validate the actual "
                "source file. Do NOT copy-paste the implementation into the test file."
            )
        elif language == "JavaScript":
            import_rule = (
                f"Import the exports to test using `require('./{module_name}')` if exported. "
                "Do NOT duplicate the implementation if it is exported."
            )
        else:
            import_rule = default_import_rule
    else:
        import_rule = default_import_rule

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an expert {language} test engineer. "
                    f"{framework_instruction} "
                    "Include tests for: normal cases, edge cases, and error cases. "
                    f"{import_rule} "
                    "Output ONLY the test code — no markdown fences, no explanations."
                ),
            },
            {
                "role": "user",
                "content": f"Write tests for this code:\n\n{source_code}",
            },
        ],
        temperature=0.4,
    )

    content = response.choices[0].message.content
    return strip_markdown_fences(content)
