from __future__ import annotations

import io
import os
from datetime import datetime, date
from typing import List, Tuple

import pandas as pd
from flask import Blueprint, request, jsonify, send_file, current_app
from sqlalchemy import func

from app.extensions import db
from app.models import LeaveRequest, User as Employee, Department, LeaveType
from app.utils.auth import role_required

# Blueprint
reports_bp = Blueprint("reports", __name__)


# -----------------------------
# Helpers
# -----------------------------

def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return datetime.strptime(val, "%Y-%m-%d").date()
    except Exception:
        return None


def _normalize_status(s: str | None) -> str | None:
    return (s or "").strip().lower() or None


def _status_match_expr(value: str):
    # case-insensitive DB side filter
    return func.lower(LeaveRequest.status) == value.lower()


def _compute_days(start: date | None, end: date | None) -> int:
    if not start or not end:
        return 0
    try:
        return max(0, (end - start).days + 1)
    except Exception:
        return 0


def _build_dataframe(rows: List[Tuple[LeaveRequest, Employee, Department | None, LeaveType]]) -> pd.DataFrame:
    data = []
    for lr, emp, dept, lt in rows:
        data.append({
            "Request ID": lr.id,
            "Employee Name": getattr(emp, "name", ""),
            "Department": getattr(dept, "name", None) or "Unassigned",
            "Leave Type": getattr(lt, "name", ""),
            "Start Date": lr.start_date.strftime("%Y-%m-%d") if lr.start_date else "",
            "End Date": lr.end_date.strftime("%Y-%m-%d") if lr.end_date else "",
            "Days": _compute_days(lr.start_date, lr.end_date),
            "Status": str(getattr(lr, "status", "")).capitalize(),
        })
    return pd.DataFrame(data, columns=[
        "Request ID",
        "Employee Name",
        "Department",
        "Leave Type",
        "Start Date",
        "End Date",
        "Days",
        "Status",
    ])


def _filename(prefix: str, start: date | None, end: date | None, ext: str) -> str:
    s = start.strftime("%Y-%m-%d") if start else "all"
    e = end.strftime("%Y-%m-%d") if end else "all"
    return f"{prefix}_{s}_to_{e}.{ext}"


