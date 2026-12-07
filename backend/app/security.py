from dataclasses import dataclass
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import OrganizationMember

bearer = HTTPBearer(auto_error=True)

@dataclass
class Actor:
    user_id: str
    organization_id: str
    branch_id: str
    role: str

def current_actor(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> Actor:
    if not settings.supabase_jwt_secret:
        raise HTTPException(503, "Authentication is not configured")
    try:
        claims = jwt.decode(credentials.credentials, settings.supabase_jwt_secret, algorithms=["HS256"], options={"verify_aud": False})
        user_id = claims.get("sub")
        if not user_id: raise ValueError("Missing subject")
    except (JWTError, ValueError):
        raise HTTPException(401, "Invalid access token")
    meta = claims.get("app_metadata", {})
    query = db.query(OrganizationMember).filter_by(user_id=user_id, is_active=True)
    if meta.get("organization_id"):
        query = query.filter_by(organization_id=meta["organization_id"])
    if meta.get("branch_id"):
        query = query.filter_by(branch_id=meta["branch_id"])
    member = query.first()
    if not member or not member.branch_id:
        raise HTTPException(403, "No active organization and branch membership")
    return Actor(user_id, member.organization_id, member.branch_id, member.role)

def require_roles(*roles):
    def guard(actor: Actor = Depends(current_actor)):
        if actor.role not in roles: raise HTTPException(403, "Insufficient permissions")
        return actor
    return guard
