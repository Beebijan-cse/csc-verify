# CSC Verify

**Verify Before You Submit.**

CSC Verify is a lightweight, transparent pre-submission verification assistant built for Common Service Centre (CSC) operators in India. It helps operators compare application form entries against manually recorded supporting-document information, spot discrepancies or missing documents, record human review decisions, and export a printable verification summary before proceeding to official submission.

---

## Problem Statement

When preparing citizen service applications, application details often differ from supporting documents (such as shortened names, spelling variations, or mismatched dates of birth), and required supporting documents may be missing or unreadable. Without a structured pre-submission check, these issues can cause avoidable application errors, rejections, and repeated citizen visits.

## Solution

CSC Verify provides a guided, field-by-field consistency check between an application and its supporting documents before submission:

1. Compares applicant fields (name, date of birth, address) against supporting documents (`identity_document`, `address_proof`).
2. Flags each check clearly as `matched`, `mismatch`, `missing`, or `unreadable`.
3. Requires explicit human-in-the-loop review decisions (`resolved` or `reviewed`, with `unreadable` flags restricted to `reviewed` only).
4. Enforces a submission-readiness gate (`can_generate_summary`) before generating an on-screen summary and downloadable PDF report.

---

## Key Features

- **Explainable Field-by-Field Verification (`rules.py`)**:
  - Case-insensitive and extra-whitespace-tolerant name matching (while strictly flagging abbreviations like `"Test A."` vs `"Test Applicant"` as mismatches).
  - Date-of-birth comparison across common date formats (`YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY/MM/DD`).
  - Automatic detection of missing required documents and empty/`None` (`unreadable`) values.
  - Original applicant values are never mutated or auto-corrected.
- **Human-in-the-Loop Review & Readiness Gate**:
  - `matched` flags require no manual review.
  - `mismatch` and `missing` flags can be marked `resolved` or `reviewed`, with optional operator notes.
  - `unreadable` flags can **only** be marked `reviewed` (never `resolved`).
  - Summary and PDF generation are unlocked only when `can_generate_summary(flags, reviews)` returns `True`.
- **Accessible Streamlit Interface (`app.py`)**:
  - Clean high-contrast public-service palette and mobile-responsive layout.
  - Built-in synthetic demo cases (`clean_case.json` and `name_mismatch_case.json`) plus a **Voice-First & Manual New Case Entry** workflow.
- **Printable PDF Report (`report.py`)**:
  - Built with `fpdf2`, including case metadata, service name, check counts, operator review decisions, review notes, field-by-field breakdown, and responsible-use disclaimer.
- **Voice-First Multilingual Dictation (`voice_input.py`)**:
  - Uses Streamlit's bidirectional `st.components.v2.component` with the browser-native Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) so recognized speech transfers automatically into Python `st.session_state` without copy-pasting.
  - Supports selecting among 22 Indian and international BCP-47 languages before dictation, preserves original script, and requires operator review and confirmation before verification (no paid/external AI APIs, with full manual typing fallback).

## What Makes CSC Verify Different

- **Transparent, rule-based checking** rather than opaque black-box scoring.
- **No automatic alteration** of citizen or application data.
- **Explicit human review gate** that distinguishes resolved issues from reviewed-only/unreadable items.
- **Printable pre-submission audit trail** via PDF export.

---

## Architecture

- `rules.py`: Pure Python verification engine and review-decision logic (zero UI/Streamlit dependencies).
- `app.py`: Streamlit user interface, navigation, session state, and readiness workflow.
- `report.py`: `fpdf2` PDF report builder gated by `rules.can_generate_summary()`.
- `voice_input.py`: Bidirectional Web Speech API component (`st.components.v2.component`) for automatic voice-to-Streamlit transfer, deterministic transcript parser, and manual typing fallback.
- `sample_data/`: Synthetic demo JSON cases (`clean_case.json`, `name_mismatch_case.json`).
- `tests/`: Automated `pytest` suites (`test_rules.py`, `test_report.py`, `test_voice_input.py`).

## Technology Stack

- **Language:** Python 3.12+
- **Web UI:** Streamlit (`streamlit==1.67.0`)
- **PDF Generation:** `fpdf2` (`fpdf2==2.9.0`)
- **Testing:** `pytest` (`pytest==9.2.0`)
- **Browser Dictation:** Web Speech API (browser-native via Streamlit v2 bidirectional component)
- **Containerization:** Docker & Docker Compose

