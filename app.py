"""CSC Verify — Stage 2 Streamlit User Interface.

A simple, accessible pre-submission verification assistant for Common Service
Centre (CSC) operators. All verification and review-decision logic lives in
rules.py.
"""

from datetime import datetime
import html
import json
from pathlib import Path
import re

import streamlit as st

import report
import rules
import voice_input

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"

DISCLAIMER_TEXT = (
    "CSC Verify performs preliminary information consistency checks only. "
    "It does not authenticate documents, determine eligibility, submit applications "
    "or guarantee government approval. The operator must verify original documents "
    "and complete the official submission process."
)

FIELD_LABELS = {
    "identity_document": "Identity Document",
    "identity_document.name": "Identity Document — Name",
    "identity_document.dob": "Identity Document — Date of Birth",
    "address_proof": "Address Proof",
    "address_proof.name": "Address Proof — Name",
    "address_proof.dob": "Address Proof — Date of Birth",
    "address_proof.address": "Address Proof — Address",
    "application.name": "Application Form — Name",
    "application.dob": "Application Form — Date of Birth",
}

STATUS_STYLES = {
    "matched": {
        "label": "✓ MATCHED",
        "bg": "#E9F7EF",
        "fg": "#198754",
        "border": "#A9DFBF",
    },
    "mismatch": {
        "label": "▲ MISMATCH",
        "bg": "#FEF5E7",
        "fg": "#B4690E",
        "border": "#F5CBA7",
    },
    "missing": {
        "label": "✕ MISSING",
        "bg": "#FDEDEC",
        "fg": "#C74747",
        "border": "#F5B7B1",
    },
    "unreadable": {
        "label": "? UNREADABLE — Manual review required",
        "bg": "#F2F4F7",
        "fg": "#475467",
        "border": "#D0D5DD",
    },
}


