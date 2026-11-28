"""Authentication: login (password + optional TOTP), MFA setup/enable."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user
from ..models import User
from ..schemas import (
    LoginIn,
    MFAEnableIn,
    MFASetupOut,
    TokenOut,
)
from ..security import create_access_token, mfa_uri, new_mfa_secret, verify_mfa, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Account blocked")
    if user.mfa_enabled:
        if not verify_mfa(user.mfa_secret, body.mfa_code):
            raise HTTPException(status_code=401, detail="MFA code required/invalid")
    token = create_access_token(str(user.user_id), user.role, user.organization_id)
    return TokenOut(access_token=token, role=user.role)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"user_id": user.user_id, "email": user.email, "role": user.role,
            "organization_id": user.organization_id, "name": user.name,
            "mfa_enabled": user.mfa_enabled}


@router.post("/mfa/setup", response_model=MFASetupOut)
def mfa_setup(user: User = Depends(current_user), db: Session = Depends(get_db)):
    secret = new_mfa_secret()
    user.mfa_secret = secret
    db.add(user)
    db.commit()
    return MFASetupOut(secret=secret, otpauth_uri=mfa_uri(secret, user.email))


@router.post("/mfa/enable")
def mfa_enable(body: MFAEnableIn, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    if not verify_mfa(user.mfa_secret, body.code):
        raise HTTPException(status_code=400, detail="Invalid MFA code")
    user.mfa_enabled = True
    db.add(user)
    db.commit()
    audit(db, user.email, "mfa.enabled", str(user.user_id),
          organization_id=user.organization_id)
    return {"ok": True, "mfa_enabled": True}