import uuid
import json
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import jwt
from app.core.config import settings
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from typing import List, Optional, Dict, Any

from app.core.database import get_db
from app.core.security import get_current_user, require_roles, get_password_hash
from app.models.user import User, UserRole, UserStatus
from app.models.activity import Activity
from app.models.audit import AuditLog
from app.models.calendar import GoogleCalendarConnection
from pydantic import BaseModel as _BaseModel

class LinkEmailRequest(_BaseModel):
    email: Optional[str] = None
from app.schemas.user import (
    UserOut, UserCreate, UserUpdate, ResetPasswordRequest
)

router = APIRouter(prefix="/users", tags=["Users & Team Management"])

def is_admin(user: User) -> bool:
    return user.role in ("admin", "management")

@router.get("/", response_model=List[UserOut])
async def list_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Only Admin / Management can view all users
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Admin privileges required to view all employee records."
        )
    result = await db.execute(select(User).order_by(User.full_name))
    return result.scalars().all()

@router.get("/team-stats")
async def get_team_management_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Admin privileges required."
        )
        
    users_res = await db.execute(select(User))
    users = users_res.scalars().all()
    
    total_members = len(users)
    active_members = len([u for u in users if u.is_active and u.status == "active"])
    inactive_members = total_members - active_members
    
    # Per-employee task performance
    employee_performance = []
    for u in users:
        tasks_res = await db.execute(select(Activity).where(Activity.assigned_to == u.id))
        user_tasks = tasks_res.scalars().all()
        total_tasks = len(user_tasks)
        completed_tasks = len([t for t in user_tasks if t.status == "completed"])
        pending_tasks = len([t for t in user_tasks if t.status in ("assigned", "todo", "in_progress")])
        under_review_tasks = len([t for t in user_tasks if t.status == "under_review"])
        
        from datetime import date
        today = date.today()
        overdue_tasks = len([t for t in user_tasks if t.due_date and t.due_date < today and t.status != "completed"])
        
        productivity = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0.0
        
        cal_res = await db.execute(
            select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == u.id)
        )
        cal_conn = cal_res.scalar_one_or_none()
        cal_connected = bool(cal_conn and cal_conn.is_active and cal_conn.access_token)
        cal_is_live = bool(cal_connected and not str(cal_conn.access_token or "").startswith("mock_"))
        cal_email = None
        if cal_connected:
            cal_email = (
                cal_conn.calendar_id
                if (cal_conn.calendar_id and "@" in cal_conn.calendar_id)
                else u.email
            )

        employee_performance.append({
            "id": u.id,
            "employee_id": u.employee_id or f"FA-EMP-{str(u.id)[:4].upper()}",
            "name": u.full_name,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role,
            "department": u.department or "Operations",
            "designation": getattr(u, 'designation', None) or getattr(u, 'job_title', None) or "Team Member",
            "status": u.status or "active",
            "total_tasks": total_tasks,
            "assigned_count": total_tasks,
            "completed_tasks": completed_tasks,
            "completed_count": completed_tasks,
            "pending_tasks": pending_tasks,
            "pending_count": pending_tasks,
            "under_review_tasks": under_review_tasks,
            "under_review_count": under_review_tasks,
            "overdue_tasks": overdue_tasks,
            "overdue_count": overdue_tasks,
            "productivity_pct": productivity,
            "last_login": u.last_login.isoformat() if u.last_login else None,
            "calendar_connected": cal_connected,
            "calendar_email": cal_email,
            "calendar_is_live": cal_is_live,
            "calendar_last_sync": cal_conn.last_sync_at.isoformat() if (cal_conn and cal_conn.last_sync_at) else None,
        })
        
    return {
        "summary": {
            "total_members": total_members,
            "active_members": active_members,
            "inactive_members": inactive_members,
        },
        "employees": employee_performance
    }

