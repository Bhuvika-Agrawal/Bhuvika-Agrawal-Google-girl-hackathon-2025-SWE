"""
Intelligent IDE — Streamlit Application
Automated code generation, test generation, advanced debugging & auto-fix,
and automated continuous build & integration (CI/CD).
"""

import os
import re
from dotenv import load_dotenv
import streamlit as st

from ci_runner import get_language_filenames, run_pipeline, save_file
from code_generator import generate_code
from debugger import detect_bugs, fix_code, generate_diff
from test_generator import generate_tests

load_dotenv()

st.set_page_config(page_title="Intelligent IDE", page_icon="💻", layout="wide")

st.markdown(
    """
<style>
    .block-container { padding-top: 2rem; }
    .stTextArea textarea { font-family: 'Courier New', monospace; font-size: 14px; }
</style>
""",
    unsafe_allow_html=True,
)

# ── Session State & Cross-Tab Synchronization ────────
_CODE_WIDGET_KEYS = ("code_display", "code_for_tests", "code_for_debug", "ci_code")
_TEST_WIDGET_KEYS = ("tests_display", "ci_tests")

_DEFAULTS = {
    "code": "",
    "tests": "",
    "bug_report": "",
    "fixed_code": "",
    "code_diff": "",
    "pipeline_output": "",
    "pipeline_passed": None,
    "_sync_code": False,
    "_sync_tests": False,
    "_sync_fixed": False,
    "_flash": None,
    "code_display": "",
    "code_for_tests": "",
    "code_for_debug": "",
    "ci_code": "",
    "tests_display": "",
    "ci_tests": "",
    "fixed_display": "",
}
for _key, _val in _DEFAULTS.items():
    if _key not in st.session_state:
        st.session_state[_key] = _val


def _apply_pending_sync() -> None:
    """Sync canonical state into widget keys before widgets are instantiated."""
    if st.session_state.get("_sync_code"):
        for widget_key in _CODE_WIDGET_KEYS:
            st.session_state[widget_key] = st.session_state["code"]
        st.session_state["_sync_code"] = False

    if st.session_state.get("_sync_tests"):
        for widget_key in _TEST_WIDGET_KEYS:
            st.session_state[widget_key] = st.session_state["tests"]
        st.session_state["_sync_tests"] = False

    if st.session_state.get("_sync_fixed"):
        st.session_state["fixed_display"] = st.session_state["fixed_code"]
        st.session_state["_sync_fixed"] = False


def _on_code_edit(source_key: str) -> None:
    """Propagate manual edits in any code editor across all tabs."""
    new_val = st.session_state[source_key]
    st.session_state["code"] = new_val
    for widget_key in _CODE_WIDGET_KEYS:
        if widget_key != source_key:
            st.session_state[widget_key] = new_val


def _on_tests_edit(source_key: str) -> None:
    """Propagate manual edits in test editor to CI preview."""
    new_val = st.session_state[source_key]
    st.session_state["tests"] = new_val
    for widget_key in _TEST_WIDGET_KEYS:
        if widget_key != source_key:
            st.session_state[widget_key] = new_val


def _schedule_code_update(new_code: str, clear_debug: bool = False) -> None:
    """Schedule a programmatic code update and sync on rerun."""
    st.session_state["code"] = new_code
    st.session_state["_sync_code"] = True
    if clear_debug:
        st.session_state["bug_report"] = ""
        st.session_state["fixed_code"] = ""
        st.session_state["code_diff"] = ""
        st.session_state["pipeline_output"] = ""
        st.session_state["pipeline_passed"] = None
        st.session_state["_sync_fixed"] = True


def _schedule_tests_update(new_tests: str) -> None:
    """Schedule a programmatic test update and sync on rerun."""
    st.session_state["tests"] = new_tests
    st.session_state["_sync_tests"] = True


