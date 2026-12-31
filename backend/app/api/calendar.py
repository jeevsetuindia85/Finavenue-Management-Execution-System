import uuid
from datetime import datetime, date, timedelta, timezone
from typing import List, Optional
from urllib.parse import quote
import httpx
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.calendar import GoogleCalendarConnection, CalendarEventMapping
from app.models.activity import Activity
from app.models.review import WeeklyReview
from app.models.hiring import CandidateInterview, Candidate, Conference
from app.models.expansion import SiteVisit
from app.schemas.calendar import (
    GoogleCalendarConnectionOut, CalendarEventCreate, CalendarEventOut, SyncResultOut
)

router = APIRouter(prefix="/calendar", tags=["Calendar & Google Integration"])

@router.get("/status", response_model=GoogleCalendarConnectionOut)
async def get_connection_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == current_user.id)
    )
    conn = result.scalar_one_or_none()
    if not conn or not conn.is_active or not conn.access_token:
        return GoogleCalendarConnectionOut(
            is_connected=False,
            email=None,
            calendar_id=None,
            last_sync_at=None,
            is_active=False,
            is_demo_mode=False,
        )
    is_demo = str(conn.access_token or "").startswith("mock_")
    linked_email = (
        conn.calendar_id
        if (conn.calendar_id and "@" in conn.calendar_id)
        else current_user.email
    )
    return GoogleCalendarConnectionOut(
        is_connected=True,
        email=linked_email,
        calendar_id=conn.calendar_id or "primary",
        last_sync_at=conn.last_sync_at,
        is_active=conn.is_active,
        is_demo_mode=is_demo,
    )

@router.get("/oauth/connect")
async def get_oauth_url(
    current_user: User = Depends(get_current_user)
):
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        # Return local mode URL that redirects cleanly back to /calendar
        return {
            "oauth_url": f"/api/v1/calendar/oauth/callback?code=mock_oauth_code_{current_user.id}&state=demo_mode",
            "is_demo_mode": True,
            "message": "GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET not configured on server. Linking in local sync mode."
        }
    
    # Live Google OAuth 2.0 URL (includes userinfo.email so we display the exact linked email)
    scopes = [
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.readonly",
        "https://www.googleapis.com/auth/userinfo.email",
    ]
    scope_str = quote(" ".join(scopes), safe="")
    redirect_uri = quote(settings.GOOGLE_REDIRECT_URI, safe="")
    url = (
        f"https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={quote(settings.GOOGLE_CLIENT_ID, safe='')}&"
        f"redirect_uri={redirect_uri}&"
        f"response_type=code&"
        f"scope={scope_str}&"
        f"access_type=offline&"
        f"prompt=consent&"
        f"state={quote(current_user.id, safe='')}"
    )
    return {"oauth_url": url, "is_demo_mode": False}

