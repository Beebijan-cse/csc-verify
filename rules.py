"""Verification rules engine for CSC Verify.

This module contains pure verification and review-gating logic with no UI
dependencies.
"""

from datetime import datetime

ALLOWED_STATUSES = ("matched", "mismatch", "missing", "unreadable")
DEFAULT_REQUIRED_DOCUMENTS = ("identity_document", "address_proof")
REVIEW_DECISIONS = ("reviewed", "resolved")
ALLOWED_DECISIONS_BY_STATUS = {
    "matched": (),
    "mismatch": ("resolved", "reviewed"),
    "missing": ("resolved", "reviewed"),
    "unreadable": ("reviewed",),
}
DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d")
FLAG_KEYS = (
    "id",
    "field",
    "status",
    "application_value",
    "document_value",
    "reason",
    "suggested_action",
)


def is_unreadable(value):
    """Return True when a field value is None or blank text."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def normalize_text(value):
    """Lowercase text and collapse repeated whitespace for comparison."""
    if is_unreadable(value):
        return ""
    return " ".join(str(value).strip().lower().split())


def parse_date(value):
    """Parse common date strings into a date object, or return None."""
    if is_unreadable(value):
        return None
    cleaned = " ".join(str(value).strip().split())
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def dates_match(application_dob, document_dob):
    """Compare two date-of-birth values without altering the originals."""
    app_date = parse_date(application_dob)
    doc_date = parse_date(document_dob)
    if app_date is not None and doc_date is not None:
        return app_date == doc_date
    return normalize_text(application_dob) == normalize_text(document_dob)


def _make_flag(
    flag_id,
    field,
    status,
    application_value,
    document_value,
    reason,
    suggested_action,
):
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Unsupported flag status: {status}")
    return {
        "id": flag_id,
        "field": field,
        "status": status,
        "application_value": application_value,
        "document_value": document_value,
        "reason": reason,
        "suggested_action": suggested_action,
    }


def _is_document_missing(document_data):
    if document_data is None or not isinstance(document_data, dict):
        return True
    if document_data.get("available") is False:
        return True
    return len(document_data) == 0


def _compare_text_field(field_name, doc_name, application_value, document_value):
    flag_id = f"{doc_name}_{field_name}"
    field_label = f"{doc_name}.{field_name}"

    if is_unreadable(application_value) or is_unreadable(document_value):
        return _make_flag(
            flag_id=flag_id,
            field=field_label,
            status="unreadable",
            application_value=application_value,
            document_value=document_value,
            reason=f"Value for '{field_label}' is missing or unreadable.",
            suggested_action="Inspect the original document manually and mark this flag as reviewed.",
        )

    if normalize_text(application_value) == normalize_text(document_value):
        return _make_flag(
            flag_id=flag_id,
            field=field_label,
            status="matched",
            application_value=application_value,
            document_value=document_value,
            reason=f"Application {field_name} matches '{doc_name}'.",
            suggested_action="No action needed.",
        )

    return _make_flag(
        flag_id=flag_id,
        field=field_label,
        status="mismatch",
        application_value=application_value,
        document_value=document_value,
        reason=(
            f"Application {field_name} ({application_value!r}) does not match "
            f"'{doc_name}' {field_name} ({document_value!r})."
        ),
        suggested_action=f"Verify {field_name} with the applicant and confirm supporting records.",
    )


def _compare_dob_field(doc_name, application_dob, document_dob):
    flag_id = f"{doc_name}_dob"
    field_label = f"{doc_name}.dob"

    if is_unreadable(application_dob) or is_unreadable(document_dob):
        return _make_flag(
            flag_id=flag_id,
            field=field_label,
            status="unreadable",
            application_value=application_dob,
            document_value=document_dob,
            reason=f"Date of birth for '{field_label}' is missing or unreadable.",
            suggested_action="Inspect the original document manually and mark this flag as reviewed.",
        )

    if dates_match(application_dob, document_dob):
        return _make_flag(
            flag_id=flag_id,
            field=field_label,
            status="matched",
            application_value=application_dob,
            document_value=document_dob,
            reason=f"Application date of birth matches '{doc_name}'.",
            suggested_action="No action needed.",
        )

    return _make_flag(
        flag_id=flag_id,
        field=field_label,
        status="mismatch",
        application_value=application_dob,
        document_value=document_dob,
        reason=(
            f"Application date of birth ({application_dob!r}) does not match "
            f"'{doc_name}' date of birth ({document_dob!r})."
        ),
        suggested_action="Verify date of birth with the applicant against original documents.",
    )


def verify_case(case):
    """Verify an application case against its supporting documents.

    Never mutates or auto-corrects the input case dictionary.
    """
    case = case or {}
    application = case.get("application") or {}
    documents = case.get("documents") or {}
    required_documents = case.get("required_documents", DEFAULT_REQUIRED_DOCUMENTS)

    flags = []
    checked_fields = set()

    ordered_doc_names = list(required_documents)
    for doc_name in documents:
        if doc_name not in ordered_doc_names:
            ordered_doc_names.append(doc_name)

    for doc_name in ordered_doc_names:
        doc_data = documents.get(doc_name)
        is_required = doc_name in required_documents

        if _is_document_missing(doc_data):
            if is_required:
                flags.append(
                    _make_flag(
                        flag_id=f"document_{doc_name}",
                        field=doc_name,
                        status="missing",
                        application_value="Required",
                        document_value=None,
                        reason=f"Required document '{doc_name}' is missing.",
                        suggested_action=f"Request '{doc_name}' from the applicant.",
                    )
                )
            continue

        if is_required:
            flags.append(
                _make_flag(
                    flag_id=f"document_{doc_name}",
                    field=doc_name,
                    status="matched",
                    application_value="Required",
                    document_value="Available",
                    reason=f"Required document '{doc_name}' is available.",
                    suggested_action="No action needed.",
                )
            )

        checked_fields.add("name")
        flags.append(
            _compare_text_field(
                field_name="name",
                doc_name=doc_name,
                application_value=application.get("name"),
                document_value=doc_data.get("name"),
            )
        )

        if doc_name == "identity_document" or "dob" in doc_data:
            checked_fields.add("dob")
            flags.append(
                _compare_dob_field(
                    doc_name=doc_name,
                    application_dob=application.get("dob"),
                    document_dob=doc_data.get("dob"),
                )
            )

        if "address" in doc_data:
            checked_fields.add("address")
            flags.append(
                _compare_text_field(
                    field_name="address",
                    doc_name=doc_name,
                    application_value=application.get("address"),
                    document_value=doc_data.get("address"),
                )
            )

    # Catch unreadable core application fields even if supporting documents were missing.
    if "name" not in checked_fields and is_unreadable(application.get("name")):
        flags.append(
            _make_flag(
                flag_id="application_name",
                field="application.name",
                status="unreadable",
                application_value=application.get("name"),
                document_value=None,
                reason="Application name is missing or unreadable.",
                suggested_action="Inspect the original application form and mark this flag as reviewed.",
            )
        )

    if "dob" not in checked_fields and is_unreadable(application.get("dob")):
        flags.append(
            _make_flag(
                flag_id="application_dob",
                field="application.dob",
                status="unreadable",
                application_value=application.get("dob"),
                document_value=None,
                reason="Application date of birth is missing or unreadable.",
                suggested_action="Inspect the original application form and mark this flag as reviewed.",
            )
        )

    return flags


def get_review_decision(reviews, flag_id):
    """Return the normalized review decision string for a flag ID, or None."""
    if not reviews or flag_id not in reviews:
        return None
    entry = reviews[flag_id]
    if isinstance(entry, dict):
        decision = entry.get("decision") or entry.get("status")
    else:
        decision = entry
    if decision is None:
        return None
    cleaned = str(decision).strip().lower()
    return cleaned or None


def set_review_decision(reviews, flag, decision, note=""):
    """Record a review decision for a flag while enforcing status rules."""
    cleaned_decision = str(decision).strip().lower()
    if cleaned_decision not in REVIEW_DECISIONS:
        raise ValueError(
            f"Invalid review decision '{decision}'. Allowed values: {', '.join(REVIEW_DECISIONS)}."
        )

    status = flag["status"]
    if status == "matched":
        raise ValueError("Matched flags do not require a review decision.")

    if status == "unreadable" and cleaned_decision == "resolved":
        raise ValueError("Unreadable flags can only be marked 'reviewed', not 'resolved'.")

    updated_reviews = dict(reviews or {})
    updated_reviews[flag["id"]] = {
        "decision": cleaned_decision,
        "note": note.strip() if isinstance(note, str) else "",
    }
    return updated_reviews


def is_flag_handled(flag, reviews):
    """Return True if a flag is matched or has a valid review decision for its status."""
    status = flag["status"]
    if status == "matched":
        return True

    decision = get_review_decision(reviews, flag["id"])
    allowed_decisions = ALLOWED_DECISIONS_BY_STATUS.get(status, ())
    return decision in allowed_decisions


def unresolved_flags(flags, reviews):
    """Return flags that still require a valid review decision."""
    reviews = reviews or {}
    return [flag for flag in flags if not is_flag_handled(flag, reviews)]


def can_generate_summary(flags, reviews):
    """Return True only when every flag is matched or has a valid review decision."""
    return len(unresolved_flags(flags, reviews)) == 0