def _resolve_filenames(language: str, code_content: str, test_content: str) -> tuple[str, str]:
    """Resolve workspace file paths, matching Java public class names if present."""
    code_path, test_path = get_language_filenames(language)
    if language == "Java":
        code_dir = os.path.dirname(code_path)
        code_cls = re.search(r"public\s+class\s+(\w+)", code_content)
        test_cls = re.search(r"public\s+class\s+(\w+)", test_content)
        if code_cls:
            code_path = os.path.join(code_dir, f"{code_cls.group(1)}.java")
        if test_cls:
            test_path = os.path.join(code_dir, f"{test_cls.group(1)}.java")
    return code_path, test_path


def _execute_ci_pipeline(language: str, code_content: str, test_content: str) -> str:
    """Save current source/test artifacts and run the CI/CD pipeline."""
    code_path, test_path = _resolve_filenames(language, code_content, test_content)
    save_file(code_content, code_path)
    save_file(test_content, test_path)
    report = run_pipeline(code_path, test_path, language=language)
    st.session_state["pipeline_output"] = report
    st.session_state["pipeline_passed"] = "PIPELINE PASSED" in report
    return report


def _auto_fix_and_retest(language: str, error_context: str = "") -> bool:
    """Diagnose bugs (using optional CI logs), apply auto-fix, and re-run CI."""
    original = st.session_state["code"]
    report = detect_bugs(original, language, error_context=error_context)
    st.session_state["bug_report"] = report

    if "No bugs detected." in report and not error_context:
        return bool(st.session_state.get("pipeline_passed"))

    fixed = fix_code(original, report, language, error_context=error_context)
    st.session_state["fixed_code"] = fixed
    st.session_state["code_diff"] = generate_diff(original, fixed, filename="code")
    st.session_state["code"] = fixed
    st.session_state["_sync_code"] = True
    st.session_state["_sync_fixed"] = True

    ci_report = _execute_ci_pipeline(language, fixed, st.session_state["tests"])
    return "PIPELINE PASSED" in ci_report


_apply_pending_sync()

# ── Header & Flash Message ───────────────────────────
st.title("💻 Intelligent IDE")
st.caption("Automated Code Generation · Test Generation · Advanced Debugging & Auto-Fix · Continuous Build & Integration")

if st.session_state.get("_flash"):
    level, message = st.session_state.pop("_flash")
    getattr(st, level, st.info)(message)

# ── Sidebar ──────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Settings")
    has_key = bool(os.getenv("OPENAI_API_KEY"))
    if has_key:
        st.success("🔑 API Key loaded")
    else:
        st.error("🔑 API Key missing — add to .env")

    language = st.selectbox("Language", ["Python", "JavaScript", "Java", "C++"])
    auto_fix_ci = st.checkbox(
        "Auto-Fix & Retry on CI Failure",
        value=True,
        help="Automatically diagnose failing CI builds/tests, apply suggested fixes, and re-run CI.",
    )
    st.divider()
    st.markdown("**Automated SDLC Workflow:**")
    st.markdown(
        "1. Describe → AI generates code\n"
        "2. Auto-generate unit tests\n"
        "3. Static + AI debugging & auto-fix\n"
        "4. Continuous build, lint & test CI"
    )

# ── Main Tabs ────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📝 Generate Code",
    "🧪 Generate Tests",
    "🐛 Debug & Fix",
    "🚀 CI/CD Pipeline",
])

