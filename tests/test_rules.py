import copy
import json
from pathlib import Path

import pytest

import rules

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
REQUIRED_FLAG_KEYS = {
    "id",
    "field",
    "status",
    "application_value",
    "document_value",
    "reason",
    "suggested_action",
}


def load_sample_case(filename):
    with open(SAMPLE_DATA_DIR / filename, "r", encoding="utf-8") as handle:
        return json.load(handle)


def test_rules_does_not_import_streamlit():
    source = (BASE_DIR / "rules.py").read_text(encoding="utf-8")
    assert "streamlit" not in source.lower()


def test_clean_case():
    case = load_sample_case("clean_case.json")
    original_case = copy.deepcopy(case)

    flags = rules.verify_case(case)

    assert len(flags) > 0
    for flag in flags:
        assert set(flag.keys()) == REQUIRED_FLAG_KEYS
        assert flag["status"] in rules.ALLOWED_STATUSES
        assert flag["status"] == "matched"

    assert rules.unresolved_flags(flags, {}) == []
    assert rules.can_generate_summary(flags, {}) is True
    assert case == original_case


def test_name_normalization_ignores_case_and_extra_spaces():
    case = {
        "application": {"name": "  test   APPLICANT ", "dob": "1998-05-14"},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "Test Applicant",
                "dob": " 1998-05-14 ",
            }
        },
    }
    original_case = copy.deepcopy(case)

    flags = rules.verify_case(case)
    name_flag = next(flag for flag in flags if flag["id"] == "identity_document_name")

    assert name_flag["status"] == "matched"
    # Original values must remain intact and never be auto-corrected.
    assert name_flag["application_value"] == "  test   APPLICANT "
    assert name_flag["document_value"] == "Test Applicant"
    assert case == original_case


def test_name_mismatch():
    case = load_sample_case("name_mismatch_case.json")
    original_case = copy.deepcopy(case)

    flags = rules.verify_case(case)
    name_flag = next(flag for flag in flags if flag["id"] == "identity_document_name")

    assert name_flag["status"] == "mismatch"
    assert name_flag["application_value"] == "Test Applicant"
    assert name_flag["document_value"] == "Test A."
    assert case == original_case


def test_missing_documents():
    case = load_sample_case("name_mismatch_case.json")
    flags = rules.verify_case(case)

    address_flag = next(flag for flag in flags if flag["id"] == "document_address_proof")
    assert address_flag["status"] == "missing"
    assert address_flag["field"] == "address_proof"
    assert address_flag["document_value"] is None

    # Also test when a required document key is omitted or None.
    omitted_case = {
        "application": {"name": "Test Applicant", "dob": "1998-05-14"},
        "required_documents": ["identity_document", "address_proof"],
        "documents": {"identity_document": None},
    }
    omitted_flags = rules.verify_case(omitted_case)
    statuses = {flag["field"]: flag["status"] for flag in omitted_flags}
    assert statuses["identity_document"] == "missing"
    assert statuses["address_proof"] == "missing"


def test_unreadable_values():
    case = {
        "application": {"name": "   ", "dob": None},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "",
                "dob": "1998-05-14",
            }
        },
    }

    flags = rules.verify_case(case)
    name_flag = next(flag for flag in flags if flag["id"] == "identity_document_name")
    dob_flag = next(flag for flag in flags if flag["id"] == "identity_document_dob")

    assert name_flag["status"] == "unreadable"
    assert name_flag["application_value"] == "   "
    assert name_flag["document_value"] == ""

    assert dob_flag["status"] == "unreadable"
    assert dob_flag["application_value"] is None
    assert dob_flag["document_value"] == "1998-05-14"


def test_dob_mismatch():
    case = {
        "application": {"name": "Test Applicant", "dob": "1998-05-14"},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "Test Applicant",
                "dob": "1999-05-14",
            }
        },
    }

    flags = rules.verify_case(case)
    dob_flag = next(flag for flag in flags if flag["id"] == "identity_document_dob")

    assert dob_flag["status"] == "mismatch"
    assert dob_flag["application_value"] == "1998-05-14"
    assert dob_flag["document_value"] == "1999-05-14"


def test_review_decisions():
    matched_flag = {
        "id": "document_identity_document",
        "field": "identity_document",
        "status": "matched",
        "application_value": "Required",
        "document_value": "Available",
        "reason": "Available",
        "suggested_action": "No action needed.",
    }
    mismatch_flag = {
        "id": "identity_document_name",
        "field": "identity_document.name",
        "status": "mismatch",
        "application_value": "Test Applicant",
        "document_value": "Test A.",
        "reason": "Mismatch",
        "suggested_action": "Verify",
    }
    missing_flag = {
        "id": "document_address_proof",
        "field": "address_proof",
        "status": "missing",
        "application_value": "Required",
        "document_value": None,
        "reason": "Missing",
        "suggested_action": "Request",
    }
    unreadable_flag = {
        "id": "identity_document_dob",
        "field": "identity_document.dob",
        "status": "unreadable",
        "application_value": None,
        "document_value": "1998-05-14",
        "reason": "Unreadable",
        "suggested_action": "Inspect",
    }

    # Matched flags do not need manual review.
    assert rules.is_flag_handled(matched_flag, {}) is True
    with pytest.raises(ValueError):
        rules.set_review_decision({}, matched_flag, "reviewed")

    # Mismatch and missing flags accept both 'resolved' and 'reviewed'.
    reviews = rules.set_review_decision({}, mismatch_flag, "resolved", note="Applicant confirmed")
    assert rules.get_review_decision(reviews, mismatch_flag["id"]) == "resolved"
    reviews = rules.set_review_decision(reviews, mismatch_flag, "reviewed", note="Flagged for operator")
    assert rules.get_review_decision(reviews, mismatch_flag["id"]) == "reviewed"

    reviews = rules.set_review_decision(reviews, missing_flag, "reviewed", note="Pending upload")
    assert rules.get_review_decision(reviews, missing_flag["id"]) == "reviewed"
    reviews = rules.set_review_decision(reviews, missing_flag, "resolved", note="Document received")
    assert rules.get_review_decision(reviews, missing_flag["id"]) == "resolved"

    # Unreadable flags can ONLY be marked 'reviewed', never 'resolved'.
    with pytest.raises(ValueError):
        rules.set_review_decision(reviews, unreadable_flag, "resolved")

    reviews = rules.set_review_decision(reviews, unreadable_flag, "reviewed", note="Checked scan")
    assert rules.get_review_decision(reviews, unreadable_flag["id"]) == "reviewed"


