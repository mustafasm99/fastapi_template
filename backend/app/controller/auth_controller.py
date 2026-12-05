from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.controller.base_controller import BaseController
from app.core.errors import AppError, ConflictError, NotFoundError, UnauthorizedError
from app.core.security import aware, hash_password, new_session_token, session_expiry, verify_password
from app.core.settings import settings
from app.models.auth.user_model import User, UserSession
from app.schemas.auth import PasswordChange, SignInRequest, SignUpRequest


class AuthController(BaseController[User]):
    entity = "user"

    def __init__(self, session: AsyncSession):
        super().__init__(User, session)

    async def by_email(self, email: str) -> User | None:
        return (await self.session.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()

    async def sign_up(self, data: SignUpRequest) -> User:
        if await self.by_email(data.email):
            raise ConflictError("email_taken", "An account with this email already exists. Sign in instead.")
        return await self.create(User(email=data.email.lower(), display_name=data.display_name, password_hash=hash_password(data.password)))

    async def sign_in(self, data: SignInRequest) -> User:
        user = await self.by_email(data.email)
        # verify_password takes the same time when the user does not exist.
        if not verify_password(data.password, user.password_hash if user else None) or user is None or not user.is_active:
            raise UnauthorizedError("invalid_credentials", "Email or password is incorrect")
        return user

    async def start_session(self, user: User, user_agent: str | None) -> str:
        """Creates a session and returns its token (only the hash is stored)."""
        token, token_hash = new_session_token()
        now = datetime.now(timezone.utc)
        self.session.add(UserSession(user_id=user.id, token_hash=token_hash, expires_at=session_expiry(), last_seen_at=now, user_agent=(user_agent or "")[:300] or None))
        user.last_login_at = now
        # The first administrators come from configuration.
        if user.email in settings.ADMIN_EMAILS:
            user.role = "admin"
        await self.session.commit()
        return token

    async def end_session(self, user_session: UserSession) -> None:
        user_session.revoked_at = datetime.now(timezone.utc)
        await self.session.commit()

    async def revoke_all(self, user: User, except_id: int | None = None) -> None:
        query = update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        if except_id is not None:
            query = query.where(UserSession.id != except_id)
        await self.session.execute(query.values(revoked_at=datetime.now(timezone.utc)))

    async def list_sessions(self, user: User) -> list[UserSession]:
        now = datetime.now(timezone.utc)
        rows = (await self.session.execute(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).order_by(UserSession.id.desc()))).scalars()
        return [s for s in rows if aware(s.expires_at) > now]

    async def revoke_session(self, user: User, session_id: int) -> None:
        row = (await self.session.execute(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id))).scalar_one_or_none()
        if row is None or row.revoked_at is not None:
            raise NotFoundError("session")
        await self.end_session(row)

    async def change_password(self, user: User, current: UserSession, data: PasswordChange) -> None:
        if not verify_password(data.current_password, user.password_hash):
            raise AppError("invalid_password", "The current password is incorrect")
        user.password_hash = hash_password(data.new_password)
        # Other devices must sign in again with the new password.
        await self.revoke_all(user, except_id=current.id)
        await self.update(user, {})
