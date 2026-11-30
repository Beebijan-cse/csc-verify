import json
from pathlib import Path

import pytest

import report
import rules

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"


def load_sample_case(filename):
    with open(SAMPLE_DATA_DIR / filename, "r", encoding="utf-8") as handle:
        return json.load(handle)


def test_pdf_blocked_when_unresolved_flags_exist():
    case = load_sample_case("name_mismatch_case.json")
    flags = rules.verify_case(case)

    with pytest.raises(ValueError):
        report.generate_verification_pdf(flags, {}, case_data=case, case_name="Mismatch Case")


def test_pdf_generation_clean_case():
    case = load_sample_case("clean_case.json")
    flags = rules.verify_case(case)

    pdf_bytes = report.generate_verification_pdf(
        flags=flags,
        reviews={},
        case_data=case,
        case_name="Clean Demo Case",
        service_name="Income Certificate (Demo)",
    )

    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 500


def test_pdf_generation_after_valid_reviews_and_notes():
    case = load_sample_case("name_mismatch_case.json")
    flags = rules.verify_case(case)
    name_flag = next(f for f in flags if f["id"] == "identity_document_name")
    addr_flag = next(f for f in flags if f["id"] == "document_address_proof")

    reviews = rules.set_review_decision(
        {}, name_flag, "resolved", note="Applicant confirmed full name"
    )
    reviews = rules.set_review_decision(
        reviews, addr_flag, "reviewed", note="Requested address proof"
    )

    summary = report.compute_report_summary(
        case_data=case,
        flags=flags,
        reviews=reviews,
        case_name="Name Mismatch Demo Case",
        service_name="Residence Certificate (Demo)",
    )
    assert summary["mismatch_checks"] == 1
    assert summary["missing_checks"] == 1
    assert summary["resolved_count"] == 1
    assert summary["reviewed_count"] == 1
    assert summary["unresolved_count"] == 0

    pdf_bytes = report.generate_verification_pdf(
        flags=flags,
        reviews=reviews,
        case_data=case,
        case_name="Name Mismatch Demo Case",
        service_name="Residence Certificate (Demo)",
    )
    assert pdf_bytes.startswith(b"%PDF-")


def test_pdf_generation_empty_flags_and_unicode_safe():
    pdf_bytes = report.generate_verification_pdf(
        flags=[],
        reviews={},
        case_data={"case_id": "empty—case", "service_name": "Demo ✓"},
        case_name="Empty Flags Case",
    )
    assert pdf_bytes.startswith(b"%PDF-")

    unreadable_case = {
        "case_id": "unicode_case",
        "application": {"name": "Test — Applicant", "dob": ""},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "Test — Applicant",
                "dob": "1998-05-14",
            }
        },
    }
    flags = rules.verify_case(unreadable_case)
    dob_flag = next(f for f in flags if f["id"] == "identity_document_dob")
    reviews = rules.set_review_decision({}, dob_flag, "reviewed", note="Checked scan — okay")

    unreadable_pdf = report.generate_verification_pdf(
        flags=flags,
        reviews=reviews,
        case_data=unreadable_case,
        case_name="Unreadable Case",
    )
    assert unreadable_pdf.startswith(b"%PDF-")


def test_pdf_handles_long_unbroken_strings_and_non_latin_script_notice():
    long_case = {
        "case_id": "X" * 110,
        "service_name": "Demo Service",
        "application": {"name": "ಪರೀಕ್ಷಾ ಅರ್ಜಿದಾರ", "dob": "1998-05-14"},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "A" * 110,
                "dob": "1998-05-14",
            }
        },
    }
    flags = rules.verify_case(long_case)
    name_flag = next(f for f in flags if f["id"] == "identity_document_name")
    reviews = rules.set_review_decision({}, name_flag, "reviewed", note="Non-Latin script verified on screen")

    assert report._contains_non_latin1(flags, reviews, case_data=long_case) is True
    pdf_bytes = report.generate_verification_pdf(
        flags=flags,
        reviews=reviews,
        case_data=long_case,
        case_name="Long & Kannada Case",
    )
    assert pdf_bytes.startswith(b"%PDF-")
