# BriefReady

**BriefReady** is an upcoming AI-assisted web application designed to help freelancers, small development teams, and student developers turn informal, incomplete client project requests into structured, editable project briefs.

> **Current Status:** Foundation and environment setup. The project folder structure, Python virtual environment (`.venv`), base dependencies, and configuration files are ready. Application logic, UI components, tests, and AI integration have **not** been implemented yet.

---

## Problem Statement

Freelancers and small teams often receive client project requests through informal chat messages or emails (for example, *"Build a modern website quickly"*). These messages frequently omit critical details such as required pages, core features, content ownership, deadlines, constraints, or a clear definition of done. Guessing missing details leads to misaligned expectations, repeated back-and-forth clarification, scope creep, and avoidable rework.

BriefReady aims to solve this by analyzing one pasted client request and showing what is actually stated versus what still needs the client's answer—without silently inventing assumptions as facts.

---

## Planned Features (MVP)

Consistent with the project plan in `project_docs/`, BriefReady is planned to include:

- **Client Request Input & Source View:** Paste an informal project request and keep the original wording visible alongside the review.
- **Requirement Extraction:** Identify explicitly stated deliverables, features, constraints, dates, and responsibilities.
- **Evidence-Linked Classification:** Group extracted points into **Confirmed**, **Unclear**, and **Missing**, citing the relevant phrase from the original request for confirmed and unclear items.
- **Vague-Term & Gap Highlighting:** Flag ambiguous terms (such as *"modern"*, *"simple"*, or *"ASAP"*) and surface unresolved project decisions.
- **Editable Draft Brief & Deliverables Checklist:** Build an editable project brief and checklist strictly from confirmed details, marking unresolved fields as *"To be confirmed"*.
- **Prioritised Client Questions:** Suggest a concise, prioritised list of clarification questions ready to copy and send to the client.
- **Copyable Output & Minimal Data Retention:** Allow users to edit and copy results directly, with no user accounts, database, or permanent request storage planned for the MVP.

---

## Current Technology Stack

The following packages are currently specified in `requirements.txt` and installed in `.venv`:

- **Python** (`3.14.10`) — Core programming language
- **Streamlit** — Planned interactive web UI framework
- **Pydantic** — Planned schema validation and structured data modeling
- **python-dotenv** — Local environment variable loading from `.env`
- **pytest** — Planned automated testing framework

> **AI Integration Note:** Live AI integration (planned with the Gemini API) is **not configured yet** and `google-genai` is not installed. Integration is pending a compliant API-access decision.

---

## Project Structure

```text
BriefReady/
├── app.py               # Planned Streamlit entry point (currently empty placeholder)
├── src/                 # Planned core application logic and validation models
├── ui/                  # Planned Streamlit UI modules
├── tests/               # Planned pytest test suite
├── project_docs/        # Original problem statement and Round 1 proposal PDFs
├── requirements.txt     # Installed Python dependencies (excluding AI SDK for now)
├── .env.example         # Optional environment variable template
├── .gitignore           # Git ignore rules for secrets, caches, and .venv
└── README.md            # Project overview and setup instructions
```

---

## Getting Started (Virtual Environment & Future Run Commands)

All commands below assume you are in `C:\Projects\BriefReady`.

### 1. Activate the Virtual Environment (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
```

*(If PowerShell blocks script activation, you can run commands directly using `.\.venv\Scripts\python.exe` instead.)*

### 2. Running the App (Once `app.py` Is Implemented)

`app.py` is currently an empty placeholder. Once the Streamlit interface is implemented, start the app with:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### 3. Running Tests (Once Tests Are Added)

Once test files are added under `tests/`, run the test suite with:

```powershell
.\.venv\Scripts\python.exe -m pytest
```
