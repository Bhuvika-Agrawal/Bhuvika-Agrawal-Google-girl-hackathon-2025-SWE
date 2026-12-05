"""
CI Runner Module
Runs an automated CI/CD pipeline: Build & Syntax Check → Lint → Test → Report.
Supports Python (default), JavaScript, Java, and C++.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

_PYLINT_SCORE_RE = re.compile(r"rated at (-?\d+(?:\.\d+)?)/10")

_LANGUAGE_FILES = {
    "Python": ("generated_workspace/generated_code.py", "generated_workspace/generated_tests.py"),
    "JavaScript": ("generated_workspace/generated_code.js", "generated_workspace/generated_tests.js"),
    "Java": ("generated_workspace/GeneratedCode.java", "generated_workspace/GeneratedTests.java"),
    "C++": ("generated_workspace/generated_code.cpp", "generated_workspace/generated_tests.cpp"),
}


def get_language_filenames(language: str = "Python") -> tuple[str, str]:
    """Return default (code_filepath, test_filepath) for the selected language."""
    return _LANGUAGE_FILES.get(language, _LANGUAGE_FILES["Python"])


def save_file(content: str, filepath: str) -> str:
    """
    Save content to a file, creating parent directories if needed.

    Args:
        content: The text content to write.
        filepath: The file path to save to.

    Returns:
        Success or error message.
    """
    try:
        parent = os.path.dirname(os.path.abspath(filepath))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return f"✅ Saved to {filepath}"
    except OSError as e:
        return f"❌ Error saving file: {e}"


def run_build_check(filepath: str, language: str = "Python") -> dict:
    """
    Run a syntax / compilation build check on a source or test file.

    Args:
        filepath: Path to the file to validate.
        language: Target language (Python, JavaScript, Java, C++).

    Returns:
        Dict with 'passed' (bool) and 'output' (str).
    """
    if not os.path.exists(filepath):
        return {"passed": False, "output": f"File not found: {filepath}"}

    abs_path = os.path.abspath(filepath)
    file_dir = os.path.dirname(abs_path)

    try:
        if language == "Python":
            cmd = [sys.executable, "-m", "py_compile", abs_path]
        elif language == "JavaScript":
            node = shutil.which("node")
            if not node:
                return {"passed": False, "output": "Node.js not found on PATH."}
            cmd = [node, "--check", abs_path]
        elif language == "Java":
            javac = shutil.which("javac")
            if not javac:
                return {"passed": False, "output": "javac not found on PATH."}
            with tempfile.TemporaryDirectory() as build_dir:
                result = subprocess.run(
                    [javac, "-d", build_dir, abs_path],
                    capture_output=True, text=True, timeout=30,
                    cwd=file_dir, check=False,
                )
                output = (result.stdout + result.stderr).strip() or "Compilation succeeded."
                return {"passed": result.returncode == 0, "output": output}
        elif language == "C++":
            gpp = shutil.which("g++")
            if not gpp:
                return {"passed": False, "output": "g++ not found on PATH."}
            cmd = [gpp, "-std=c++17", "-fsyntax-only", abs_path]
        else:
            return {"passed": True, "output": f"No build check configured for {language}."}

        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30,
            cwd=file_dir, check=False,
        )
        output = (result.stdout + result.stderr).strip()
        if result.returncode == 0 and not output:
            output = f"Build/syntax check passed for {os.path.basename(filepath)}."
        return {"passed": result.returncode == 0, "output": output}
    except subprocess.TimeoutExpired:
        return {"passed": False, "output": "⏰ Build check timed out"}
    except OSError as e:
        return {"passed": False, "output": f"Error: {e}"}


def run_linter(filepath: str, language: str = "Python") -> dict:
    """
    Run static linter on a source file.

    Args:
        filepath: Path to the source file to lint.
        language: Programming language (default: Python).

    Returns:
        Dict with 'passed' (bool) and 'output' (str).
    """
    if not os.path.exists(filepath):
        return {"passed": False, "output": f"File not found: {filepath}"}

    abs_path = os.path.abspath(filepath)
    file_dir = os.path.dirname(abs_path)

    try:
        if language == "Python":
            result = subprocess.run(
                [
                    sys.executable, "-m", "pylint", abs_path,
                    "--disable=C0114,C0115,C0116,C0304,C0303,W0611,C0411",
                ],
                capture_output=True, text=True, timeout=30,
                cwd=file_dir, check=False,
            )
            output = result.stdout + result.stderr
            if result.returncode == 0:
                return {"passed": True, "output": output}

            # Pylint uses bit 1 (fatal) and bit 2 (error). Require no fatal/error
            # issues AND score >= 5.0/10 to consider linting passed.
            has_fatal_or_error = (result.returncode & 3) != 0
            score_match = _PYLINT_SCORE_RE.search(output)
            score = float(score_match.group(1)) if score_match else None
            passed = (not has_fatal_or_error) and (score is not None and score >= 5.0)
            return {"passed": passed, "output": output}

        if language == "JavaScript":
            eslint = shutil.which("eslint")
            if eslint:
                result = subprocess.run(
                    [eslint, abs_path],
                    capture_output=True, text=True, timeout=30,
                    cwd=file_dir, check=False,
                )
                return {"passed": result.returncode == 0, "output": result.stdout + result.stderr}
            return run_build_check(filepath, language="JavaScript")

        if language == "Java":
            javac = shutil.which("javac")
            if not javac:
                return {"passed": False, "output": "javac not found on PATH."}
            with tempfile.TemporaryDirectory() as build_dir:
                result = subprocess.run(
                    [javac, "-Xlint:all", "-d", build_dir, abs_path],
                    capture_output=True, text=True, timeout=30,
                    cwd=file_dir, check=False,
                )
                output = (result.stdout + result.stderr).strip() or "javac -Xlint:all passed."
                return {"passed": result.returncode == 0, "output": output}

        if language == "C++":
            gpp = shutil.which("g++")
            if not gpp:
                return {"passed": False, "output": "g++ not found on PATH."}
            result = subprocess.run(
                [gpp, "-std=c++17", "-Wall", "-Wextra", "-fsyntax-only", abs_path],
                capture_output=True, text=True, timeout=30,
                cwd=file_dir, check=False,
            )
            output = (result.stdout + result.stderr).strip() or "g++ -Wall -Wextra passed."
            return {"passed": result.returncode == 0, "output": output}

        return {"passed": True, "output": f"No linter configured for {language}."}
    except subprocess.TimeoutExpired:
        return {"passed": False, "output": "⏰ Linter timed out"}
    except OSError as e:
        return {"passed": False, "output": f"Error: {e}"}


def run_tests(test_filepath: str, language: str = "Python") -> dict:
    """
    Run automated unit tests on a test file.

    Args:
        test_filepath: Path to the test file.
        language: Programming language (default: Python).

    Returns:
        Dict with 'passed' (bool) and 'output' (str).
    """
    if not os.path.exists(test_filepath):
        return {"passed": False, "output": f"File not found: {test_filepath}"}

    abs_test = os.path.abspath(test_filepath)
    test_dir = os.path.dirname(abs_test)
    test_name = os.path.basename(abs_test)

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{test_dir}{os.pathsep}{existing_pp}" if existing_pp else test_dir

    try:
        if language == "Python":
            cache_dir = os.path.join(test_dir, ".pytest_cache")
            result = subprocess.run(
                [
                    sys.executable, "-m", "pytest", test_name,
                    "-v", "--tb=short",
                    f"--rootdir={test_dir}",
                    "-o", f"cache_dir={cache_dir}",
                ],
                capture_output=True, text=True, timeout=60,
                cwd=test_dir, env=env, check=False,
            )
            output = result.stdout + result.stderr
            return {"passed": result.returncode == 0, "output": output}

        if language == "JavaScript":
            node = shutil.which("node")
            if not node:
                return {"passed": False, "output": "Node.js not found on PATH."}
            result = subprocess.run(
                [node, "--test", test_name],
                capture_output=True, text=True, timeout=60,
                cwd=test_dir, check=False,
            )
            output = result.stdout + result.stderr
            return {"passed": result.returncode == 0, "output": output}

        if language == "Java":
            javac = shutil.which("javac")
            java = shutil.which("java")
            if not javac or not java:
                return {"passed": False, "output": "JDK (javac/java) not found on PATH."}
            class_name = os.path.splitext(test_name)[0]
            with tempfile.TemporaryDirectory() as build_dir:
                comp = subprocess.run(
                    [javac, "-d", build_dir, test_name],
                    capture_output=True, text=True, timeout=30,
                    cwd=test_dir, check=False,
                )
                if comp.returncode != 0:
                    return {"passed": False, "output": comp.stdout + comp.stderr}
                run_res = subprocess.run(
                    [java, "-ea", "-cp", build_dir, class_name],
                    capture_output=True, text=True, timeout=60,
                    cwd=test_dir, check=False,
                )
                output = (run_res.stdout + run_res.stderr).strip() or "All Java assertions passed."
                return {"passed": run_res.returncode == 0, "output": output}

        if language == "C++":
            gpp = shutil.which("g++")
            if not gpp:
                return {"passed": False, "output": "g++ not found on PATH."}
            with tempfile.TemporaryDirectory() as build_dir:
                exe_name = "test_runner.exe" if os.name == "nt" else "test_runner"
                exe_path = os.path.join(build_dir, exe_name)
                comp = subprocess.run(
                    [gpp, "-std=c++17", test_name, "-o", exe_path],
                    capture_output=True, text=True, timeout=30,
                    cwd=test_dir, check=False,
                )
                if comp.returncode != 0:
                    return {"passed": False, "output": comp.stdout + comp.stderr}
                run_res = subprocess.run(
                    [exe_path],
                    capture_output=True, text=True, timeout=60,
                    cwd=test_dir, check=False,
                )
                output = (run_res.stdout + run_res.stderr).strip() or "All C++ tests passed."
                return {"passed": run_res.returncode == 0, "output": output}

        return {"passed": False, "output": f"Unsupported test language: {language}"}
    except subprocess.TimeoutExpired:
        return {"passed": False, "output": "⏰ Tests timed out"}
    except OSError as e:
        return {"passed": False, "output": f"Error: {e}"}


def run_pipeline(
    code_filepath: str,
    test_filepath: str,
    language: str = "Python",
) -> str:
    """
    Run the full CI/CD pipeline: Build Check → Lint → Test → Report.

    Args:
        code_filepath: Path to the source code file.
        test_filepath: Path to the test file.
        language: Programming language (default: Python).

    Returns:
        Full pipeline report as a string.
    """
    report = [
        "=" * 50,
        f"🚀 CI/CD PIPELINE ({language})",
        "=" * 50,
    ]

    all_passed = True

    # Step 1: Build & Syntax Check
    report.append("\n🔨 STEP 1: Build & Syntax Check...")
    report.append("-" * 30)
    build_code = run_build_check(code_filepath, language=language)
    build_tests = run_build_check(test_filepath, language=language)
    if build_code["output"]:
        report.append(f"[Source] {build_code['output']}")
    if build_tests["output"]:
        report.append(f"[Tests]  {build_tests['output']}")

    if build_code["passed"] and build_tests["passed"]:
        report.append("✅ Build & syntax check passed")
    else:
        report.append("❌ Build/syntax check failed")
        all_passed = False

    # Step 2: Lint
    report.append("\n📋 STEP 2: Linting...")
    report.append("-" * 30)
    lint_result = run_linter(code_filepath, language=language)
    report.append(lint_result["output"])
    if lint_result["passed"]:
        report.append("✅ Linting passed")
    else:
        report.append("⚠️ Linting reported issues")
        # Fail pipeline if source file is missing or has syntax/fatal errors
        if not os.path.exists(code_filepath) or not build_code["passed"]:
            all_passed = False

    # Step 3: Tests
    report.append("\n🧪 STEP 3: Running Tests...")
    report.append("-" * 30)
    if not build_code["passed"]:
        report.append("⏭️ Skipped tests because source build check failed.")
        all_passed = False
    else:
        test_result = run_tests(test_filepath, language=language)
        report.append(test_result["output"])
        if test_result["passed"]:
            report.append("✅ All tests passed")
        else:
            report.append("❌ Some tests failed")
            all_passed = False

    # Final Verdict
    report.append("\n" + "=" * 50)
    if all_passed:
        report.append("✅ PIPELINE PASSED — Ready for deployment!")
    else:
        report.append("❌ PIPELINE FAILED — Please fix errors above.")
    report.append("=" * 50)

    return "\n".join(report)
