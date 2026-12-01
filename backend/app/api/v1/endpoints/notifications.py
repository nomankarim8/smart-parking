from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.core.database import get_db
from app.models.all_models import Notification
from app.core.datetime_utils import serialize_utc
from app.services.activity import record_activity

router = APIRouter()


def _role_name(user) -> str:
    return getattr(getattr(user, "role", None), "role_name", "")


def _visible_notification_query(db: Session, user):
    query = db.query(Notification)
    if _role_name(user) in {"SUPER_ADMIN", "ADMIN", "OPERATOR"}:
        return query.filter(
            (Notification.recipient_user_id.is_(None))
            | (Notification.recipient_user_id == user.user_id)
        )
    return query.filter(Notification.recipient_user_id == user.user_id)


@router.get("/")
def list_notifications(db: Session = Depends(get_db), _=Depends(current_user)):
    notifications = (
        _visible_notification_query(db, _)
        .order_by(Notification.created_at.desc(), Notification.notification_id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "notification_id": item.notification_id,
            "title": item.title,
            "message": item.message,
            "severity": item.severity,
            "is_read": item.is_read,
            "created_at": serialize_utc(item.created_at),
        }
        for item in notifications
    ]


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _=Depends(current_user),
):
    notification = db.get(Notification, notification_id)
    if not notification:
        raise HTTPException(404, "Notification not found")
    if _role_name(_) not in {"SUPER_ADMIN", "ADMIN", "OPERATOR"} and notification.recipient_user_id != _.user_id:
        raise HTTPException(404, "Notification not found")
    if notification.recipient_user_id is None and _role_name(_) not in {"SUPER_ADMIN", "ADMIN", "OPERATOR"}:
        raise HTTPException(404, "Notification not found")
    notification.is_read = True
    record_activity(db, _.user_id, "NOTIFICATION_ACKNOWLEDGED", "NOTIFICATION", notification.notification_id, {
        "title": notification.title,
        "severity": notification.severity,
        "recipient_user_id": notification.recipient_user_id,
    })
    db.commit()
    return {"notification_id": notification_id, "is_read": True}


@router.post("/read-all")
def mark_all_read(db: Session = Depends(get_db), _=Depends(current_user)):
    query = _visible_notification_query(db, _).filter_by(is_read=False)
    count = query.count()
    query.update(
        {Notification.is_read: True},
        synchronize_session=False,
    )
    record_activity(db, _.user_id, "NOTIFICATIONS_MARK_ALL_READ", "NOTIFICATION", None, {"count": count})
    db.commit()
    return {"ok": True}
