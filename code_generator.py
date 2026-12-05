"""
Code Generator Module
Uses OpenAI to generate code from a natural language description.
"""

from llm_utils import DEFAULT_MODEL, create_openai_client, strip_markdown_fences


def get_client():
    """Create and return an OpenAI client."""
    return create_openai_client()


def generate_code(prompt: str, language: str = "Python") -> str:
    """
    Generate code based on a natural language prompt.

    Args:
        prompt: Description of what the code should do.
        language: Target programming language (default: Python).

    Returns:
        Generated source code as a string.
    """
    if not prompt or not prompt.strip():
        raise ValueError("Prompt must not be empty.")

    client = get_client()

    extra_guidance = ""
    if language == "Python":
        extra_guidance = (
            " Include clean docstrings, type hints where helpful, "
            "and avoid executing example code at import time "
            "(guard any demo code with if __name__ == '__main__':)."
        )
    elif language == "JavaScript":
        extra_guidance = (
            " Export reusable functions/classes with module.exports "
            "when running in Node.js so unit tests can import them."
        )

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an expert {language} developer. "
                    "Write clean, well-documented, production-ready code "
                    "based on the user's request. "
                    "Output ONLY the code — no markdown fences, no explanations."
                    f"{extra_guidance}"
                ),
            },
            {"role": "user", "content": prompt.strip()},
        ],
        temperature=0.4,
    )

    content = response.choices[0].message.content
    return strip_markdown_fences(content)