## Project Structure

```text
csc-verify/
├── .streamlit/
│   └── config.toml
├── sample_data/
│   ├── clean_case.json
│   └── name_mismatch_case.json
├── tests/
│   ├── test_report.py
│   ├── test_rules.py
│   └── test_voice_input.py
├── .dockerignore
├── .gitignore
├── app.py
├── docker-compose.yml
├── Dockerfile
├── README.md
├── report.py
├── requirements.txt
├── rules.py
└── voice_input.py
```

---

## Installation & Local Startup

```bash
git clone https://github.com/Beebijan-cse/csc-verify.git
cd csc-verify
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## Docker Instructions

```bash
docker compose up --build
```

Then open `http://localhost:8501`.

To stop the container:

```bash
docker compose down
```

---

## Voice-First Multilingual Workflow & Browser Compatibility

1. Open **Start voice / new case** from the Welcome screen.
2. Select a spoken language and dictation target (`Full applicant details`, `Applicant name only`, `Date of birth only`, or `Address only`).
3. Click **Start Speaking** and grant browser microphone permission.
4. Speak applicant details; recognized speech transfers automatically from JavaScript into Streamlit Python `st.session_state` (no copy-pasting required).
5. Review and edit the recognized transcript (original script is preserved) and verify the extracted structured fields (`Applicant full name`, `Date of birth`, `Address`).
6. Record supporting document details separately, check the explicit confirmation checkbox, and click **Verify Confirmed Case**.

### Browser & Microphone Requirements
- **Recommended Browsers:** Google Chrome or Microsoft Edge (desktop or Android) with active internet access for browser speech-service recognition.
- **Security Requirement:** Browser microphone Web Speech API requires `https://` (such as Streamlit Community Cloud) or `http://localhost`.
- **Manual Fallback:** All applicant and supporting-document fields remain editable via keyboard at all times if Web Speech API is unsupported, offline, or denied microphone access.

### Language Support Status
- **Configured in selector (22 BCP-47 tags):** `en-IN`, `kn-IN`, `hi-IN`, `te-IN`, `ta-IN`, `ml-IN`, `mr-IN`, `bn-IN`, `gu-IN`, `pa-Guru-IN`, `ur-IN`, `ne-NP`, `or-IN`, `as-IN`, `en-US`, `en-GB`, `ar-SA`, `fr-FR`, `de-DE`, `es-ES`, `ja-JP`, `zh-CN`.
- **Transcript parsing & script preservation tested:** English (`en-IN`), Kannada (`kn-IN`), Hindi (`hi-IN`), and Tamil (`ta-IN`) via automated tests and/or manual browser verification.
- **Live microphone recognition status:** Depends on each visitor's browser/OS speech engine and network access; live spoken audio has **not** yet been tested in an interactive microphone-enabled Chrome/Edge session (automated headless Chromium returned a `network` speech-service error).

---

## Testing Instructions

Run the full automated test suite:

```bash
python -m pytest -v
```

---

## Streamlit Community Cloud Deployment

1. Push the repository to GitHub (`Beebijan-cse/csc-verify`, branch `main`).
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with your GitHub account.
3. Click **New app** and select:
   - **Repository:** `Beebijan-cse/csc-verify`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Click **Deploy**. No secrets, environment variables, or local-only file paths are required.

---

## Limitations

- **No OCR / Document Parsing:** Supporting document values are entered manually or loaded from synthetic JSON files; CSC Verify does not extract text from uploaded images or PDFs.
- **Voice Input Engine Support:** Browser-native Web Speech API recognition depends on browser compatibility (for example Chrome or Edge), microphone hardware/permission, and the user's browser/OS speech engine support for the chosen language tag. Unsupported browsers or languages display a clear fallback message, and operators can always type manually. Speech never auto-submits or auto-verifies.
- **UI Labels Language:** Form fields and interface chrome are currently in English while spoken voice recognition supports 22 BCP-47 language tags.
- **Synthetic Demo Data:** Included cases are synthetic test records for demonstration.

---

## Responsible-Use Disclaimer

CSC Verify performs preliminary information consistency checks only.

It does **not**:
- Authenticate Aadhaar or any government ID.
- Certify document authenticity.
- Determine official scheme or service eligibility.
- Guarantee government approval.
- Submit applications to government portals.
- Automatically correct applicant information.

Operators must inspect original physical or official documents and complete the official submission process separately. Use synthetic demo data only.