def inject_styles():
    """Apply clean, accessible, responsive styling using the CSC Verify palette."""
    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
                         "Helvetica Neue", Arial, sans-serif;
            color: #202B3C;
        }
        .stApp {
            background-color: #F6F8FB;
        }
        .block-container {
            max-width: 920px;
            padding-top: 3.75rem;
            padding-bottom: 3rem;
        }
        /* Compact top brand header */
        .csc-header {
            background-color: #173B63;
            color: #FFFFFF;
            border-radius: 12px;
            padding: 1.1rem 1.4rem;
            margin-bottom: 1.25rem;
        }
        .csc-header-title {
            font-size: 1.4rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            margin: 0;
            color: #FFFFFF;
        }
        .csc-header-tagline {
            font-size: 0.98rem;
            margin: 0.2rem 0 0 0;
            color: #E2EBF5;
        }
        .csc-demo-pill {
            display: inline-block;
            margin-top: 0.55rem;
            background-color: rgba(255, 255, 255, 0.16);
            color: #FFFFFF;
            border: 1px solid rgba(255, 255, 255, 0.3);
            border-radius: 999px;
            padding: 0.18rem 0.7rem;
            font-size: 0.8rem;
            font-weight: 600;
        }
        /* Welcome & surface cards */
        .csc-card {
            background-color: #FFFFFF;
            border: 1px solid #D9E2EC;
            border-radius: 12px;
            padding: 1.2rem 1.25rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 1px 3px rgba(23, 59, 99, 0.06);
        }
        .csc-card-muted {
            background-color: #F8FAFC;
            border: 1px dashed #CBD5E1;
            border-radius: 12px;
            padding: 1.2rem 1.25rem;
            margin-bottom: 0.75rem;
        }
        .csc-card-title {
            font-size: 1.08rem;
            font-weight: 700;
            color: #173B63;
            margin: 0 0 0.4rem 0;
        }
        .csc-card-desc {
            font-size: 0.95rem;
            line-height: 1.5;
            color: #475467;
            margin: 0;
        }
        /* Compact metric strip */
        .csc-metric-box {
            background-color: #FFFFFF;
            border: 1px solid #D9E2EC;
            border-radius: 10px;
            padding: 0.75rem 0.9rem;
            text-align: left;
            margin-bottom: 0.5rem;
        }
        .csc-metric-label {
            font-size: 0.82rem;
            font-weight: 600;
            color: #667085;
            margin-bottom: 0.15rem;
        }
        .csc-metric-value {
            font-size: 1.35rem;
            font-weight: 700;
            color: #173B63;
            line-height: 1.2;
        }
        /* Individual flag cards */
        .csc-flag-card {
            background-color: #FFFFFF;
            border: 1px solid #D9E2EC;
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            margin-top: 0.9rem;
            margin-bottom: 0.5rem;
            box-shadow: 0 1px 3px rgba(23, 59, 99, 0.05);
        }
        .csc-flag-top {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            margin-bottom: 0.85rem;
        }
        .csc-flag-field {
            font-size: 1.08rem;
            font-weight: 700;
            color: #173B63;
        }
        .csc-status-badge {
            display: inline-block;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.02em;
        }
        .csc-compare-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 0.75rem;
            margin-bottom: 0.85rem;
        }
        .csc-value-box {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.7rem 0.85rem;
        }
        .csc-value-label {
            font-size: 0.8rem;
            font-weight: 600;
            color: #667085;
            margin-bottom: 0.2rem;
        }
        .csc-value-text {
            font-size: 1rem;
            font-weight: 600;
            color: #202B3C;
            word-break: break-word;
        }
        .csc-detail-line {
            font-size: 0.95rem;
            line-height: 1.5;
            margin: 0.3rem 0;
            color: #202B3C;
        }
        .csc-review-pill {
            display: inline-block;
            background-color: #EAF2FB;
            color: #173B63;
            border: 1px solid #B8D4F2;
            border-radius: 999px;
            padding: 0.2rem 0.7rem;
            font-size: 0.84rem;
            font-weight: 700;
            margin-bottom: 0.45rem;
        }
        /* Summary section */
        .csc-summary-box {
            background-color: #FFFFFF;
            border: 2px solid #2563A6;
            border-radius: 12px;
            padding: 1.35rem 1.4rem;
            margin-top: 1rem;
        }
        .csc-disclaimer {
            background-color: #FEF5E7;
            border: 1px solid #F5CBA7;
            border-radius: 10px;
            padding: 0.9rem 1rem;
            margin-top: 1rem;
            font-size: 0.92rem;
            line-height: 1.5;
            color: #202B3C;
        }
        /* Large, touch-friendly buttons */
        div.stButton > button {
            min-height: 46px;
            font-size: 0.98rem;
            font-weight: 600;
            border-radius: 10px;
        }
        /* Mobile responsiveness */
        @media (max-width: 768px) {
            .block-container {
                padding-left: 0.85rem;
                padding-right: 0.85rem;
                padding-top: 3.5rem;
            }
            .csc-summary-box {
                padding: 1rem;
                overflow-x: hidden;
            }
            .csc-compare-grid {
                grid-template-columns: 1fr;
            }
            [data-testid="stHorizontalBlock"] {
                flex-direction: column !important;
                gap: 0.65rem !important;
            }
            [data-testid="column"] {
                width: 100% !important;
                flex: 1 1 100% !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state():
    """Initialize required Streamlit session state keys cleanly."""
    default_lang = voice_input.SUPPORTED_VOICE_LANGUAGES[0]["label"]
    defaults = {
        "view_mode": "welcome",
        "selected_case_name": None,
        "selected_case_data": None,
        "flags": [],
        "reviews": {},
        "show_summary": False,
        "load_error": None,
        "review_error": None,
        "language_choice": "English (UI)",
        "voice_lang_label": default_lang,
        "voice_mode": "full",
        "voice_transcript": "",
        "voice_status_msg": "",
        "voice_error_msg": "",
        "last_speech_id": None,
        "new_case_id": "custom_demo_case",
        "new_service_name": "Income Certificate (Demo)",
        "new_app_name": "",
        "new_app_dob": "",
        "new_app_address": "",
        "new_id_available": True,
        "new_id_name": "Test Applicant",
        "new_id_dob": "1998-05-14",
        "new_addr_available": True,
        "new_addr_name": "Test Applicant",
        "new_addr_address": "12 MG Road, Bengaluru",
        "new_case_confirmed": False,
    }
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value


def load_case_file(filename, display_name):
    """Safely load a sample case JSON file and verify it with rules.verify_case."""
    file_path = SAMPLE_DATA_DIR / filename
    try:
        raw_text = file_path.read_text(encoding="utf-8")
        case_data = json.loads(raw_text)
    except FileNotFoundError:
        st.session_state.load_error = f"Sample file '{filename}' could not be found."
        return
    except json.JSONDecodeError:
        st.session_state.load_error = f"Sample file '{filename}' contains invalid JSON."
        return
    except OSError as exc:
        st.session_state.load_error = f"Could not open '{filename}': {exc}"
        return

    st.session_state.view_mode = "workspace"
    st.session_state.selected_case_name = display_name
    st.session_state.selected_case_data = case_data
    st.session_state.flags = rules.verify_case(case_data)
    st.session_state.reviews = {}
    st.session_state.show_summary = False
    st.session_state.load_error = None
    st.session_state.review_error = None


def start_custom_case(case_data, display_name):
    """Start verification workspace from a manually entered synthetic case."""
    st.session_state.view_mode = "workspace"
    st.session_state.selected_case_name = display_name
    st.session_state.selected_case_data = case_data
    st.session_state.flags = rules.verify_case(case_data)
    st.session_state.reviews = {}
    st.session_state.show_summary = False
    st.session_state.load_error = None
    st.session_state.review_error = None


def _clear_new_case_fields():
    """Reset custom case and voice entry session state fields cleanly."""
    st.session_state.voice_transcript = ""
    st.session_state.voice_status_msg = ""
    st.session_state.voice_error_msg = ""
    st.session_state.last_speech_id = None
    st.session_state.new_case_id = "custom_demo_case"
    st.session_state.new_service_name = "Income Certificate (Demo)"
    st.session_state.new_app_name = ""
    st.session_state.new_app_dob = ""
    st.session_state.new_app_address = ""
    st.session_state.new_id_available = True
    st.session_state.new_id_name = "Test Applicant"
    st.session_state.new_id_dob = "1998-05-14"
    st.session_state.new_addr_available = True
    st.session_state.new_addr_name = "Test Applicant"
    st.session_state.new_addr_address = "12 MG Road, Bengaluru"
    st.session_state.new_case_confirmed = False


def reset_to_welcome():
    """Return to the welcome screen and clear active case state."""
    st.session_state.view_mode = "welcome"
    st.session_state.selected_case_name = None
    st.session_state.selected_case_data = None
    st.session_state.flags = []
    st.session_state.reviews = {}
    st.session_state.show_summary = False
    st.session_state.load_error = None
    st.session_state.review_error = None
    _clear_new_case_fields()


def format_field_name(field):
    """Convert internal field key into a clear label for operators."""
    if field in FIELD_LABELS:
        return FIELD_LABELS[field]
    return field.replace("_", " ").replace(".", " — ").title()


def format_display_values(flag):
    """Return readable application and document values without inventing data."""
    status = flag["status"]
    app_val = flag["application_value"]
    doc_val = flag["document_value"]

    if app_val is None or (isinstance(app_val, str) and app_val.strip() == ""):
        app_display = "Empty / Could not be read"
    else:
        app_display = str(app_val)

    if status == "missing":
        doc_display = "Document was not provided"
    elif doc_val is None or (isinstance(doc_val, str) and doc_val.strip() == ""):
        doc_display = "Could not be checked (empty or unreadable)"
    else:
        doc_display = str(doc_val)

    return app_display, doc_display


def calculate_counts(flags, reviews):
    """Compute status and review progress counts using rules.py helpers."""
    total_checks = len(flags)
    matched_count = sum(1 for flag in flags if flag["status"] == "matched")
    needs_review_count = sum(
        1 for flag in flags if flag["status"] in ("mismatch", "missing")
    )
    unreadable_count = sum(1 for flag in flags if flag["status"] == "unreadable")

    resolved_count = 0
    reviewed_count = 0
    for flag in flags:
        if flag["status"] == "matched":
            continue
        decision = rules.get_review_decision(reviews, flag["id"])
        if decision == "resolved" and flag["status"] in ("mismatch", "missing"):
            resolved_count += 1
        elif decision == "reviewed":
            reviewed_count += 1

    remaining_flags = rules.unresolved_flags(flags, reviews)
    unresolved_count = len(remaining_flags)

    return {
        "total": total_checks,
        "matched": matched_count,
        "needs_review": needs_review_count,
        "unreadable": unreadable_count,
        "resolved": resolved_count,
        "reviewed": reviewed_count,
        "unresolved": unresolved_count,
    }


def render_header():
    """Render the compact application header and language placeholder."""
    col_brand, col_lang = st.columns([3, 1.3], vertical_alignment="center")
    with col_brand:
        st.markdown(
            """
            <div class="csc-header">
                <p class="csc-header-title">CSC VERIFY</p>
                <p class="csc-header-tagline">Verify before you submit.</p>
                <span class="csc-demo-pill">Synthetic demo data only</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_lang:
        language = st.selectbox(
            "UI Language",
            options=[
                "English (UI)",
                "Multilingual voice input supported (22 languages)",
            ],
            key="language_choice",
            help="UI labels are in English. Voice dictation supports Indian and international languages.",
        )
        if language != "English (UI)":
            st.caption("UI labels stay in English. Choose any spoken language inside New Case & Voice.")


def render_welcome_screen():
    """Render the welcome screen with three clear action cards."""
    st.markdown("## Let's verify your application.")
    st.write("Check application details against supporting documents before submission.")
    st.markdown("### What would you like to do?")

    if st.session_state.load_error:
        st.error(st.session_state.load_error)

    col1, col2, col3 = st.columns(3, gap="medium")

    with col1:
        st.markdown(
            """
            <div class="csc-card">
                <p class="csc-card-title">1. Clean Demo Case</p>
                <p class="csc-card-desc">
                    Explore an application where all available details match.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Try clean case", key="btn_clean_case", type="primary", use_container_width=True):
            load_case_file("clean_case.json", "Clean Demo Case")
            st.rerun()

    with col2:
        st.markdown(
            """
            <div class="csc-card">
                <p class="csc-card-title">2. Name Mismatch Demo Case</p>
                <p class="csc-card-desc">
                    See how CSC Verify identifies differences and missing documents.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Try mismatch case", key="btn_mismatch_case", type="primary", use_container_width=True):
            load_case_file("name_mismatch_case.json", "Name Mismatch Demo Case")
            st.rerun()

    with col3:
        st.markdown(
            """
            <div class="csc-card">
                <p class="csc-card-title">3. Voice &amp; New Case Entry</p>
                <p class="csc-card-desc">
                    Speak applicant details in your language with automatic transfer, or type manually.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Start voice / new case", key="btn_new_case", type="secondary", use_container_width=True):
            st.session_state.view_mode = "new_case"
            st.session_state.load_error = None
            st.rerun()


def _apply_transcript_to_fields(transcript_text, mode):
    """Parse transcript and populate structured applicant session fields."""
    parsed = voice_input.parse_transcript_to_applicant_details(transcript_text, mode=mode)
    if "name" in parsed:
        st.session_state.new_app_name = parsed["name"]
    if "dob" in parsed:
        st.session_state.new_app_dob = parsed["dob"]
    if "address" in parsed:
        st.session_state.new_app_address = parsed["address"]
    st.session_state.new_case_confirmed = False


def _on_apply_edited_transcript():
    """Callback to re-extract structured fields from the edited transcript."""
    _apply_transcript_to_fields(
        st.session_state.voice_transcript,
        st.session_state.voice_mode,
    )


def render_new_case_entry():
    """Render voice-first multilingual case entry with review, confirmation, and manual fallback."""
    top_col1, top_col2 = st.columns([3, 1.2], vertical_alignment="center")
    with top_col1:
        st.markdown("## Enter new synthetic case (Voice-First)")
        st.write(
            "Speak applicant details in your preferred language, review the transcript, "
            "confirm structured fields, and record supporting document values."
        )
    with top_col2:
        if st.button("← Back to cases", key="btn_new_case_back", use_container_width=True):
            reset_to_welcome()
            st.rerun()

    st.info("Use synthetic demo data only. Do not enter real citizen information.")

    # Step 1: Select language and dictation mode before starting voice input
    st.markdown("### 1. Choose spoken language and dictation mode")
    lang_options = voice_input.get_language_options()
    lang_labels = [entry["label"] for entry in lang_options]
    lang_by_label = {entry["label"]: entry for entry in lang_options}

    sel_col1, sel_col2 = st.columns(2)
    with sel_col1:
        selected_lang_label = st.selectbox(
            "Spoken language for voice recognition",
            options=lang_labels,
            key="voice_lang_label",
            help="Uses browser Web Speech API recognition for the selected BCP-47 language tag.",
        )
    with sel_col2:
        mode_keys = list(voice_input.DICTATION_MODES.keys())
        selected_mode = st.selectbox(
            "Dictation target",
            options=mode_keys,
            format_func=lambda k: voice_input.DICTATION_MODES[k],
            key="voice_mode",
        )

    selected_lang = lang_by_label[selected_lang_label]

    # Step 2: Real browser microphone capture -> automatic transfer to Python session state
    st.markdown("### 2. Speak applicant details (or type manually below)")
    st.caption(
        "Voice recognition depends on your browser's speech engine support for the chosen language. "
        "Original script is preserved. Recognized speech transfers automatically into the fields below."
    )
    speech_payload = voice_input.render_voice_capture(
        lang_code=selected_lang["code"],
        lang_label=selected_lang["label"],
        mode=selected_mode,
    )

    if isinstance(speech_payload, dict):
        payload_id = speech_payload.get("id")
        if payload_id and payload_id != st.session_state.last_speech_id:
            st.session_state.last_speech_id = payload_id
            payload_status = speech_payload.get("status")
            if payload_status == "recognized":
                recognized_text = (speech_payload.get("transcript") or "").strip()
                st.session_state.voice_transcript = recognized_text
                st.session_state.voice_error_msg = ""
                st.session_state.voice_status_msg = (
                    f"Transferred transcript ({selected_lang['code']}) into review box and extracted fields."
                )
                _apply_transcript_to_fields(recognized_text, speech_payload.get("mode", selected_mode))
            elif payload_status in ("error", "unsupported"):
                st.session_state.voice_status_msg = ""
                st.session_state.voice_error_msg = speech_payload.get(
                    "message",
                    "Voice recognition unavailable. Please enter details manually below.",
                )

    if st.session_state.voice_status_msg:
        st.success(st.session_state.voice_status_msg)
    if st.session_state.voice_error_msg:
        st.warning(st.session_state.voice_error_msg)

    # Step 3: Review & edit transcript
    st.markdown("### 3. Review and edit recognized transcript")
    st.text_area(
        "Recognized transcript (original script preserved — edit freely before applying)",
        key="voice_transcript",
        height=90,
        placeholder=(
            "Example (English): Name Test Applicant date of birth 1998-05-14 address 12 MG Road Bengaluru\n"
            "Or switch Dictation target above to speak Name, Date of birth, or Address individually."
        ),
    )
    act_col1, act_col2 = st.columns([3, 1.2])
    with act_col1:
        st.button(
            "Extract structured fields from transcript",
            key="btn_extract_transcript",
            on_click=_on_apply_edited_transcript,
            use_container_width=True,
        )
    with act_col2:
        st.button(
            "Clear form",
            key="btn_clear_new_case",
            on_click=_clear_new_case_fields,
            use_container_width=True,
        )

    # Step 4: Confirm structured applicant details & enter supporting document details
    st.markdown("### 4. Confirm structured applicant & document details")
    col_meta1, col_meta2 = st.columns(2)
    with col_meta1:
        case_id_input = st.text_input("Synthetic case ID", key="new_case_id")
    with col_meta2:
        service_name_input = st.text_input("Service name", key="new_service_name")

    col_app1, col_app2 = st.columns(2)
    with col_app1:
        app_name = st.text_input(
            "Applicant full name",
            key="new_app_name",
            placeholder="Spoken or typed applicant name",
        )
    with col_app2:
        app_dob = st.text_input(
            "Applicant date of birth (YYYY-MM-DD)",
            key="new_app_dob",
            placeholder="YYYY-MM-DD",
        )
    app_address = st.text_input(
        "Applicant address",
        key="new_app_address",
        placeholder="Spoken or typed address",
    )

    st.markdown("#### Supporting documents (recorded from physical/supporting documents)")
    id_available = st.checkbox("Identity document is available", key="new_id_available")
    col_id1, col_id2 = st.columns(2)
    with col_id1:
        id_name = st.text_input("Identity document — Name", key="new_id_name")
    with col_id2:
        id_dob = st.text_input("Identity document — Date of birth", key="new_id_dob")

    addr_available = st.checkbox("Address proof is available", key="new_addr_available")
    col_addr1, col_addr2 = st.columns(2)
    with col_addr1:
        addr_name = st.text_input("Address proof — Name", key="new_addr_name")
    with col_addr2:
        addr_address = st.text_input("Address proof — Address", key="new_addr_address")

    confirmed = st.checkbox(
        "I confirm I have reviewed the applicant details and supporting document entries before verification.",
        key="new_case_confirmed",
    )
    if not confirmed:
        st.caption("Please check the confirmation box above to enable verification.")

    if st.button(
        "Verify Confirmed Case",
        key="btn_verify_new_case",
        type="primary",
        disabled=not confirmed,
        use_container_width=True,
    ):
        documents = {
            "identity_document": (
                {"available": True, "name": id_name, "dob": id_dob}
                if id_available
                else {"available": False}
            ),
            "address_proof": (
                {"available": True, "name": addr_name, "address": addr_address}
                if addr_available
                else {"available": False}
            ),
        }
        clean_case_id = case_id_input.strip() or "custom_demo_case"
        clean_service = service_name_input.strip() or "General Citizen Service (Demo)"
        new_case = {
            "case_id": clean_case_id,
            "service_name": clean_service,
            "application": {
                "name": app_name,
                "dob": app_dob,
                "address": app_address,
            },
            "required_documents": ["identity_document", "address_proof"],
            "documents": documents,
        }
        start_custom_case(new_case, f"Custom Case ({clean_case_id})")
        st.rerun()


def render_compact_metrics(counts):
    """Display compact overview counts for the active case."""
    c1, c2, c3, c4 = st.columns(4)
    metrics = [
        ("Total checks", counts["total"]),
        ("Matched", counts["matched"]),
        ("Needs review", counts["needs_review"]),
        ("Unreadable", counts["unreadable"]),
    ]
    for col, (label, value) in zip((c1, c2, c3, c4), metrics):
        with col:
            st.markdown(
                f"""
                <div class="csc-metric-box">
                    <div class="csc-metric-label">{html.escape(label)}</div>
                    <div class="csc-metric-value">{value}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_flag_review_controls(flag):
    """Render accessible human-review actions for a single verification flag."""
    status = flag["status"]
    flag_id = flag["id"]

    if status == "matched":
        st.caption("No manual review required.")
        return

    current_decision = rules.get_review_decision(st.session_state.reviews, flag_id)
    if current_decision:
        decision_label = current_decision.capitalize()
        st.markdown(
            f'<span class="csc-review-pill">Recorded decision: {html.escape(decision_label)}</span>',
            unsafe_allow_html=True,
        )
    else:
        st.caption("Current decision: Not checked yet")

    st.markdown("**Have you checked this issue?**")

    existing_note = ""
    existing_entry = st.session_state.reviews.get(flag_id)
    if isinstance(existing_entry, dict):
        existing_note = existing_entry.get("note", "")

    operator_note = st.text_input(
        "Operator review note (optional)",
        value=existing_note,
        key=f"note_{flag_id}",
        placeholder="Example: Verified spelling against physical document",
    )
    if (
        flag_id in st.session_state.reviews
        and isinstance(st.session_state.reviews[flag_id], dict)
        and st.session_state.reviews[flag_id].get("note", "") != operator_note.strip()
    ):
        st.session_state.reviews[flag_id]["note"] = operator_note.strip()

    if status in ("mismatch", "missing"):
        st.caption(
            "Resolved: You checked the issue and addressed it outside CSC Verify.  |  "
            "Reviewed: You checked the issue, but it still needs attention or cannot be resolved automatically."
        )
        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            is_resolved = current_decision == "resolved"
            if st.button(
                "✓ Resolved" if is_resolved else "Resolved",
                key=f"resolve_{flag_id}",
                type="primary" if is_resolved else "secondary",
                use_container_width=True,
            ):
                try:
                    st.session_state.reviews = rules.set_review_decision(
                        st.session_state.reviews, flag, "resolved", note=operator_note
                    )
                    st.session_state.review_error = None
                    st.rerun()
                except ValueError as exc:
                    st.session_state.review_error = str(exc)
        with btn_col2:
            is_reviewed = current_decision == "reviewed"
            if st.button(
                "✓ Reviewed" if is_reviewed else "Reviewed",
                key=f"review_{flag_id}",
                type="primary" if is_reviewed else "secondary",
                use_container_width=True,
            ):
                try:
                    st.session_state.reviews = rules.set_review_decision(
                        st.session_state.reviews, flag, "reviewed", note=operator_note
                    )
                    st.session_state.review_error = None
                    st.rerun()
                except ValueError as exc:
                    st.session_state.review_error = str(exc)

    elif status == "unreadable":
        st.caption(
            "Reviewed: You checked the issue, but it still needs attention or cannot be resolved automatically. "
            "Unreadable information cannot be marked Resolved."
        )
        is_reviewed = current_decision == "reviewed"
        if st.button(
            "✓ Reviewed" if is_reviewed else "Reviewed",
            key=f"review_{flag_id}",
            type="primary" if is_reviewed else "secondary",
            use_container_width=True,
        ):
            try:
                st.session_state.reviews = rules.set_review_decision(
                    st.session_state.reviews, flag, "reviewed", note=operator_note
                )
                st.session_state.review_error = None
                st.rerun()
            except ValueError as exc:
                st.session_state.review_error = str(exc)


def render_flag_card(flag):
    """Render an individual verification flag and its review section."""
    status = flag["status"]
    badge = STATUS_STYLES.get(status, STATUS_STYLES["unreadable"])
    field_label = format_field_name(flag["field"])
    app_display, doc_display = format_display_values(flag)

    st.markdown(
        f"""
        <div class="csc-flag-card">
            <div class="csc-flag-top">
                <span class="csc-flag-field">{html.escape(field_label)}</span>
                <span class="csc-status-badge"
                      style="background-color: {badge['bg']};
                             color: {badge['fg']};
                             border: 1px solid {badge['border']};">
                    {html.escape(badge['label'])}
                </span>
            </div>
            <div class="csc-compare-grid">
                <div class="csc-value-box">
                    <div class="csc-value-label">Application information</div>
                    <div class="csc-value-text">{html.escape(app_display)}</div>
                </div>
                <div class="csc-value-box">
                    <div class="csc-value-label">Supporting document</div>
                    <div class="csc-value-text">{html.escape(doc_display)}</div>
                </div>
            </div>
            <p class="csc-detail-line"><strong>Reason:</strong> {html.escape(flag['reason'])}</p>
            <p class="csc-detail-line"><strong>Suggested action:</strong> {html.escape(flag['suggested_action'])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_flag_review_controls(flag)


def render_progress_and_readiness(flags, reviews, counts):
    """Render Resolved/Reviewed/Unresolved counts, progress bar, and summary gate."""
    st.markdown("---")
    st.markdown("### Review progress and readiness")

    r1, r2, r3 = st.columns(3)
    with r1:
        st.markdown(
            f"""
            <div class="csc-metric-box">
                <div class="csc-metric-label">Resolved</div>
                <div class="csc-metric-value" style="color: #198754;">{counts['resolved']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with r2:
        st.markdown(
            f"""
            <div class="csc-metric-box">
                <div class="csc-metric-label">Reviewed</div>
                <div class="csc-metric-value" style="color: #2563A6;">{counts['reviewed']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with r3:
        unresolved_color = "#C74747" if counts["unresolved"] > 0 else "#198754"
        st.markdown(
            f"""
            <div class="csc-metric-box">
                <div class="csc-metric-label">Unresolved</div>
                <div class="csc-metric-value" style="color: {unresolved_color};">{counts['unresolved']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    reviewable_total = counts["needs_review"] + counts["unreadable"]
    if reviewable_total == 0:
        progress_ratio = 1.0
    else:
        completed = reviewable_total - counts["unresolved"]
        progress_ratio = max(0.0, min(1.0, completed / reviewable_total))
    st.progress(progress_ratio)

    ready = rules.can_generate_summary(flags, reviews)
    if ready:
        st.success("**Review completed** — All verification flags have a recorded review decision.")
    else:
        st.warning(
            "**Not ready yet** — Please review the remaining issues before generating the summary."
        )

    if st.button(
        "Generate Verification Summary",
        key="btn_generate_summary",
        type="primary",
        disabled=not ready,
        use_container_width=True,
    ):
        st.session_state.show_summary = True


def render_summary_preview(case_name, flags, reviews, counts):
    """Render the on-screen pre-submission verification summary."""
    if not rules.can_generate_summary(flags, reviews):
        return

    case_data = st.session_state.selected_case_data or {}
    service_name = case_data.get("service_name") or "General Citizen Service (Synthetic Demo)"
    generated_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    rows_html = []
    for flag in flags:
        field_label = format_field_name(flag["field"])
        app_display, doc_display = format_display_values(flag)
        status_label = STATUS_STYLES.get(flag["status"], STATUS_STYLES["unreadable"])["label"]
        if flag["status"] == "matched":
            decision_text = "No review needed"
            note_text = "—"
        else:
            decision = rules.get_review_decision(reviews, flag["id"])
            decision_text = decision.capitalize() if decision else "Pending"
            entry = reviews.get(flag["id"]) if reviews else None
            raw_note = entry.get("note", "") if isinstance(entry, dict) else ""
            note_text = raw_note.strip() if isinstance(raw_note, str) and raw_note.strip() else "—"

        rows_html.append(
            "<tr>"
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0; font-weight: 600;">{html.escape(field_label)}</td>'
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0;">{html.escape(app_display)}</td>'
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0;">{html.escape(doc_display)}</td>'
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0;">{html.escape(status_label)}</td>'
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0;">{html.escape(decision_text)}</td>'
            f'<td style="padding: 0.5rem; border-bottom: 1px solid #E2E8F0;">{html.escape(note_text)}</td>'
            "</tr>"
        )

    table_body = (
        "".join(rows_html)
        if rows_html
        else '<tr><td colspan="6" style="padding: 0.75rem; color: #667085;">No verification flags to display.</td></tr>'
    )

    summary_html = (
        '<div class="csc-summary-box">'
        '<div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.5rem;">'
        '<h3 style="margin: 0; color: #173B63;">CSC Verify — Verification Summary</h3>'
        '<span style="background: #EAF2FB; color: #173B63; padding: 0.2rem 0.65rem; border-radius: 999px; font-size: 0.8rem; font-weight: 700;">Synthetic demo data only.</span>'
        '</div>'
        '<p style="margin: 0.6rem 0 0.2rem 0;"><strong>Product:</strong> CSC Verify</p>'
        f'<p style="margin: 0.2rem 0;"><strong>Case name:</strong> {html.escape(case_name)}</p>'
        f'<p style="margin: 0.2rem 0;"><strong>Service name:</strong> {html.escape(str(service_name))}</p>'
        f'<p style="margin: 0.2rem 0 0.8rem 0;"><strong>Generation date:</strong> {html.escape(generated_at)}</p>'
        '<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 0.5rem; margin-bottom: 1rem;">'
        f'<div class="csc-value-box"><div class="csc-value-label">Total checks</div><div class="csc-value-text">{counts["total"]}</div></div>'
        f'<div class="csc-value-box"><div class="csc-value-label">Matched checks</div><div class="csc-value-text">{counts["matched"]}</div></div>'
        f'<div class="csc-value-box"><div class="csc-value-label">Resolved issues</div><div class="csc-value-text">{counts["resolved"]}</div></div>'
        f'<div class="csc-value-box"><div class="csc-value-label">Reviewed issues</div><div class="csc-value-text">{counts["reviewed"]}</div></div>'
        f'<div class="csc-value-box"><div class="csc-value-label">Remaining unresolved</div><div class="csc-value-text">{counts["unresolved"]}</div></div>'
        '</div>'
        '<h4 style="margin: 0.6rem 0; color: #173B63;">Field-by-field status details</h4>'
        '<div style="width: 100%; max-width: 100%; overflow-x: auto;">'
        '<table style="width: 100%; border-collapse: collapse; font-size: 0.88rem; text-align: left; table-layout: auto;">'
        '<thead><tr style="background-color: #F6F8FB; color: #173B63;">'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Field</th>'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Application</th>'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Document</th>'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Status</th>'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Operator decision</th>'
        '<th style="padding: 0.5rem; border-bottom: 2px solid #D9E2EC;">Operator note</th>'
        '</tr></thead>'
        f'<tbody>{table_body}</tbody>'
        '</table></div>'
        f'<div class="csc-disclaimer"><strong>Important disclaimer:</strong> {html.escape(DISCLAIMER_TEXT)}</div>'
        '</div>'
    )
    st.markdown(summary_html, unsafe_allow_html=True)

    raw_case_id = str(case_data.get("case_id") or "synthetic_demo_case")
    safe_case_id = re.sub(r"[^A-Za-z0-9_-]+", "_", raw_case_id).strip("_") or "case"
    pdf_bytes = report.generate_verification_pdf(
        flags=flags,
        reviews=reviews,
        case_data=case_data,
        case_name=case_name,
        service_name=service_name,
    )
    st.download_button(
        label="Download Verification Report (PDF)",
        data=pdf_bytes,
        file_name=f"csc_verify_{safe_case_id}.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
        key="btn_download_pdf",
    )


def render_verification_workspace():
    """Render the active case verification workspace."""
    case_name = st.session_state.selected_case_name
    flags = st.session_state.flags
    reviews = st.session_state.reviews

    top_col1, top_col2 = st.columns([3, 1.2], vertical_alignment="center")
    with top_col1:
        st.markdown("## Review application details")
        st.write(
            f"**Active case:** {case_name} — Compare the information below with the original supporting documents."
        )
    with top_col2:
        if st.button("← New case / Reset", key="btn_back_home", use_container_width=True):
            reset_to_welcome()
            st.rerun()

    if st.session_state.review_error:
        st.error(st.session_state.review_error)

    counts = calculate_counts(flags, reviews)
    render_compact_metrics(counts)

    if not flags:
        st.info("No verification flags were generated for this case.")
    else:
        for flag in flags:
            render_flag_card(flag)

    render_progress_and_readiness(flags, reviews, counts)

    if st.session_state.show_summary:
        render_summary_preview(case_name, flags, reviews, counts)


def main():
    st.set_page_config(
        page_title="CSC Verify",
        page_icon="✓",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    init_session_state()
    inject_styles()
    render_header()

    if st.session_state.view_mode == "new_case":
        render_new_case_entry()
    elif st.session_state.selected_case_data is None:
        render_welcome_screen()
    else:
        render_verification_workspace()


if __name__ == "__main__":
    main()
