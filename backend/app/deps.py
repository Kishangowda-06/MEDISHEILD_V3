"""Zero-trust request checks: every protected call re-validates the token AND re-reads the user's current
status, role and token version from the database. Nothing is trusted just because it was true at login."""
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import audit
from .database import get_db
from .models import User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def current_user(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(401, "Not signed in.")
    payload = decode_token(creds.credentials)
    if not payload:
        raise HTTPException(401, "Session expired. Please sign in again.")
    user = db.get(User, int(payload["sub"]))
    if (user is None or user.token_version != payload.get("tv") or user.role != payload.get("role")
            or user.status in ("suspended", "rejected")):
        raise HTTPException(401, "Session is no longer valid. Please sign in again.")
    request.state.user = user
    return user


def require(*roles: str, verified: bool = True):
    """Dependency factory: user must hold one of `roles`; doctors/staff must also be admin-verified."""
    def dep(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
        if user.role not in roles:
            audit.log(db, request, user, "access.denied", outcome="denied",
                      target=request.url.path, detail=f"role {user.role} not allowed")
            raise HTTPException(403, "Your role is not allowed to do this.")
        if verified and user.role in ("doctor", "staff") and user.status != "active":
            audit.log(db, request, user, "access.denied", outcome="denied",
                      target=request.url.path, detail="account not verified")
            raise HTTPException(403, "Your account is awaiting administrator verification.")
        return user
    return dep
