import secrets

from fastapi import Header,HTTPException,status
from app.config import settings

async def verify_service_token(
        authorization: str | None = Header(default=None)
):

    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail= "Missing service token"
    )
    scheme, _, token = authorization.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not token
        or not secrets.compare_digest(
            token,
            settings.SERVICE_TOKEN
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid service token"
        )

    return True