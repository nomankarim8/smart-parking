from fastapi import APIRouter,Depends,HTTPException,Request,Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.all_models import User,Role,LoginAttempt
from app.core.security import verify_password,create_access_token
from app.schemas.models import LoginRequest,TokenResponse
from app.api.deps import current_user
from app.schemas.models import PasswordChange
from app.core.security import hash_password, verify_password
from app.services.activity import record_activity
from app.models.all_models import PasswordHistory
from app.core.config import settings
from datetime import timedelta
from app.core.datetime_utils import utc_now
from app.core.datetime_utils import utc_now_naive
import secrets

router=APIRouter()

def _normalize_username(username: str) -> str:
    return " ".join(username.strip().split()).casefold()

def _attempt_row(db: Session, scope_type: str, scope_key: str) -> LoginAttempt:
    row = db.query(LoginAttempt).filter_by(scope_type=scope_type, scope_key=scope_key).first()
    if row is None:
        row = LoginAttempt(scope_type=scope_type, scope_key=scope_key, failed_count=0)
        db.add(row)
        db.flush()
    return row

def _login_guard(db: Session, username: str, ip_address: str) -> None:
    now = utc_now_naive()
    for scope_type, scope_key in (("account", username), ("ip", ip_address)):
        row = db.query(LoginAttempt).filter_by(scope_type=scope_type, scope_key=scope_key).first()
        if row and row.locked_until and row.locked_until > now:
            raise HTTPException(429, "Too many login attempts. Try again later.")
        if row and row.locked_until and row.locked_until <= now:
            row.failed_count = 0
            row.locked_until = None
    db.commit()

def _login_failed(db: Session, username: str, ip_address: str, user_id: int | None = None) -> None:
    now = utc_now_naive()
    for scope_type, scope_key in (("account", username), ("ip", ip_address)):
        row = _attempt_row(db, scope_type, scope_key)
        row.failed_count = (row.failed_count or 0) + 1
        if row.failed_count >= settings.LOGIN_MAX_ATTEMPTS:
            row.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
    record_activity(db, user_id, "LOGIN_FAILED", "USER", user_id, {"username": username, "ip": ip_address})
    db.commit()

def _login_succeeded(db: Session, username: str, ip_address: str) -> None:
    db.query(LoginAttempt).filter(
        ((LoginAttempt.scope_type == "account") & (LoginAttempt.scope_key == username))
        | ((LoginAttempt.scope_type == "ip") & (LoginAttempt.scope_key == ip_address))
    ).delete(synchronize_session=False)
    db.commit()

def _set_auth_cookies(response: Response, token: str) -> None:
    csrf = secrets.token_urlsafe(32)
    secure = settings.AUTH_COOKIE_SECURE
    samesite = settings.AUTH_COOKIE_SAMESITE
    response.set_cookie(settings.AUTH_COOKIE_NAME, token, httponly=True, secure=secure, samesite=samesite, max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, path="/")
    response.set_cookie(settings.CSRF_COOKIE_NAME, csrf, httponly=False, secure=secure, samesite=samesite, max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, path="/")

@router.post("/login",response_model=TokenResponse)
def login(payload:LoginRequest, request: Request, response: Response, db:Session=Depends(get_db)):
    username=_normalize_username(payload.username)
    ip_address=request.client.host if request.client else "unknown"
    _login_guard(db, username, ip_address)
    u=db.query(User).filter(User.username.ilike(payload.username.strip())).first()
    if not u or not u.is_active or not verify_password(payload.password,u.password_hash):
        _login_failed(db, username, ip_address, u.user_id if u else None)
        raise HTTPException(401,"Incorrect username or password")
    _login_succeeded(db, username, ip_address)
    token=create_access_token(u.username,u.password_version)
    _set_auth_cookies(response, token)
    return {"access_token":token,"token_type":"bearer","user":{"id":u.user_id,"username":u.username,"name":u.full_name,"role":u.role.role_name,"must_change_password":u.must_change_password}}
@router.get("/me")
def me(user=Depends(current_user)): return {"id":user.user_id,"username":user.username,"name":user.full_name,"role":user.role.role_name,"email":user.email,"must_change_password":user.must_change_password}

@router.post("/change-password")
def change_password(payload:PasswordChange, response: Response, db:Session=Depends(get_db),user=Depends(current_user)):
    if not verify_password(payload.current_password,user.password_hash):
        raise HTTPException(400,"Current password is incorrect")
    if len(payload.new_password)<settings.PASSWORD_MIN_LENGTH:
        raise HTTPException(422,f"New password must contain at least {settings.PASSWORD_MIN_LENGTH} characters")
    if payload.current_password==payload.new_password:
        raise HTTPException(422,"New password must differ from the current password")
    if not (
        any(char.islower() for char in payload.new_password)
        and any(char.isupper() for char in payload.new_password)
        and any(char.isdigit() for char in payload.new_password)
        and any(not char.isalnum() for char in payload.new_password)
    ):
        raise HTTPException(422,"New password must include upper-case, lower-case, numeric, and special characters")
    prior_hashes = [user.password_hash]
    prior_hashes.extend(
        row.password_hash
        for row in db.query(PasswordHistory)
        .filter_by(user_id=user.user_id)
        .order_by(PasswordHistory.history_id.desc())
        .limit(5)
        .all()
    )
    if any(verify_password(payload.new_password, password_hash) for password_hash in prior_hashes):
        raise HTTPException(422,"New password must not reuse a recent password")
    old_hash=user.password_hash
    user.password_hash=hash_password(payload.new_password)
    user.password_changed_at=utc_now_naive()
    user.password_version+=1
    user.must_change_password=False
    db.add(PasswordHistory(user_id=user.user_id,password_hash=old_hash))
    db.flush()
    stale_history_ids=[
        row.history_id
        for row in db.query(PasswordHistory.history_id)
        .filter_by(user_id=user.user_id)
        .order_by(PasswordHistory.history_id.desc())
        .offset(5)
        .all()
    ]
    if stale_history_ids:
        db.query(PasswordHistory).filter(
            PasswordHistory.history_id.in_(stale_history_ids)
        ).delete(synchronize_session=False)
    record_activity(db,user.user_id,"PASSWORD_CHANGED","USER",user.user_id,{"outcome":"SUCCESS"})
    db.commit()
    token = create_access_token(user.username,user.password_version)
    _set_auth_cookies(response, token)
    return {
        "message":"Password changed successfully",
        "access_token":token,
        "token_type":"bearer",
        "user":{"id":user.user_id,"username":user.username,"name":user.full_name,"role":user.role.role_name,"must_change_password":False},
    }

@router.post("/logout")
def logout(response: Response, db: Session = Depends(get_db), _=Depends(current_user)):
    response.delete_cookie(settings.AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(settings.CSRF_COOKIE_NAME, path="/")
    record_activity(db, _.user_id, "LOGOUT", "USER", _.user_id, {"outcome":"SUCCESS"})
    db.commit()
    return {"ok": True}
