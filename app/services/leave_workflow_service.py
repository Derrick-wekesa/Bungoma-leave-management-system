from __future__ import annotations

from typing import Optional, Tuple

from app.extensions import db


def _get_leave_request(leave_id: int):
    from app.models.leave import LeaveRequest
    return LeaveRequest.query.get(leave_id)


def _log_history(leave_id: int, approver_id: int, role: str, action: str, comments: Optional[str] = None) -> None:
    from app.models.approval_history import ApprovalHistory
    entry = ApprovalHistory(
        leave_request_id=leave_id,
        approver_id=approver_id,
        decision=action.capitalize() if action else "",
        comments=comments,
    )
    # Backward-compatible: store role/action in comments if dedicated columns are missing
    # If your ApprovalHistory has 'role' and 'action' columns, set them explicitly
    if hasattr(entry, "role"):
        setattr(entry, "role", role)
    if hasattr(entry, "action"):
        setattr(entry, "action", action)
    db.session.add(entry)


def employee_submit_leave(applicant_id: int, leave_type_id: int, start_date, end_date, reason: str) -> int:
    from app.models.leave import LeaveRequest
    lr = LeaveRequest(
        applicant_id=applicant_id,
        leave_type_id=leave_type_id,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
        status="Pending",
    )
    db.session.add(lr)
    db.session.commit()
    return lr.id


def hod_decision(leave_id: int, hod_user_id: int, approve: bool, comments: Optional[str] = None) -> Tuple[str, str]:
    row = _get_leave_request(leave_id)
    if not row:
        raise ValueError("Leave request not found")

    action = "Approved" if approve else "Rejected"
    _log_history(leave_id, hod_user_id, role="HOD", action=action, comments=comments)

    if not approve:
        row.status = "Rejected"

    db.session.commit()
    return row.status, action


def clerk_recommendation(leave_id: int, clerk_user_id: int, recommended: bool, comments: Optional[str] = None) -> Tuple[str, str]:
    row = _get_leave_request(leave_id)
    if not row:
        raise ValueError("Leave request not found")

    action = "Recommended" if recommended else "Not Recommended"
    _log_history(leave_id, clerk_user_id, role="Clerk", action=action, comments=comments)
    db.session.commit()
    return row.status, action


def hr_final_decision(leave_id: int, hr_user_id: int, approve: bool, comments: Optional[str] = None) -> Tuple[str, str]:
    row = _get_leave_request(leave_id)
    if not row:
        raise ValueError("Leave request not found")

    action = "Approved" if approve else "Rejected"
    _log_history(leave_id, hr_user_id, role="HR Admin", action=action, comments=comments)

    row.status = "Approved" if approve else "Rejected"
    db.session.commit()
    return row.status, action


