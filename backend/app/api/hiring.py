import os
import re
import uuid
from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.user import User
from app.models.activity import Activity, RAGStatus
from app.models.notification import Notification
from app.models.hiring import HiringAgency, Candidate, CandidateInterview, ProfessionalReference, Conference
from app.schemas.hiring import (
    HiringAgencyCreate, HiringAgencyUpdate, HiringAgencyOut,
    CandidateCreate, CandidateUpdate, CandidateOut, CandidateInterviewCreate, CandidateInterviewOut,
    CandidateDecisionRequest,
    ProfessionalReferenceCreate, ProfessionalReferenceUpdate, ProfessionalReferenceOut,
    ConferenceCreate, ConferenceUpdate, ConferenceOut, HiringSummaryOut, CVParseOut
)
from app.services.cv_parser import parse_cv_details

router = APIRouter(prefix="/hiring", tags=["Hiring Management"])

# --- AGENCIES ---
@router.get("/agencies", response_model=List[HiringAgencyOut])
async def list_agencies(
    position: Optional[str] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = select(HiringAgency)
    filters = []
    if position:
        filters.append(HiringAgency.position_assigned == position)
    if status:
        filters.append(HiringAgency.status == status)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(HiringAgency.name)
    result = await db.execute(query)
    return result.scalars().all()

@router.post("/agencies", response_model=HiringAgencyOut, status_code=status.HTTP_201_CREATED)
async def create_agency(
    agency_in: HiringAgencyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("management", "goal_owner", "admin", "coordinator"))
):
    agency = HiringAgency(**agency_in.model_dump())
    db.add(agency)
    await db.commit()
    await db.refresh(agency)
    return agency

@router.get("/agencies/{agency_id}", response_model=HiringAgencyOut)
async def get_agency(
    agency_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(HiringAgency).where(HiringAgency.id == agency_id))
    agency = result.scalar_one_or_none()
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    return agency

@router.patch("/agencies/{agency_id}", response_model=HiringAgencyOut)
async def update_agency(
    agency_id: str,
    agency_in: HiringAgencyUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("management", "goal_owner", "admin", "coordinator", "team_member"))
):
    result = await db.execute(select(HiringAgency).where(HiringAgency.id == agency_id))
    agency = result.scalar_one_or_none()
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    for field, val in agency_in.model_dump(exclude_unset=True).items():
        setattr(agency, field, val)
    await db.commit()
    await db.refresh(agency)
    return agency

@router.delete("/agencies/{agency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agency(
    agency_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("management", "admin"))
):
    result = await db.execute(select(HiringAgency).where(HiringAgency.id == agency_id))
    agency = result.scalar_one_or_none()
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    await db.delete(agency)
    await db.commit()
    return None