@router.post("/", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_employee_account(
    user_in: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can create team member accounts."
        )
        
    # Check email duplicate
    email_clean = user_in.email.strip().lower()
    res = await db.execute(select(User).where(User.email == email_clean))
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
        
    # Check Employee ID duplicate or auto-generate
    emp_id = user_in.employee_id
    if not emp_id:
        count_res = await db.execute(select(func.count(User.id)))
        count = count_res.scalar() or 0
        emp_id = f"FA-EMP-{str(count + 1).zfill(3)}"
    else:
        emp_id = emp_id.strip().upper()
        res_emp = await db.execute(select(User).where(User.employee_id == emp_id))
        if res_emp.scalar_one_or_none():
            raise HTTPException(status_code=400, detail=f"Employee ID {emp_id} is already in use.")

    # Generate username if not provided
    uname = user_in.username
    if not uname:
        base_uname = user_in.full_name.lower().replace(" ", ".")
        uname = base_uname
        res_u = await db.execute(select(User).where(User.username == uname))
        if res_u.scalar_one_or_none():
            uname = f"{base_uname}{str(uuid.uuid4())[:4]}"

    new_user = User(
        employee_id=emp_id,
        username=uname,
        email=email_clean,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name.strip(),
        role=user_in.role or UserRole.TEAM_MEMBER.value,
        department=user_in.department or "Operations",
        designation=user_in.designation or user_in.job_title or "Team Member",
        phone=user_in.phone,
        status=user_in.status or "active",
        is_active=True,
        must_change_password=True,
        permissions_json=user_in.permissions_json or '{"tasks": true, "submissions": true}'
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        action="create_employee",
        entity_type="user",
        entity_id=new_user.id,
        new_value=f'{{"email": "{new_user.email}", "employee_id": "{new_user.employee_id}", "role": "{new_user.role}"}}'
    )
    db.add(audit)
    await db.commit()

    # Best-effort automatic verification email on account creation when SMTP is configured
    try:
        from app.services.email_service import is_smtp_configured, send_email
        if is_smtp_configured() and not new_user.email.endswith(".local"):
            verify_token = jwt.encode(
                {
                    "sub": new_user.id,
                    "email": new_user.email,
                    "type": "email_verify",
                    "exp": datetime.now(timezone.utc) + timedelta(days=7),
                },
                settings.SECRET_KEY,
                algorithm=settings.ALGORITHM,
            )
            base_url = str(request.base_url).rstrip("/")
            verify_url = f"{base_url}/api/v1/auth/verify-email?token={verify_token}"
            login_url = f"{base_url}/login"
            body_text = (
                f"Hi {new_user.full_name},\n\n"
                f"Your Finavenue ExecFlow account has been created.\n"
                f"Employee ID: {new_user.employee_id}\n"
                f"Email: {new_user.email}\n\n"
                f"Step 1: Verify & link your email:\n{verify_url}\n\n"
                f"Step 2: Log in at {login_url} and click 'Sign in & Connect Google Account' inside My Profile to sync your live Google Calendar.\n\n"
                f"— Finavenue Management Execution System (ExecFlow)"
            )
            body_html = (
                f"<div style='font-family:Arial,sans-serif;max-width:560px;color:#1e293b;'>"
                f"<h2 style='color:#0f766e;'>Welcome to Finavenue ExecFlow</h2>"
                f"<p>Hi <strong>{new_user.full_name}</strong>,</p>"
                f"<p>Your account has been created:</p>"
                f"<p style='background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:8px;'>"
                f"<strong>Employee ID:</strong> {new_user.employee_id}<br/>"
                f"<strong>Email:</strong> {new_user.email}</p>"
                f"<p><a href='{verify_url}' style='display:inline-block;background:#0f766e;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:bold;'>Verify &amp; Link My Email</a></p>"
                f"<p style='font-size:12px;color:#64748b;'>After logging in at <a href='{login_url}'>{login_url}</a>, open <strong>My Profile</strong> and click <strong>Sign in &amp; Connect Google Account</strong> to sync your live Google Calendar.</p>"
                f"</div>"
            )
            await send_email(
                to_email=new_user.email,
                subject="[ExecFlow] Verify & Link Your Account Email",
                body_text=body_text,
                body_html=body_html,
            )
    except Exception as mail_err:
        print(f"Verification email notice: {mail_err}", flush=True)
    
    return new_user

@router.get("/{user_id}", response_model=UserOut)
async def get_user_profile(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Team members can only view their own profile
    if not is_admin(current_user) and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You can only view your own user profile."
        )
        
    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.patch("/{user_id}", response_model=UserOut)
@router.put("/{user_id}", response_model=UserOut)
async def update_employee_profile(
    user_id: str,
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can edit employee profiles."
        )
        
    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    update_data = user_in.model_dump(exclude_unset=True)

    # Validate & normalize email updates (check duplicates across other users)
    if "email" in update_data and update_data["email"] is not None:
        new_email = update_data["email"].strip().lower()
        if not new_email or "@" not in new_email or "." not in new_email.split("@")[-1]:
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        dup_res = await db.execute(
            select(User).where(func.lower(User.email) == new_email, User.id != user.id)
        )
        if dup_res.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Another account is already using this email address.")
        update_data["email"] = new_email
        # Keep calendar_id in sync if user is in demo/local mode (never overwrite a live Google email)
        cal_res = await db.execute(
            select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
        )
        cal_conn = cal_res.scalar_one_or_none()
        if cal_conn and str(cal_conn.access_token or "").startswith("mock_"):
            cal_conn.calendar_id = new_email

    # Ensure designation and job_title are kept in sync
    if "designation" in update_data and "job_title" not in update_data:
        update_data["job_title"] = update_data["designation"]
    elif "job_title" in update_data and "designation" not in update_data:
        update_data["designation"] = update_data["job_title"]

    for field, value in update_data.items():
        setattr(user, field, value)
        
    await db.commit()
    await db.refresh(user)
    
    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        action="update_employee",
        entity_type="user",
        entity_id=user.id,
        new_value=json.dumps(update_data)
    )
    db.add(audit)
    await db.commit()
    
    return user