# ── Tab 1: Code Generation & Full Auto-Pilot ─────────
with tab1:
    prompt = st.text_area(
        "Describe what you want to build:",
        height=100,
        placeholder="e.g. A function to check if a number is prime",
    )

    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        gen_clicked = st.button("✨ Generate Code", type="primary")
    with btn_col2:
        autopilot_clicked = st.button("⚡ Full Auto-Pilot (Generate → Test → Debug → CI)")

    if gen_clicked:
        if not prompt.strip():
            st.warning("Please enter a description first.")
        elif not has_key:
            st.error("OpenAI API key not found. Add it to your .env file.")
        else:
            with st.spinner("Generating code..."):
                try:
                    generated = generate_code(prompt, language)
                    _schedule_code_update(generated, clear_debug=True)
                    st.session_state["_flash"] = ("success", "Code generated and synced across all tabs!")
                    st.rerun()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    st.error(f"Error: {exc}")

    if autopilot_clicked:
        if not prompt.strip():
            st.warning("Please enter a description first.")
        elif not has_key:
            st.error("OpenAI API key not found. Add it to your .env file.")
        else:
            with st.spinner("Running full automated SDLC pipeline..."):
                try:
                    generated = generate_code(prompt, language)
                    _schedule_code_update(generated, clear_debug=True)

                    module_ref = "generated_code" if language in ("Python", "JavaScript") else None
                    generated_tests = generate_tests(generated, language, module_name=module_ref)
                    _schedule_tests_update(generated_tests)

                    # Proactive debug & auto-fix before CI
                    bug_report = detect_bugs(generated, language)
                    st.session_state["bug_report"] = bug_report
                    current_code = generated
                    if "No bugs detected." not in bug_report:
                        fixed = fix_code(generated, bug_report, language)
                        st.session_state["fixed_code"] = fixed
                        st.session_state["code_diff"] = generate_diff(generated, fixed, filename="code")
                        st.session_state["_sync_fixed"] = True
                        _schedule_code_update(fixed, clear_debug=False)
                        current_code = fixed

                    report = _execute_ci_pipeline(language, current_code, generated_tests)
                    if "PIPELINE PASSED" not in report and auto_fix_ci:
                        _auto_fix_and_retest(language, error_context=report)

                    final_passed = st.session_state.get("pipeline_passed")
                    flash_level = "success" if final_passed else "warning"
                    flash_msg = (
                        "Auto-Pilot complete — CI/CD Pipeline PASSED!"
                        if final_passed
                        else "Auto-Pilot finished — check Debug & CI/CD tabs for details."
                    )
                    st.session_state["_flash"] = (flash_level, flash_msg)
                    st.rerun()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    st.error(f"Error: {exc}")

    st.text_area(
        "Generated Code:",
        height=400,
        key="code_display",
        on_change=_on_code_edit,
        args=("code_display",),
    )

# ── Tab 2: Test Generation ───────────────────────────
with tab2:
    st.markdown("**Source code to test:**")
    st.text_area(
        "Paste or edit code:",
        height=250,
        key="code_for_tests",
        on_change=_on_code_edit,
        args=("code_for_tests",),
    )

    if st.button("⚡ Generate Tests", type="primary"):
        code_for_tests = st.session_state["code"]
        if not code_for_tests.strip():
            st.warning("No code to generate tests for.")
        elif not has_key:
            st.error("OpenAI API key not found.")
        else:
            with st.spinner("Generating tests..."):
                try:
                    module_ref = "generated_code" if language in ("Python", "JavaScript") else None
                    generated_tests = generate_tests(code_for_tests, language, module_name=module_ref)
                    _schedule_tests_update(generated_tests)
                    st.session_state["_flash"] = ("success", "Tests generated!")
                    st.rerun()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    st.error(f"Error: {exc}")

    st.text_area(
        "Generated Tests:",
        height=400,
        key="tests_display",
        on_change=_on_tests_edit,
        args=("tests_display",),
    )

