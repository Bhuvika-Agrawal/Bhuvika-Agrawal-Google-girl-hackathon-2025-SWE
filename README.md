# 💻 Intelligent IDE

> **Google Girl Hackathon 2025 — Developer Productivity**

An AI-powered Intelligent IDE that automates the software development lifecycle:
**Code Generation → Test Generation → Advanced Debugging & Auto-Fix → Continuous Build & Integration (CI/CD)**

---

## ✨ Features

| Feature | Description |
|---|---|
| **Code Generation** | Describe what you want in plain English → AI writes clean, documented code |
| **Test Generation** | Language-aware unit test generation (`pytest`, `node:test`, Java assertions, C++ `<cassert>`) wired directly to the generated code |
| **Advanced Debugging** | Deterministic static/AST analysis + CI failure log diagnosis + AI bug detection |
| **Automagic Auto-Fix & Diff** | One-click bug fixing with unified diff preview and automatic sync across all tabs |
| **Continuous Build & Integration** | Automated Build/Syntax Check → Lint → Test pipeline with optional Auto-Fix & Retry on failure |
| **Full Auto-Pilot** | One-click end-to-end flow: Generate → Test → Debug & Fix → CI Build & Integration |

---

## 🏗️ Project Structure

```
app.py                ← Streamlit UI (synced multi-tab IDE & Auto-Pilot)
llm_utils.py          ← Shared OpenAI client & markdown fence extraction
code_generator.py     ← AI code generation
test_generator.py     ← Language-aware AI unit test generation
debugger.py           ← Static AST checks, AI bug detection, auto-fix & diff
ci_runner.py          ← Automated Build/Syntax Check → Lint → Test CI pipeline
tests/
  test_ci_runner.py   ← Tests for build, lint, test execution & CI pipeline
  test_modules.py     ← Tests for AI modules & static/diff helpers (mocked)
  test_app.py         ← End-to-end Streamlit UI & CI integration tests
```

---

## 🚀 Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set up API Key
Create a `.env` file:
```
OPENAI_API_KEY=your_key_here
```

### 3. Run the app
```bash
streamlit run app.py
```

### 4. Run tests
```bash
pytest tests/ -v
```

---

## 📦 Tech Stack

- **Frontend**: Streamlit
- **AI**: OpenAI GPT-4o
- **Testing**: pytest (and Node.js / javac / g++ when those languages are selected)
- **Linting & Build**: pylint, `py_compile`, `node --check`, `javac`, `g++`
- **Language**: Python 3.10+