# --- CANDIDATES ---
@router.get("/candidates", response_model=List[CandidateOut])
async def list_candidates(
    position: Optional[str] = None,
    stage: Optional[str] = None,
    source_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = select(Candidate).options(selectinload(Candidate.interviews))
    filters = []
    if position:
        filters.append(Candidate.position == position)
    if stage:
        filters.append(Candidate.current_stage == stage)
    if source_type:
        filters.append(Candidate.source_type == source_type)
    if filters:
        query = query.where(and_(*filters))
    query = query.order_by(Candidate.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()

@router.post("/candidates/parse-cv", response_model=CVParseOut)
async def parse_candidate_cv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Upload a CV (PDF/DOCX/TXT), save it safely, and extract candidate details."""
    orig_name = file.filename or "candidate_cv.pdf"
    ext = os.path.splitext(orig_name.lower())[1]
    if ext not in (".pdf", ".docx", ".txt"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload a PDF, DOCX, or TXT CV file."
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit."
        )

    safe_name = re.sub(r"[^A-Za-z0-9._\-]", "_", os.path.basename(orig_name))
    stored_name = f"{uuid.uuid4()}_{safe_name}"
    cvs_dir = os.path.join(settings.UPLOAD_DIR, "cvs")
    os.makedirs(cvs_dir, exist_ok=True)
    dest_path = os.path.join(cvs_dir, stored_name)
    with open(dest_path, "wb") as f:
        f.write(content)

    parsed = parse_cv_details(content, orig_name)
    return CVParseOut(
        full_name=parsed.get("full_name"),
        email=parsed.get("email"),
        phone=parsed.get("phone"),
        expected_compensation=parsed.get("expected_compensation"),
        remarks=parsed.get("remarks"),
        cv_filename=orig_name,
        cv_url=f"/uploads/cvs/{stored_name}",
        extracted_text_preview=parsed.get("extracted_text_preview"),
    )

@router.post("/candidates", response_model=CandidateOut, status_code=status.HTTP_201_CREATED)
async def create_candidate(
    candidate_in: CandidateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    candidate = Candidate(**candidate_in.model_dump())
    db.add(candidate)
    await db.commit()
    await db.refresh(candidate)
    result = await db.execute(select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate.id))
    return result.scalar_one()

@router.get("/candidates/{candidate_id}", response_model=CandidateOut)
async def get_candidate(
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate_id))
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate

ALLOWED_STAGE_TRANSITIONS = {
    "source": {"cv_received"},
    "cv_received": {"screening"},
    "screening": {"interview_scheduled", "interview_completed"},
    "interview_scheduled": {"interview_completed", "selected", "on_hold", "rejected"},
    "interview_completed": {"selected", "on_hold", "rejected"},
    "on_hold": {"interview_scheduled", "interview_completed", "selected", "rejected"},
    "selected": {"offer_released"},
    "offer_released": {"joined"},
    "joined": set(),
    "rejected": set(),
}
ADMIN_ONLY_TARGET_STAGES = {"selected", "on_hold", "rejected", "offer_released", "joined"}


async def _create_pending_interview_task_and_alerts(db: AsyncSession, candidate: Candidate, created_by_id: str) -> None:
    """Create a pending high-priority Admin task & alerts until interview Date & Time are scheduled."""
    admin_res = await db.execute(
        select(User).where(User.is_active == True, User.role.in_(["admin", "management"]))
    )
    admins = admin_res.scalars().all()
    primary_admin = next((u for u in admins if u.role == "admin"), admins[0] if admins else None)

    task_title = f"Schedule Interview: {candidate.full_name} ({candidate.position})"
    existing_task_res = await db.execute(
        select(Activity).where(
            Activity.module == "hiring",
            Activity.name == task_title,
            Activity.status != "completed",
        )
    )
    if not existing_task_res.scalar_one_or_none() and primary_admin:
        db.add(Activity(
            name=task_title,
            description=(
                f"Urgent: {candidate.full_name} ({candidate.position}) moved from Screening to Interview. "
                f"Salary Expectation: {candidate.expected_compensation or 'Not specified'}. "
                "Please schedule Interview Date & Time immediately."
            ),
            assigned_to=primary_admin.id,
            created_by=created_by_id,
            priority="high",
            due_date=date.today(),
            status="assigned",
            rag_status=RAGStatus.RED.value,
            module="hiring",
        ))

    for adm in admins:
        db.add(Notification(
            user_id=adm.id,
            type="hiring_interview_pending",
            title="Urgent: Schedule Candidate Interview",
            message=(
                f"{candidate.full_name} ({candidate.position}) moved to Interview stage "
                f"(Expected CTC: {candidate.expected_compensation or 'N/A'}). "
                "Schedule Date & Time as soon as possible."
            ),
            related_entity_type="candidate",
            related_entity_id=candidate.id,
        ))


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
async def update_candidate(
    candidate_id: str,
    candidate_in: CandidateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate_id))
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    update_data = candidate_in.model_dump(exclude_unset=True)
    new_stage = update_data.get("current_stage")
    old_stage = candidate.current_stage

    if new_stage and new_stage != old_stage:
        allowed = ALLOWED_STAGE_TRANSITIONS.get(old_stage, set())
        if new_stage not in allowed:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid stage transition from '{old_stage}' to '{new_stage}'. Follow step-by-step progression."
            )

        if new_stage in ADMIN_ONLY_TARGET_STAGES and current_user.role not in ("admin", "management"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Management / Admin can approve Final, Hold, Reject, Offer, or Joined decisions."
            )

        effective_ctc = (update_data.get("expected_compensation") if "expected_compensation" in update_data else candidate.expected_compensation) or ""
        if new_stage in ("screening", "interview_scheduled", "interview_completed") and not str(effective_ctc).strip():
            raise HTTPException(
                status_code=400,
                detail="Salary Expectations (Expected Compensation) must be filled before moving to Screening / Interview."
            )

        if new_stage in ("selected", "rejected") and old_stage in ("interview_scheduled", "interview_completed", "on_hold"):
            has_scheduled_interview = any(iv.interview_date is not None for iv in (candidate.interviews or []))
            if not has_scheduled_interview:
                raise HTTPException(
                    status_code=400,
                    detail="Please schedule and conduct the Interview Date & Time before making a Final or Reject decision."
                )

        if old_stage == "screening" and new_stage in ("interview_scheduled", "interview_completed"):
            has_interview = any(iv.interview_date is not None for iv in (candidate.interviews or []))
            if not has_interview:
                update_data["current_stage"] = "interview_scheduled"

    for field, val in update_data.items():
        setattr(candidate, field, val)

    if new_stage and new_stage != old_stage and old_stage == "screening" and candidate.current_stage in ("interview_scheduled", "interview_completed"):
        has_interview = any(iv.interview_date is not None for iv in (candidate.interviews or []))
        if not has_interview:
            await _create_pending_interview_task_and_alerts(db, candidate, current_user.id)

    await db.commit()
    refreshed = await db.execute(select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate.id))
    return refreshed.scalar_one()


@router.post("/candidates/{candidate_id}/interviews", response_model=CandidateInterviewOut, status_code=status.HTTP_201_CREATED)
async def add_candidate_interview(
    candidate_id: str,
    interview_in: CandidateInterviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    c_res = await db.execute(select(Candidate).where(Candidate.id == candidate_id))
    candidate = c_res.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if not interview_in.interview_date:
        raise HTTPException(status_code=400, detail="Interview Date is required.")

    payload = interview_in.model_dump(exclude={"candidate_id"})
    interview = CandidateInterview(candidate_id=candidate_id, **payload)
    db.add(interview)

    if candidate.current_stage in ("screening", "interview_scheduled", "on_hold"):
        candidate.current_stage = "interview_scheduled"

    # Mark any pending interview-scheduling Admin tasks as completed
    task_title = f"Schedule Interview: {candidate.full_name} ({candidate.position})"
    pending_tasks_res = await db.execute(
        select(Activity).where(
            Activity.module == "hiring",
            Activity.name == task_title,
            Activity.status != "completed",
        )
    )
    for t in pending_tasks_res.scalars().all():
        t.status = "completed"
        t.last_completed_date = date.today()
        t.rag_status = RAGStatus.GREEN.value

    # Notify Admin/Management that interview has been scheduled
    admin_res = await db.execute(
        select(User).where(User.is_active == True, User.role.in_(["admin", "management"]))
    )
    for adm in admin_res.scalars().all():
        db.add(Notification(
            user_id=adm.id,
            type="hiring_interview_scheduled",
            title="Candidate Interview Scheduled",
            message=(
                f"Interview scheduled for {candidate.full_name} ({candidate.position}) on "
                f"{interview_in.interview_date.isoformat()} at {interview_in.interview_time or 'TBD'}."
            ),
            related_entity_type="candidate",
            related_entity_id=candidate.id,
        ))

    await db.commit()
    await db.refresh(interview)
    return interview


@router.post("/candidates/{candidate_id}/decision", response_model=CandidateOut)
async def decide_candidate_interview(
    candidate_id: str,
    decision_in: CandidateDecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "management"))
):
    """Management / Admin only: Final (selected), Hold (on_hold), or Reject (rejected) after interview."""
    res = await db.execute(
        select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate_id)
    )
    candidate = res.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if candidate.current_stage not in ("interview_scheduled", "interview_completed", "on_hold"):
        raise HTTPException(
            status_code=400,
            detail="Candidate must be in Interview / On Hold stage for Final / Hold / Reject decision."
        )

    interviews = sorted(candidate.interviews or [], key=lambda x: x.created_at, reverse=True)
    if not any(iv.interview_date is not None for iv in interviews):
        raise HTTPException(
            status_code=400,
            detail="Please schedule the Interview Date & Time before making a Final / Hold / Reject decision."
        )

    candidate.current_stage = decision_in.decision
    if decision_in.feedback:
        candidate.remarks = (
            f"{candidate.remarks} | Interview Decision ({decision_in.decision}): {decision_in.feedback}".strip(" |")
            if candidate.remarks
            else f"Interview Decision ({decision_in.decision}): {decision_in.feedback}"
        )

    if interviews:
        latest = interviews[0]
        latest.outcome = decision_in.decision
        latest.status = "on_hold" if decision_in.decision == "on_hold" else "completed"
        if decision_in.feedback:
            latest.feedback = decision_in.feedback

    await db.commit()
    refreshed = await db.execute(
        select(Candidate).options(selectinload(Candidate.interviews)).where(Candidate.id == candidate.id)
    )
    return refreshed.scalar_one()

# --- REFERENCES (Target: 4 calls per week) ---
@router.get("/references", response_model=List[ProfessionalReferenceOut])
async def list_references(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(ProfessionalReference).order_by(ProfessionalReference.created_at.desc()))
    return result.scalars().all()

@router.post("/references", response_model=ProfessionalReferenceOut, status_code=status.HTTP_201_CREATED)
async def create_reference(
    ref_in: ProfessionalReferenceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    ref = ProfessionalReference(**ref_in.model_dump())
    if not ref.owner_id:
        ref.owner_id = current_user.id
    db.add(ref)
    await db.commit()
    await db.refresh(ref)
    return ref

@router.patch("/references/{ref_id}", response_model=ProfessionalReferenceOut)
async def update_reference(
    ref_id: str,
    ref_in: ProfessionalReferenceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(ProfessionalReference).where(ProfessionalReference.id == ref_id))
    ref = result.scalar_one_or_none()
    if not ref:
        raise HTTPException(status_code=404, detail="Reference not found")
    for field, val in ref_in.model_dump(exclude_unset=True).items():
        setattr(ref, field, val)
    await db.commit()
    await db.refresh(ref)
    return ref

# --- CONFERENCES (Target: 1 every 15 days) ---
@router.get("/conferences", response_model=List[ConferenceOut])
async def list_conferences(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Conference).order_by(Conference.event_date.desc().nulls_last()))
    return result.scalars().all()

@router.post("/conferences", response_model=ConferenceOut, status_code=status.HTTP_201_CREATED)
async def create_conference(
    conf_in: ConferenceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    conf = Conference(**conf_in.model_dump())
    if not conf.owner_id:
        conf.owner_id = current_user.id
    db.add(conf)
    await db.commit()
    await db.refresh(conf)
    return conf

@router.patch("/conferences/{conf_id}", response_model=ConferenceOut)
async def update_conference(
    conf_id: str,
    conf_in: ConferenceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(Conference).where(Conference.id == conf_id))
    conf = result.scalar_one_or_none()
    if not conf:
        raise HTTPException(status_code=404, detail="Conference not found")
    for field, val in conf_in.model_dump(exclude_unset=True).items():
        setattr(conf, field, val)
    await db.commit()
    await db.refresh(conf)
    return conf

# --- SUMMARY METRICS ---
@router.get("/summary", response_model=HiringSummaryOut)
async def get_hiring_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    
    agencies_res = await db.execute(select(HiringAgency))
    agencies = agencies_res.scalars().all()
    total_agencies = len(agencies)
    active_agencies = len([a for a in agencies if a.status == "active"])
    underperforming = len([a for a in agencies if a.status == "underperforming"])
    total_cvs = sum(a.total_cvs_received for a in agencies)
    
    candidates_res = await db.execute(select(Candidate))
    candidates = candidates_res.scalars().all()
    total_candidates = len(candidates)
    
    stages = ["source", "cv_received", "screening", "interview_scheduled", "interview_completed", "on_hold", "selected", "offer_released", "joined", "rejected"]
    stage_counts = {s: 0 for s in stages}
    pos_counts = {"Senior Analyst": 0, "Senior BD": 0, "CAT II Fund Manager": 0}
    
    for c in candidates:
        if c.current_stage in stage_counts:
            stage_counts[c.current_stage] += 1
        pos = c.position
        pos_counts[pos] = pos_counts.get(pos, 0) + 1
        
    ref_q = await db.execute(
        select(func.count(ProfessionalReference.id)).where(ProfessionalReference.date_of_contact >= week_start)
    )
    ref_count = ref_q.scalar() or 0
    
    conf_q = await db.execute(
        select(func.count(Conference.id)).where(Conference.event_date >= month_start)
    )
    conf_count = conf_q.scalar() or 0
    
    return HiringSummaryOut(
        total_agencies=total_agencies,
        active_agencies=active_agencies,
        underperforming_agencies=underperforming,
        total_cvs_received=total_cvs,
        total_candidates=total_candidates,
        candidates_by_stage=stage_counts,
        candidates_by_position=pos_counts,
        reference_calls_this_week=ref_count,
        reference_calls_target=4,
        conferences_this_month=conf_count,
        conferences_target=2,
    )
