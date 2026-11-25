"""One-off cleanup of Phase 7 smoke-test records created during verification."""
from app.database.session import SessionLocal
from app.models import (
    CitizenComplaint,
    ComplaintStatusEvent,
    Notification,
    User,
)

db = SessionLocal()
try:
    complaint = (
        db.query(CitizenComplaint)
        .filter(CitizenComplaint.reference_id == "ST-20261122-ASRE2P")
        .first()
    )
    user = db.query(User).filter(User.email.like("smoke-%@example.com")).first()

    for notification in db.query(Notification).all():
        payload = notification.payload or {}
        matches_complaint = (
            complaint is not None and payload.get("complaint_id") == complaint.id
        )
        matches_user = user is not None and notification.user_id == user.id
        if matches_complaint or matches_user:
            db.delete(notification)

    if complaint is not None:
        db.query(ComplaintStatusEvent).filter(
            ComplaintStatusEvent.complaint_id == complaint.id
        ).delete(synchronize_session=False)
        db.delete(complaint)
    if user is not None:
        db.delete(user)
    db.commit()
    print("smoke records removed")
except Exception:
    db.rollback()
    raise
finally:
    db.close()
