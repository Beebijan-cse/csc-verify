"""PDF verification report generator for CSC Verify using fpdf2."""

from datetime import datetime

from fpdf import FPDF

import rules

RESPONSIBLE_USE_DISCLAIMER = (
    "CSC Verify performs preliminary information consistency checks only. "
    "It does not authenticate Aadhaar, certify document authenticity, "
    "determine official eligibility, guarantee government approval, "
    "submit applications to government portals, or automatically correct "
    "applicant information. Use synthetic demo data only."
)


def _safe_pdf_text(value):
    """Convert any value into Latin-1-safe text for core PDF fonts."""
    if value is None:
        return "None"
    text = str(value)
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2713": "[OK]",
        "\u25b2": "[!]",
        "\u2715": "[X]",
        "\u2022": "*",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def _contains_non_latin1(flags, reviews, case_data=None, case_name=None, service_name=None):
    """Return True if any report text contains characters outside Latin-1."""
    samples = [case_name or "", service_name or ""]
    if isinstance(case_data, dict):
        samples.append(str(case_data.get("case_id", "")))
        samples.append(str(case_data.get("service_name", "")))
    for flag in flags or []:
        samples.extend(
            [
                str(flag.get("field", "")),
                str(flag.get("application_value", "")),
                str(flag.get("document_value", "")),
                str(flag.get("reason", "")),
            ]
        )
    for entry in (reviews or {}).values():
        if isinstance(entry, dict):
            samples.append(str(entry.get("note", "")))

    for raw in samples:
        normalized = (
            raw.replace("\u2014", "-")
            .replace("\u2013", "-")
            .replace("\u2713", "[OK]")
            .replace("\u25b2", "[!]")
            .replace("\u2715", "[X]")
            .replace("\u2022", "*")
            .replace("\u2018", "'")
            .replace("\u2019", "'")
            .replace("\u201c", '"')
            .replace("\u201d", '"')
        )
        if any(ord(ch) > 255 for ch in normalized):
            return True
    return False


def _format_value_for_pdf(flag, side):
    """Format application or document value cleanly without inventing values."""
    status = flag.get("status")
    val = flag.get("application_value") if side == "application" else flag.get("document_value")

    if side == "document" and status == "missing":
        return "Document was not provided"
    if val is None or (isinstance(val, str) and val.strip() == ""):
        return "Empty / Unreadable"
    return _safe_pdf_text(val)


def _get_review_entry(reviews, flag_id):
    """Return normalized (decision, note) tuple for a flag."""
    decision = rules.get_review_decision(reviews, flag_id)
    note = ""
    if reviews and flag_id in reviews and isinstance(reviews[flag_id], dict):
        raw_note = reviews[flag_id].get("note", "")
        if isinstance(raw_note, str):
            note = raw_note.strip()
    return decision, note


def compute_report_summary(case_data, flags, reviews, case_name=None, service_name=None):
    """Build structured summary counts and metadata for PDF generation."""
    case_data = case_data or {}
    reviews = reviews or {}

    case_id = case_data.get("case_id") or case_name or "synthetic_demo_case"
    resolved_service_name = (
        service_name
        or case_data.get("service_name")
        or "General Citizen Service (Synthetic Demo)"
    )

    total_checks = len(flags)
    matched_checks = sum(1 for f in flags if f["status"] == "matched")
    mismatch_checks = sum(1 for f in flags if f["status"] == "mismatch")
    missing_checks = sum(1 for f in flags if f["status"] == "missing")
    unreadable_checks = sum(1 for f in flags if f["status"] == "unreadable")

    resolved_count = 0
    reviewed_count = 0
    for f in flags:
        if f["status"] == "matched":
            continue
        decision, _ = _get_review_entry(reviews, f["id"])
        if decision == "resolved" and f["status"] in ("mismatch", "missing"):
            resolved_count += 1
        elif decision == "reviewed":
            reviewed_count += 1

    remaining_unresolved = len(rules.unresolved_flags(flags, reviews))
    readiness_result = (
        "Ready for operator submission review"
        if rules.can_generate_summary(flags, reviews)
        else "Not ready - unresolved flags remain"
    )

    return {
        "case_id": _safe_pdf_text(case_id),
        "case_name": _safe_pdf_text(case_name or case_id),
        "service_name": _safe_pdf_text(resolved_service_name),
        "generated_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "total_checks": total_checks,
        "matched_checks": matched_checks,
        "mismatch_checks": mismatch_checks,
        "missing_checks": missing_checks,
        "unreadable_checks": unreadable_checks,
        "resolved_count": resolved_count,
        "reviewed_count": reviewed_count,
        "unresolved_count": remaining_unresolved,
        "readiness_result": readiness_result,
    }