def test_summary_generation_restrictions():
    # Empty flags list must allow summary generation.
    assert rules.unresolved_flags([], {}) == []
    assert rules.can_generate_summary([], {}) is True

    case = {
        "application": {"name": "Test Applicant", "dob": ""},
        "required_documents": ["identity_document", "address_proof"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "Test A.",
                "dob": "1998-05-14",
            },
            "address_proof": {"available": False},
        },
    }
    flags = rules.verify_case(case)

    # No reviews yet -> cannot generate summary (matched flag does not need review).
    assert len(rules.unresolved_flags(flags, {})) == 3
    assert rules.can_generate_summary(flags, {}) is False

    # Invalid decision string on a flag must block summary.
    invalid_decision_reviews = {
        "identity_document_name": "ignored",
        "document_address_proof": "resolved",
        "identity_document_dob": "reviewed",
    }
    assert len(rules.unresolved_flags(flags, invalid_decision_reviews)) == 1
    assert rules.can_generate_summary(flags, invalid_decision_reviews) is False

    # Attempting to treat an unreadable flag as 'resolved' must still block summary.
    invalid_unreadable_reviews = {
        "identity_document_name": "resolved",
        "document_address_proof": "resolved",
        "identity_document_dob": "resolved",
    }
    assert len(rules.unresolved_flags(flags, invalid_unreadable_reviews)) == 1
    assert rules.can_generate_summary(flags, invalid_unreadable_reviews) is False

    # Mismatch and missing marked 'reviewed' (with unreadable 'reviewed') is valid.
    reviewed_all = {
        "identity_document_name": "reviewed",
        "document_address_proof": "reviewed",
        "identity_document_dob": "reviewed",
    }
    assert rules.unresolved_flags(flags, reviewed_all) == []
    assert rules.can_generate_summary(flags, reviewed_all) is True

    # Mismatch/missing marked 'resolved' and unreadable marked 'reviewed' is also valid.
    valid_reviews = {
        "identity_document_name": {"decision": "resolved", "note": "Confirmed ID"},
        "document_address_proof": {"decision": "resolved", "note": "Uploaded later"},
        "identity_document_dob": {"decision": "reviewed", "note": "Checked original"},
    }
    assert rules.unresolved_flags(flags, valid_reviews) == []
    assert rules.can_generate_summary(flags, valid_reviews) is True


def test_edge_cases_unicode_multiple_mismatches_and_missing_all_docs():
    # Unicode names with extra spaces match without auto-correcting originals.
    unicode_case = {
        "application": {"name": "  ಪರೀಕ್ಷಾ   ಅರ್ಜಿದಾರ  ", "dob": "14/05/1998"},
        "required_documents": ["identity_document"],
        "documents": {
            "identity_document": {
                "available": True,
                "name": "ಪರೀಕ್ಷಾ ಅರ್ಜಿದಾರ",
                "dob": "1998-05-14",
            }
        },
    }
    flags = rules.verify_case(unicode_case)
    assert all(f["status"] == "matched" for f in flags)

    # Empty application name + all documents missing catches missing docs & unreadable core fields.
    empty_app_case = {
        "application": {"name": "", "dob": None},
        "required_documents": ["identity_document", "address_proof"],
        "documents": {},
    }
    empty_flags = rules.verify_case(empty_app_case)
    statuses = {f["id"]: f["status"] for f in empty_flags}
    assert statuses["document_identity_document"] == "missing"
    assert statuses["document_address_proof"] == "missing"
    assert statuses["application_name"] == "unreadable"
    assert statuses["application_dob"] == "unreadable"

    # Multiple mismatches + invalid decision string.
    multi_case = {
        "application": {"name": "Applicant One", "dob": "1995-01-01", "address": "10 First St"},
        "required_documents": ["identity_document", "address_proof"],
        "documents": {
            "identity_document": {"available": True, "name": "Applicant Two", "dob": "1996-02-02"},
            "address_proof": {"available": True, "name": "Applicant Three", "address": "99 Other Rd"},
        },
    }
    multi_flags = rules.verify_case(multi_case)
    mismatch_ids = [f["id"] for f in multi_flags if f["status"] == "mismatch"]
    assert len(mismatch_ids) == 4
    with pytest.raises(ValueError):
        rules.set_review_decision({}, multi_flags[0], "approved")
