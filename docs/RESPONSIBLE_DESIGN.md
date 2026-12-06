# BriefReady — Responsible Design, Privacy, Security & Accessibility

Aligned with the **NIST AI Risk Management Framework (AI RMF)**, **OWASP Input Validation & Secrets Management Cheat Sheets**, and BriefReady's Round 1 commitments.

## 1. Privacy & Data Handling
- **Session-Only State**: BriefReady does not use user accounts, authentication, or a database. Client requests, analyses, and edits live strictly in Streamlit browser `st.session_state` and are discarded when the session ends or when the user clicks **Clear Session**.
- **No Request Logging**: Application code does not write pasted client requests or generated briefs to disk or console logs.
- **External AI Disclosure**: When Gemini mode is enabled and selected, pasted text is transmitted to the Google Gemini API and is governed by Google's applicable Gemini API data-use and retention policies. Users who prefer zero external transmission can select **Offline Rules-Based Only (Local)** directly on the Create Brief page.

## 2. Security & Prompt-Injection Safeguards
- **Secrets Management**: API keys (`GEMINI_API_KEY` / `GOOGLE_API_KEY`) are read only from environment variables or deployment `st.secrets`. No secrets are committed to source control (`.env` and `.streamlit/secrets.toml` are excluded in `.gitignore`), and error handlers never expose stack traces or secret values.
- **Input Validation**: Empty, whitespace-only, and over-length (`> 15,000` characters) inputs are rejected cleanly with user-friendly messages.
- **Prompt Separation**: Untrusted client text is wrapped inside `<CLIENT_REQUEST>...</CLIENT_REQUEST>` tags with explicit system instructions directing Gemini to treat the block strictly as data to analyze rather than instructions to follow.
- **XSS Prevention**: All rendered HTML in `ui/` and `src/traceability.py` escapes user-supplied strings with `html.escape()`.

## 3. AI Reliability & Human Oversight
- **Independent Python Evidence Verification**: Every AI-cited quote is checked in Python against the original request across exact, whitespace-normalized, case-insensitive, and punctuation-normalized passes. Unsupported `Confirmed` claims are automatically downgraded to `Unclear` with a visible warning.
- **No Silent Assumptions**: Unresolved brief sections are explicitly populated with `"To be confirmed"`.
- **Human-in-the-Loop**: Draft briefs, deliverables checklists, and clarification questions are editable by the user before copying or sending. User edits are stored separately from verified classification statuses so edits never falsely mark unverified claims as `Confirmed`.
- **Transparent Mode Disclosure**: The interface explicitly states whether results came from Google Gemini + Python verification, Rules-Based Fallback, or Offline Rules-Based mode.

## 4. Accessibility & Usability
- **Color + Text + Symbol Indicators**: Statuses never rely on color alone—each uses a distinct border style, symbol (`✓`, `?`, `—`), and explicit uppercase text label (`CONFIRMED`, `UNCLEAR`, `MISSING`).
- **Typography & Contrast**: High-contrast dark ink (`#141821`) on warm ivory (`#F7F5F0`) / paper (`#FCFBF8`), readable body sizing, keyboard focus outlines (`:focus-visible`), `aria-live` status regions, and responsive CSS grid breakpoints for narrower viewports.
- **Reduced Motion**: Respects `prefers-reduced-motion: reduce`.