class _CSCVerifyPDF(FPDF):
    """Custom FPDF document with CSC Verify header and footer."""

    def header(self):
        self.set_fill_color(23, 59, 99)
        self.rect(0, 0, 210, 24, style="F")
        self.set_y(6)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", style="B", size=15)
        self.cell(0, 7, "CSC VERIFY", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", style="", size=9)
        self.cell(
            0,
            5,
            "Verify Before You Submit | Preliminary Pre-Submission Check (Synthetic Demo Data Only)",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_text_color(32, 43, 60)
        self.ln(6)

    def footer(self):
        self.set_y(-13)
        self.set_font("Helvetica", style="I", size=8)
        self.set_text_color(102, 112, 133)
        self.cell(
            0,
            8,
            f"CSC Verify - Synthetic demo data only | Page {self.page_no()}/{{nb}}",
            align="C",
        )


def generate_verification_pdf(
    flags,
    reviews,
    case_data=None,
    case_name=None,
    service_name=None,
):
    """Generate a PDF verification report as bytes.

    Raises ValueError if rules.can_generate_summary(flags, reviews) is False.
    """
    reviews = reviews or {}
    if not rules.can_generate_summary(flags, reviews):
        raise ValueError(
            "Cannot generate PDF report while unresolved verification flags remain."
        )

    summary = compute_report_summary(
        case_data=case_data,
        flags=flags,
        reviews=reviews,
        case_name=case_name,
        service_name=service_name,
    )

    pdf = _CSCVerifyPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(15, 30, 15)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    page_width = pdf.epw

    # Case metadata block
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.set_text_color(23, 59, 99)
    pdf.cell(0, 8, "Verification Report Summary", new_x="LMARGIN", new_y="NEXT")

    pdf.set_draw_color(217, 226, 236)
    pdf.set_fill_color(246, 248, 251)
    meta_lines = [
        f"Case Identifier: {summary['case_id']}",
        f"Case Name: {summary['case_name']}",
        f"Service Name: {summary['service_name']}",
        f"Generated On: {summary['generated_at']}",
        f"Final Readiness Result: {summary['readiness_result']}",
    ]
    pdf.set_font("Helvetica", style="", size=10)
    pdf.set_text_color(32, 43, 60)
    for line in meta_lines:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(page_width, 6, _safe_pdf_text(line), border=1, fill=True)

    if _contains_non_latin1(
        flags, reviews, case_data=case_data, case_name=case_name, service_name=service_name
    ):
        pdf.set_font("Helvetica", style="I", size=8.5)
        pdf.set_text_color(180, 105, 14)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            page_width,
            5.5,
            "Note: Non-Latin script characters (such as Kannada, Hindi, or Tamil) are shown as '?' in standard PDF fonts. Check the on-screen summary for the original script.",
            border=1,
            fill=True,
        )

    pdf.ln(4)

    # Counts overview
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.set_text_color(23, 59, 99)
    pdf.cell(0, 7, "Verification & Review Counts", new_x="LMARGIN", new_y="NEXT")

    count_rows = [
        ("Total checks", summary["total_checks"], "Matched checks", summary["matched_checks"]),
        ("Mismatches", summary["mismatch_checks"], "Missing items", summary["missing_checks"]),
        ("Unreadable items", summary["unreadable_checks"], "Resolved by operator", summary["resolved_count"]),
        ("Reviewed by operator", summary["reviewed_count"], "Remaining unresolved", summary["unresolved_count"]),
    ]
    col_label_w = page_width * 0.33
    col_val_w = page_width * 0.17
    pdf.set_font("Helvetica", style="", size=9.5)
    pdf.set_text_color(32, 43, 60)
    for l1, v1, l2, v2 in count_rows:
        pdf.set_x(pdf.l_margin)
        pdf.cell(col_label_w, 6.5, _safe_pdf_text(l1), border=1)
        pdf.cell(col_val_w, 6.5, str(v1), border=1, align="C")
        pdf.cell(col_label_w, 6.5, _safe_pdf_text(l2), border=1)
        pdf.cell(col_val_w, 6.5, str(v2), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)

    # Field-by-field details
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.set_text_color(23, 59, 99)
    pdf.cell(0, 7, "Field-by-Field Verification Details", new_x="LMARGIN", new_y="NEXT")

    if not flags:
        pdf.set_font("Helvetica", style="", size=10)
        pdf.set_text_color(102, 112, 133)
        pdf.multi_cell(page_width, 6.5, "No verification flags were generated for this case.")
    else:
        for index, flag in enumerate(flags, start=1):
            if pdf.get_y() > 245:
                pdf.add_page()

            status = str(flag.get("status", "")).upper()
            field = _safe_pdf_text(flag.get("field", ""))
            app_val = _format_value_for_pdf(flag, "application")
            doc_val = _format_value_for_pdf(flag, "document")
            reason = _safe_pdf_text(flag.get("reason", ""))

            if flag.get("status") == "matched":
                decision_str = "No manual review required"
                note_str = "-"
            else:
                decision, note = _get_review_entry(reviews, flag.get("id"))
                decision_str = decision.capitalize() if decision else "Pending"
                note_str = _safe_pdf_text(note) if note else "None recorded"

            pdf.set_fill_color(234, 242, 251)
            pdf.set_font("Helvetica", style="B", size=10)
            pdf.set_text_color(23, 59, 99)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                page_width,
                6.5,
                f"{index}. {field}  [{status}]",
                border=1,
                fill=True,
            )

            pdf.set_font("Helvetica", style="", size=9)
            pdf.set_text_color(32, 43, 60)
            detail_text = (
                f"Application value: {app_val}\n"
                f"Supporting document value: {doc_val}\n"
                f"Reason: {reason}\n"
                f"Human review decision: {decision_str}\n"
                f"Review note: {note_str}"
            )
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(page_width, 5.5, detail_text, border=1)
            pdf.ln(2.5)

    # Responsible-use disclaimer
    if pdf.get_y() > 245:
        pdf.add_page()
    pdf.ln(2)
    pdf.set_fill_color(254, 245, 231)
    pdf.set_draw_color(245, 203, 167)
    pdf.set_font("Helvetica", style="B", size=9.5)
    pdf.set_text_color(180, 105, 14)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(page_width, 6, "Responsible-Use Disclaimer", border=1, fill=True)
    pdf.set_font("Helvetica", style="", size=9)
    pdf.set_text_color(32, 43, 60)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(page_width, 5.5, _safe_pdf_text(RESPONSIBLE_USE_DISCLAIMER), border=1, fill=True)

    return bytes(pdf.output())