@router.get("/oauth/callback")
async def oauth_callback(
    code: str,
    state: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    is_mock = code.startswith("mock_oauth_code_") or (state and state.startswith("demo_mode"))
    user_id = code.replace("mock_oauth_code_", "") if is_mock else state

    if not user_id:
        return RedirectResponse(url="/calendar?connected=false&error=missing_user", status_code=302)

    u_res = await db.execute(select(User).where(User.id == user_id))
    user = u_res.scalar_one_or_none()
    if not user:
        return RedirectResponse(url="/calendar?connected=false&error=user_not_found", status_code=302)

    res = await db.execute(select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id))
    conn = res.scalar_one_or_none()

    if not is_mock and settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                tok_resp = await client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "code": code,
                        "client_id": settings.GOOGLE_CLIENT_ID,
                        "client_secret": settings.GOOGLE_CLIENT_SECRET,
                        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                        "grant_type": "authorization_code",
                    },
                )
                if tok_resp.status_code != 200:
                    return RedirectResponse(url="/calendar?connected=false&error=token_exchange_failed", status_code=302)
                tok_data = tok_resp.json()
                access_token = tok_data.get("access_token")
                refresh_token = tok_data.get("refresh_token")
                expires_in = int(tok_data.get("expires_in", 3600))

                google_email = user.email
                info_resp = await client.get(
                    "https://www.googleapis.com/oauth2/v2/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if info_resp.status_code == 200:
                    google_email = info_resp.json().get("email") or google_email

            if not conn:
                conn = GoogleCalendarConnection(
                    user_id=user.id,
                    access_token=access_token,
                    refresh_token=refresh_token,
                    token_expiry=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
                    calendar_id=google_email,
                    is_active=True,
                    last_sync_at=datetime.now(timezone.utc),
                )
                db.add(conn)
            else:
                conn.access_token = access_token
                if refresh_token:
                    conn.refresh_token = refresh_token
                conn.token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
                conn.calendar_id = google_email
                conn.is_active = True
                conn.last_sync_at = datetime.now(timezone.utc)
            await db.commit()
            return RedirectResponse(
                url=f"/calendar?connected=true&mode=live&email={quote(google_email, safe='')}",
                status_code=302,
            )
        except Exception as e:
            print(f"Google OAuth callback error: {e}", flush=True)
            return RedirectResponse(url="/calendar?connected=false&error=oauth_exception", status_code=302)

    # Local / demo mode link
    if not conn:
        conn = GoogleCalendarConnection(
            user_id=user.id,
            access_token=f"mock_token_{uuid.uuid4().hex[:16]}",
            refresh_token=f"mock_refresh_{uuid.uuid4().hex[:16]}",
            token_expiry=datetime.now(timezone.utc) + timedelta(days=30),
            calendar_id=user.email,
            is_active=True,
            last_sync_at=datetime.now(timezone.utc),
        )
        db.add(conn)
    else:
        conn.access_token = f"mock_token_{uuid.uuid4().hex[:16]}"
        conn.calendar_id = user.email
        conn.is_active = True
        conn.last_sync_at = datetime.now(timezone.utc)
    await db.commit()

    return RedirectResponse(
        url=f"/calendar?connected=true&mode=demo&email={quote(user.email, safe='')}",
        status_code=302,
    )

@router.post("/disconnect")
async def disconnect_calendar(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == current_user.id))
    conn = result.scalar_one_or_none()
    if conn:
        conn.is_active = False
        conn.access_token = None
        conn.refresh_token = None
        await db.commit()
    return {"status": "success", "message": "Google Calendar disconnected."}

