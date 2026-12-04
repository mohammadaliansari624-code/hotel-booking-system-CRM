from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, require_roles
from app.core.database import get_db
from app.models import HousekeepingTask, HotelMembership, Room, NotificationOutbox, User

router = APIRouter(prefix="/housekeeping", tags=["Housekeeping"])


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    room_id: UUID | None = None
    assigned_user_id: UUID | None = None
    priority: str = "normal"
    due_date: date | None = None


class TaskUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    assigned_user_id: UUID | None = None


def task_out(task: HousekeepingTask):
    return {
        "id": str(task.id), "title": task.title, "description": task.description,
        "room_id": str(task.room_id) if task.room_id else None,
        "priority": task.priority, "status": task.status,
        "assigned_user_id": str(task.assigned_user_id) if task.assigned_user_id else None,
        "due_date": task.due_date, "created_at": task.created_at,
    }


@router.get("/tasks")
def list_tasks(
    status: str | None = None,
    membership: HotelMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    query = select(HousekeepingTask).where(HousekeepingTask.hotel_id == membership.hotel_id)
    if status:
        if status not in {"pending", "in_progress", "completed", "cancelled"}:
            raise HTTPException(422, "Invalid task status")
        query = query.where(HousekeepingTask.status == status)
    tasks = db.scalars(query.order_by(HousekeepingTask.due_date.asc().nullslast(), HousekeepingTask.created_at.desc()).limit(500)).all()
    room_ids = {task.room_id for task in tasks if task.room_id}
    rooms = db.scalars(select(Room).where(Room.hotel_id == membership.hotel_id, Room.id.in_(room_ids))).all() if room_ids else []
    room_numbers = {room.id: room.room_number for room in rooms}
    return [{**task_out(task), "room_number": room_numbers.get(task.room_id) if task.room_id else None} for task in tasks]


@router.post("/tasks", status_code=201)
def create_task(
    payload: TaskCreate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    if payload.priority not in {"low", "normal", "high", "urgent"}:
        raise HTTPException(422, "Invalid task priority")
    if payload.room_id and not db.scalar(select(Room).where(Room.id == payload.room_id, Room.hotel_id == membership.hotel_id)):
        raise HTTPException(404, "Room not found")
    if payload.assigned_user_id:
        from app.models import HotelMembership as Membership
        assigned = db.scalar(select(Membership).where(
            Membership.hotel_id == membership.hotel_id,
            Membership.user_id == payload.assigned_user_id,
        ))
        if not assigned:
            raise HTTPException(404, "Assigned staff member not found in this hotel")
    task = HousekeepingTask(hotel_id=membership.hotel_id, **payload.model_dump())
    db.add(task)
    db.flush()
    if payload.assigned_user_id:
        staff = db.get(User, payload.assigned_user_id)
        if staff and staff.phone:
            db.add(NotificationOutbox(
                hotel_id=membership.hotel_id, event_type="housekeeping.task_assigned", channel="whatsapp",
                recipient=staff.phone, payload={"body": f"Housekeeping task assigned: {task.title}. Priority: {task.priority}. Due: {task.due_date or 'Not set'}.", "event": {"guest_name": staff.name}},
            ))
        db.add(NotificationOutbox(
            hotel_id=membership.hotel_id, event_type="housekeeping.task_assigned", channel="n8n",
            payload={"event": "housekeeping.task_assigned", "data": {
                "task_id": str(task.id), "title": task.title, "description": task.description,
                "assigned_staff_email": staff.email if staff else None,
                "room_id": str(task.room_id) if task.room_id else None,
                "priority": task.priority, "due_date": str(task.due_date) if task.due_date else None,
            }},
        ))
    db.commit()
    db.refresh(task)
    return task_out(task)


@router.patch("/tasks/{task_id}")
def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    membership: HotelMembership = Depends(require_roles("owner", "admin", "manager", "staff")),
    db: Session = Depends(get_db),
):
    task = db.scalar(select(HousekeepingTask).where(
        HousekeepingTask.id == task_id, HousekeepingTask.hotel_id == membership.hotel_id
    ))
    if not task:
        raise HTTPException(404, "Housekeeping task not found")
    values = payload.model_dump(exclude_unset=True)
    if values.get("status") is not None and values["status"] not in {"pending", "in_progress", "completed", "cancelled"}:
        raise HTTPException(422, "Invalid task status")
    if values.get("priority") is not None and values["priority"] not in {"low", "normal", "high", "urgent"}:
        raise HTTPException(422, "Invalid task priority")
    if values.get("assigned_user_id") is not None:
        from app.models import HotelMembership as Membership
        assigned = db.scalar(select(Membership).where(
            Membership.hotel_id == membership.hotel_id,
            Membership.user_id == values["assigned_user_id"],
        ))
        if not assigned:
            raise HTTPException(404, "Assigned staff member not found in this hotel")
    for key, value in values.items():
        setattr(task, key, value)
    if values.get("status") == "completed" and task.room_id:
        room = db.scalar(select(Room).where(Room.id == task.room_id, Room.hotel_id == membership.hotel_id))
        if room:
            room.cleaning_status = "clean"
    if "assigned_user_id" in values and task.assigned_user_id:
        staff = db.get(User, task.assigned_user_id)
        if staff and staff.phone:
            db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type="housekeeping.task_reassigned", channel="whatsapp", recipient=staff.phone, payload={"body": f"Housekeeping task assigned to you: {task.title}. Priority: {task.priority}.", "event": {"guest_name": staff.name}}))
        db.add(NotificationOutbox(hotel_id=membership.hotel_id, event_type="housekeeping.task_reassigned", channel="n8n", payload={"event": "housekeeping.task_reassigned", "data": {"task_id": str(task.id), "title": task.title, "assigned_staff_email": staff.email if staff else None, "priority": task.priority, "status": task.status}}))
    db.commit()
    db.refresh(task)
    return task_out(task)