@router.post("/{user_id}/link-email")
async def link_employee_email(
    user_id: str,
    req: LinkEmailRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can link employee email accounts."
        )

    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    target_email = (req.email or user.email).strip().lower()
    if not target_email or "@" not in target_email or "." not in target_email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    if target_email != user.email.lower():
        dup_res = await db.execute(
            select(User).where(func.lower(User.email) == target_email, User.id != user.id)
        )
        if dup_res.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Another account is already using this email address.")
        user.email = target_email

    cal_res = await db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
    )
    cal_conn = cal_res.scalar_one_or_none()
    if not cal_conn:
        cal_conn = GoogleCalendarConnection(
            user_id=user.id,
            access_token=f"mock_linked_{uuid.uuid4().hex[:16]}",
            calendar_id=target_email,
            is_active=True,
            last_sync_at=datetime.now(timezone.utc),
        )
        db.add(cal_conn)
    elif str(cal_conn.access_token or "").startswith("mock_") or not cal_conn.access_token:
        cal_conn.access_token = f"mock_linked_{uuid.uuid4().hex[:16]}"
        cal_conn.calendar_id = target_email
        cal_conn.is_active = True
        cal_conn.last_sync_at = datetime.now(timezone.utc)
    else:
        # Preserve live Google OAuth token, only ensure active status
        cal_conn.is_active = True

    audit = AuditLog(
        user_id=current_user.id,
        action="link_email",
        entity_type="user",
        entity_id=user.id,
        new_value=json.dumps({"email": target_email, "calendar_linked": True})
    )
    db.add(audit)
    await db.commit()

    is_live = bool(cal_conn.access_token and not str(cal_conn.access_token).startswith("mock_"))
    from app.services.email_service import is_smtp_configured, send_notification_email
    email_sent = False
    if is_smtp_configured() and not user.email.endswith(".local"):
        ok, _ = await send_notification_email(
            to_email=user.email,
            recipient_name=user.full_name,
            title="Email Linked to Finavenue ExecFlow",
            message="Your email has been linked to your Finavenue ExecFlow workspace for task updates, deadlines, and notifications.",
        )
        email_sent = ok

    msg_parts = [f"Email {user.email} linked for {user.full_name}."]
    msg_parts.append(
        "Live Google Calendar OAuth active."
        if is_live
        else "For live Google Calendar sync, use the .ics Feed URL on the Calendar page or configure Google OAuth on Render."
    )
    if email_sent:
        msg_parts.append("Confirmation email sent.")
    elif not is_smtp_configured():
        msg_parts.append("SMTP not configured yet for inbox email alerts.")

    return {
        "status": "success",
        "email": user.email,
        "calendar_email": cal_conn.calendar_id if (cal_conn.calendar_id and "@" in cal_conn.calendar_id) else user.email,
        "calendar_is_live": is_live,
        "email_sent": email_sent,
        "smtp_configured": is_smtp_configured(),
        "message": " ".join(msg_parts),
    }

@router.post("/{user_id}/reset-password")
async def admin_reset_password(
    user_id: str,
    req: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can reset employee passwords."
        )
        
    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user.hashed_password = get_password_hash(req.new_password.strip())
    user.must_change_password = True
    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()

    from app.api.auth import clear_login_rate_limit
    clear_login_rate_limit(user.id)
    
    audit = AuditLog(
        user_id=current_user.id,
        action="reset_password",
        entity_type="user",
        entity_id=user.id
    )
    db.add(audit)
    await db.commit()
    
    return {"message": f"Password for {user.full_name} ({user.employee_id}) has been reset successfully."}

@router.post("/{user_id}/toggle-status")
async def toggle_employee_status(
    user_id: str,
    status_val: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can modify employee account status."
        )
        
    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own Admin account.")
        
    user.status = status_val
    user.is_active = (status_val == "active")
    if status_val == "active":
        user.failed_login_attempts = 0
        user.locked_until = None
        from app.api.auth import clear_login_rate_limit
        clear_login_rate_limit(user.id)
    await db.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action="change_status",
        entity_type="user",
        entity_id=user.id,
        new_value=f'{{"status": "{status_val}"}}'
    )
    db.add(audit)
    await db.commit()
    
    return {"message": f"Employee {user.full_name} status updated to {status_val}."}

@router.delete("/{user_id}")
async def archive_or_delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only Administrators can remove employee accounts."
        )
        
    result = await db.execute(
        select(User).where(
            or_(
                User.id == user_id,
                User.employee_id == user_id,
                User.email == user_id
            )
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own administrator account.")
        
    # Mark as archived to preserve historical task ownership and data integrity
    user.status = "archived"
    user.is_active = False
    await db.commit()
    
    audit = AuditLog(
        user_id=current_user.id,
        action="archive_user",
        entity_type="user",
        entity_id=user.id
    )
    db.add(audit)
    await db.commit()
    
    return {"message": f"Employee {user.full_name} ({user.employee_id}) archived successfully."}