@router.get("/events", response_model=List[CalendarEventOut])
async def list_calendar_events(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    entity_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    events: List[CalendarEventOut] = []
    
    # 1. Activities with due dates
    act_q = select(Activity).where(Activity.due_date.is_not(None))
    if entity_type and entity_type != "activity":
        act_q = act_q.where(Activity.id == "none")
    act_res = await db.execute(act_q)
    for act in act_res.scalars().all():
        d = act.due_date
        events.append(CalendarEventOut(
            id=f"act-{act.id}",
            title=f"Activity: {act.name}",
            description=act.description or f"Priority: {act.priority}, Status: {act.status}",
            start_time=datetime.combine(d, datetime.min.time().replace(hour=10)),
            end_time=datetime.combine(d, datetime.min.time().replace(hour=11)),
            entity_type="activity",
            entity_id=act.id,
            google_event_id=f"g_event_act_{act.id[:8]}",
            sync_status="synced"
        ))
        
    # 2. Weekly Reviews
    rev_q = select(WeeklyReview)
    if entity_type and entity_type != "review":
        rev_q = rev_q.where(WeeklyReview.id == "none")
    rev_res = await db.execute(rev_q)
    for rev in rev_res.scalars().all():
        d = rev.actual_meeting_date or rev.scheduled_date
        events.append(CalendarEventOut(
            id=f"rev-{rev.id}",
            title=f"Weekly Review ({'Conducted' if rev.conducted else 'Scheduled'})",
            description=f"Goals: {rev.goals_reviewed or 'G01, G02, G03'}. Status: {rev.status}",
            start_time=datetime.combine(d, datetime.min.time().replace(hour=11)),
            end_time=datetime.combine(d, datetime.min.time().replace(hour=12, minute=30)),
            entity_type="review",
            entity_id=rev.id,
            google_event_id=f"g_event_rev_{rev.id[:8]}",
            sync_status="synced"
        ))
        
    # 3. Conferences
    conf_q = select(Conference).where(Conference.event_date.is_not(None))
    if entity_type and entity_type != "conference":
        conf_q = conf_q.where(Conference.id == "none")
    conf_res = await db.execute(conf_q)
    for conf in conf_res.scalars().all():
        d = conf.event_date
        events.append(CalendarEventOut(
            id=f"conf-{conf.id}",
            title=f"Conference: {conf.name}",
            description=f"Location: {conf.location}. Status: {conf.attendance_status}",
            start_time=datetime.combine(d, datetime.min.time().replace(hour=9)),
            end_time=datetime.combine(d, datetime.min.time().replace(hour=17)),
            entity_type="conference",
            entity_id=conf.id,
            location=conf.location,
            google_event_id=f"g_event_conf_{conf.id[:8]}",
            sync_status="synced"
        ))
        
    # 4. Site Visits
    visit_q = select(SiteVisit).where(SiteVisit.visit_date.is_not(None))
    if entity_type and entity_type != "site_visit":
        visit_q = visit_q.where(SiteVisit.id == "none")
    visit_res = await db.execute(visit_q)
    for visit in visit_res.scalars().all():
        d = visit.visit_date
        events.append(CalendarEventOut(
            id=f"visit-{visit.id}",
            title="Office Site Visit",
            description=f"Attendees: {visit.attendees or 'Team'}. Status: {visit.status}",
            start_time=datetime.combine(d, datetime.min.time().replace(hour=14)),
            end_time=datetime.combine(d, datetime.min.time().replace(hour=15, minute=30)),
            entity_type="site_visit",
            entity_id=visit.id,
            google_event_id=f"g_event_visit_{visit.id[:8]}",
            sync_status="synced"
        ))

    # 5. Candidate Interviews
    if not entity_type or entity_type == "interview":
        iv_res = await db.execute(
            select(CandidateInterview, Candidate)
            .join(Candidate, CandidateInterview.candidate_id == Candidate.id)
            .where(CandidateInterview.interview_date.is_not(None))
        )
        for iv, cand in iv_res.all():
            d = iv.interview_date
            hour, minute = 11, 0
            if iv.interview_time and ":" in iv.interview_time:
                try:
                    parts = iv.interview_time.strip().split(":")
                    hour = max(0, min(23, int(parts[0])))
                    minute = max(0, min(59, int(parts[1][:2])))
                except Exception:
                    hour, minute = 11, 0
            start_dt = datetime.combine(d, datetime.min.time().replace(hour=hour, minute=minute))
            events.append(CalendarEventOut(
                id=f"iv-{iv.id}",
                title=f"Interview: {cand.full_name} ({cand.position})",
                description=f"Time: {iv.interview_time or '11:00'} | Panel: {iv.panel or 'Hiring Panel'} | Status: {iv.status}",
                start_time=start_dt,
                end_time=start_dt + timedelta(hours=1),
                entity_type="interview",
                entity_id=cand.id,
                google_event_id=f"g_event_iv_{iv.id[:8]}",
                sync_status="synced"
            ))
        
    return sorted(events, key=lambda e: e.start_time)

@router.post("/sync", response_model=SyncResultOut)
async def trigger_calendar_sync(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Fetch or auto-create connection record for current user
    res = await db.execute(select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == current_user.id))
    conn = res.scalar_one_or_none()
    if not conn:
        conn = GoogleCalendarConnection(
            user_id=current_user.id,
            access_token=f"mock_synced_{uuid.uuid4().hex[:12]}",
            calendar_id=current_user.email,
            is_active=True,
            last_sync_at=datetime.now(timezone.utc),
        )
        db.add(conn)
    else:
        conn.last_sync_at = datetime.now(timezone.utc)
        if not conn.calendar_id or conn.calendar_id == "primary":
            conn.calendar_id = current_user.email
    
    await db.commit()
    
    # Retrieve all current events
    events = await list_calendar_events(db=db, current_user=current_user)
    is_live = bool(conn.access_token and not str(conn.access_token).startswith("mock_"))
    linked_email = conn.calendar_id if (conn.calendar_id and "@" in conn.calendar_id) else current_user.email
    synced_count = 0
    failed_count = 0
    
    # Register / push event mappings
    for ev in events:
        map_res = await db.execute(
            select(CalendarEventMapping).where(
                and_(
                    CalendarEventMapping.entity_id == ev.entity_id,
                    CalendarEventMapping.entity_type == ev.entity_type,
                    CalendarEventMapping.user_id == current_user.id,
                )
            )
        )
        mapping = map_res.scalar_one_or_none()
        google_event_id = mapping.google_event_id if mapping else (ev.google_event_id or f"gev_{ev.id}")

        if is_live:
            try:
                body = {
                    "summary": ev.title,
                    "description": ev.description or "",
                    "location": ev.location or "",
                    "start": {"dateTime": ev.start_time.isoformat(), "timeZone": "Asia/Kolkata"},
                    "end": {"dateTime": ev.end_time.isoformat(), "timeZone": "Asia/Kolkata"},
                }
                async with httpx.AsyncClient(timeout=15.0) as client:
                    hdr = {"Authorization": f"Bearer {conn.access_token}", "Content-Type": "application/json"}
                    if mapping and mapping.google_event_id and not mapping.google_event_id.startswith("g_event_"):
                        gr = await client.patch(
                            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{mapping.google_event_id}",
                            headers=hdr,
                            json=body,
                        )
                    else:
                        gr = await client.post(
                            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                            headers=hdr,
                            json=body,
                        )
                    if gr.status_code in (200, 201):
                        google_event_id = gr.json().get("id", google_event_id)
                        synced_count += 1
                    else:
                        failed_count += 1
                        continue
            except Exception:
                failed_count += 1
                continue
        else:
            synced_count += 1

        if not mapping:
            mapping = CalendarEventMapping(
                entity_type=ev.entity_type,
                entity_id=ev.entity_id,
                google_event_id=google_event_id,
                user_id=current_user.id,
                last_synced_at=datetime.now(timezone.utc),
                sync_status="synced" if is_live else "local_only",
            )
            db.add(mapping)
        else:
            mapping.google_event_id = google_event_id
            mapping.last_synced_at = datetime.now(timezone.utc)
            mapping.sync_status = "synced" if is_live else "local_only"
    await db.commit()
    
    if is_live:
        msg = f"Synchronized {synced_count} events to live Google Calendar ({linked_email})."
        if failed_count:
            msg += f" {failed_count} failed."
    else:
        msg = (
            f"Registered {synced_count} schedule events locally for {linked_email}. "
            "To push events directly to Google Calendar, configure GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, "
            "and GOOGLE_REDIRECT_URI on Render and reconnect."
        )

    return SyncResultOut(
        synced_count=synced_count,
        failed_count=failed_count,
        message=msg,
        events=events
    )


def _ics_escape(val: str) -> str:
    return (
        str(val or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _ics_dt(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


@router.get("/feed-url")
async def get_calendar_feed_url(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    base = str(request.base_url).rstrip("/")
    feed_url = f"{base}/api/v1/calendar/feed/{current_user.id}.ics"
    return {
        "feed_url": feed_url,
        "email": current_user.email,
        "instructions": "In Google Calendar, click '+' next to 'Other calendars' -> 'From URL' and paste this URL.",
    }


@router.get("/feed/{user_id}.ics")
async def get_calendar_ics_feed(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    u_res = await db.execute(select(User).where(User.id == user_id))
    user = u_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Calendar feed not found.")

    events = await list_calendar_events(db=db, current_user=user)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Finavenue ExecFlow//Management Execution Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:Finavenue ExecFlow ({_ics_escape(user.full_name)})",
        "X-WR-TIMEZONE:Asia/Kolkata",
    ]
    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for ev in events:
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{ev.id}@finavenue-execflow",
            f"DTSTAMP:{now_stamp}",
            f"DTSTART;TZID=Asia/Kolkata:{_ics_dt(ev.start_time)}",
            f"DTEND;TZID=Asia/Kolkata:{_ics_dt(ev.end_time)}",
            f"SUMMARY:{_ics_escape(ev.title)}",
            f"DESCRIPTION:{_ics_escape(ev.description or '')}",
        ])
        if ev.location:
            lines.append(f"LOCATION:{_ics_escape(ev.location)}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    ics_body = "\r\n".join(lines) + "\r\n"

    return Response(
        content=ics_body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'inline; filename="execflow-{user.employee_id or "calendar"}.ics"'},
    )