# ── Tab 3: Debug & Fix ──────────────────────────────
with tab3:
    st.markdown("**Code to debug:**")
    st.text_area(
        "Paste or edit code:",
        height=250,
        key="code_for_debug",
        on_change=_on_code_edit,
        args=("code_for_debug",),
    )

    include_ci_logs = st.checkbox(
        "Include latest CI/CD failure logs in diagnosis",
        value=bool(st.session_state["pipeline_output"] and not st.session_state.get("pipeline_passed")),
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button("🔍 Detect Bugs", type="primary"):
            code_to_debug = st.session_state["code"]
            if not code_to_debug.strip():
                st.warning("No code to analyze.")
            elif not has_key:
                st.error("OpenAI API key not found.")
            else:
                with st.spinner("Analyzing for bugs..."):
                    try:
                        err_ctx = st.session_state["pipeline_output"] if include_ci_logs else ""
                        report = detect_bugs(code_to_debug, language, error_context=err_ctx)
                        st.session_state["bug_report"] = report
                        st.success("Bug analysis complete!")
                    except Exception as exc:  # pylint: disable=broad-exception-caught
                        st.error(f"Error: {exc}")

    with col2:
        if st.button("🔧 Auto-Fix Bugs"):
            code_to_debug = st.session_state["code"]
            if not code_to_debug.strip():
                st.warning("No code to fix.")
            elif not st.session_state["bug_report"]:
                st.warning("Run bug detection first.")
            elif not has_key:
                st.error("OpenAI API key not found.")
            else:
                with st.spinner("Fixing bugs..."):
                    try:
                        err_ctx = st.session_state["pipeline_output"] if include_ci_logs else ""
                        fixed = fix_code(
                            code_to_debug,
                            st.session_state["bug_report"],
                            language,
                            error_context=err_ctx,
                        )
                        st.session_state["fixed_code"] = fixed
                        st.session_state["code_diff"] = generate_diff(
                            code_to_debug, fixed, filename="generated_code"
                        )
                        st.session_state["_sync_fixed"] = True
                        _schedule_code_update(fixed, clear_debug=False)
                        st.session_state["_flash"] = ("success", "Code fixed and synced across all tabs!")
                        st.rerun()
                    except Exception as exc:  # pylint: disable=broad-exception-caught
                        st.error(f"Error: {exc}")

    if st.session_state["bug_report"]:
        with st.expander("🐛 Bug Report", expanded=True):
            st.markdown(st.session_state["bug_report"])

    if st.session_state["code_diff"]:
        with st.expander("🔀 Suggested / Applied Diff", expanded=True):
            st.code(st.session_state["code_diff"], language="diff")

    if st.session_state["fixed_code"]:
        st.text_area(
            "Fixed Code:",
            height=300,
            key="fixed_display",
        )

# ── Tab 4: CI/CD Pipeline ───────────────────────────
with tab4:
    st.markdown("Save your code & tests, then run the automated build, lint, and test pipeline.")

    col1, col2 = st.columns(2)
    with col1:
        st.text_area("Source Code:", height=200, key="ci_code", disabled=True)
    with col2:
        st.text_area("Test Code:", height=200, key="ci_tests", disabled=True)

    ci_col1, ci_col2 = st.columns(2)
    with ci_col1:
        run_ci_clicked = st.button("🚀 Run CI/CD Pipeline", type="primary")
    with ci_col2:
        fix_ci_clicked = st.button(
            "🔧 Auto-Fix from CI Logs & Re-Run",
            disabled=not (st.session_state["pipeline_output"] and not st.session_state.get("pipeline_passed")),
        )

    if run_ci_clicked:
        code_content = st.session_state["code"]
        test_content = st.session_state["tests"]

        if not code_content.strip() or not test_content.strip():
            st.warning("Generate both code and tests first.")
        else:
            with st.spinner("Running continuous build & integration pipeline..."):
                ci_report = _execute_ci_pipeline(language, code_content, test_content)
                if "PIPELINE PASSED" not in ci_report and auto_fix_ci and has_key:
                    _auto_fix_and_retest(language, error_context=ci_report)
                    st.session_state["_flash"] = (
                        "success" if st.session_state.get("pipeline_passed") else "warning",
                        "CI failed initially; Auto-Fix ran and re-tested the code.",
                    )
                    st.rerun()
                elif "PIPELINE PASSED" in ci_report:
                    st.balloons()

    if fix_ci_clicked:
        if not has_key:
            st.error("OpenAI API key not found.")
        else:
            with st.spinner("Diagnosing CI failure, applying fix, and re-running pipeline..."):
                try:
                    passed = _auto_fix_and_retest(
                        language, error_context=st.session_state["pipeline_output"]
                    )
                    st.session_state["_flash"] = (
                        "success" if passed else "warning",
                        "Auto-fix applied and CI/CD pipeline re-run complete!",
                    )
                    st.rerun()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    st.error(f"Error: {exc}")

    if st.session_state["pipeline_output"]:
        st.code(st.session_state["pipeline_output"], language="text")