# -----------------------------
# /export endpoint
# -----------------------------
@reports_bp.get("/export")
@role_required(["clerk", "hr_admin", "hr admin", "hr"])  # JWT protected
def export_report():
    """Export leave requests as CSV/XLSX/PDF filtered by params."""
    try:
        # Params
        start_date = _parse_date(request.args.get("start_date"))
        end_date = _parse_date(request.args.get("end_date"))
        department_id = request.args.get("department_id", type=int)
        status_param = _normalize_status(request.args.get("status"))
        fmt = (request.args.get("format") or "csv").strip().lower()

        # Query with joins
        q = (
            db.session.query(LeaveRequest, Employee, Department, LeaveType)
            .join(LeaveRequest.applicant)
            .outerjoin(Employee.department)
            .join(LeaveRequest.leave_type)
        )
        if start_date:
            q = q.filter(LeaveRequest.start_date >= start_date)
        if end_date:
            q = q.filter(LeaveRequest.end_date <= end_date)
        if department_id is not None:
            q = q.filter(Employee.department_id == department_id)
        if status_param:
            q = q.filter(_status_match_expr(status_param))

        rows: List[Tuple[LeaveRequest, Employee, Department | None, LeaveType]] = (
            q.order_by(LeaveRequest.start_date.asc()).all()
        )

        if not rows:
            return jsonify({"message": "No data found for selected filters"}), 200

        df = _build_dataframe(rows)

        # CSV export
        if fmt == "csv":
            csv_buf = io.StringIO()
            df.to_csv(csv_buf, index=False)
            mem = io.BytesIO(csv_buf.getvalue().encode("utf-8"))
            csv_buf.close()
            fname = _filename("leave_report", start_date, end_date, "csv")
            return send_file(
                mem,
                mimetype="text/csv",
                as_attachment=True,
                download_name=fname,
            )

        # XLSX export
        if fmt in {"xlsx", "excel"}:
            mem = io.BytesIO()
            with pd.ExcelWriter(mem, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="Leave Report")
            mem.seek(0)
            fname = _filename("leave_report", start_date, end_date, "xlsx")
            return send_file(
                mem,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name=fname,
            )

        # PDF export
        if fmt == "pdf":
            try:
                from reportlab.lib.pagesizes import A4
                from reportlab.lib import colors
                from reportlab.lib.styles import getSampleStyleSheet
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
            except Exception as ex:
                return jsonify({"error": "PDF generation libraries missing", "detail": str(ex)}), 500

            mem = io.BytesIO()
            doc = SimpleDocTemplate(mem, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
            styles = getSampleStyleSheet()
            story = []

            # Logo + Title
            logo_path = os.path.join(current_app.static_folder or "", "assets", "bungoma-logo.png")
            if os.path.exists(logo_path):
                try:
                    story.append(Image(logo_path, width=64, height=64))
                except Exception:
                    pass
            story.append(Paragraph("Bungoma County Assembly Leave Summary Report", styles["Title"]))
            story.append(Spacer(1, 8))

            # Metadata
            filters_applied = [
                f"Start Date: {start_date.strftime('%Y-%m-%d') if start_date else 'Any'}",
                f"End Date: {end_date.strftime('%Y-%m-%d') if end_date else 'Any'}",
                f"Status: {status_param or 'All'}",
            ]
            if department_id is not None:
                dept_name = None
                try:
                    d = Department.query.get(department_id)
                    if d:
                        dept_name = d.name
                except Exception:
                    dept_name = None
                filters_applied.append(f"Department: {dept_name or f'#'+str(department_id)}")
            else:
                filters_applied.append("Department: All")

            story.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
            story.append(Paragraph("Filters: " + "; ".join(filters_applied), styles["Normal"]))
            story.append(Spacer(1, 12))

            # Table
            table_data = [df.columns.tolist()] + df.values.tolist()
            table = Table(table_data, repeatRows=1)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor('#1b4d3e')),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(table)

            doc.build(story)
            mem.seek(0)
            fname = _filename("leave_report", start_date, end_date, "pdf")
            return send_file(mem, mimetype="application/pdf", as_attachment=True, download_name=fname)

        # Unknown format
        return jsonify({"error": "Unsupported format. Use csv, xlsx, or pdf."}), 400

    except Exception as ex:
        return jsonify({"error": "Failed to export report", "detail": str(ex)}), 500


# -----------------------------
# /summary endpoint
# -----------------------------
@reports_bp.get("/summary")
@role_required(["clerk", "hr_admin", "hr admin", "hr"])  # JWT protected
def reports_summary():
    """Return aggregated data for dashboards as JSON."""
    try:
        rows: List[LeaveRequest] = LeaveRequest.query.all()

        # Helper to normalize status
        def norm(s: str | None) -> str:
            return (s or "").strip().lower()

        # Monthly counts (by start_date, YYYY-MM)
        by_month: dict[str, int] = {}
        for r in rows:
            if not r.start_date:
                continue
            key = r.start_date.strftime("%Y-%m")
            by_month[key] = by_month.get(key, 0) + 1

        # Status counts
        pending_count = sum(1 for r in rows if norm(r.status) == "pending")
        # Treat both 'approved' and 'recommended' as approved-like for visualization purposes
        approved_like = {"approved", "recommended"}
        approved_count = sum(1 for r in rows if norm(r.status) in approved_like)
        rejected_count = sum(1 for r in rows if norm(r.status) == "rejected")

        # Department-wise totals
        dept_totals: dict[str, int] = {}
        # Prefetch user and department via relationships
        for r in rows:
            emp = r.applicant
            dname = getattr(getattr(emp, "department", None), "name", None) or "Unassigned"
            dept_totals[dname] = dept_totals.get(dname, 0) + 1

        return jsonify({
            "by_month": [{"month": k, "count": v} for k, v in sorted(by_month.items())],
            "pending_count": pending_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "department_totals": [{"department": k, "count": v} for k, v in sorted(dept_totals.items())],
        }), 200
    except Exception as ex:
        return jsonify({"error": "Failed to build summary", "detail": str(ex)}), 500
