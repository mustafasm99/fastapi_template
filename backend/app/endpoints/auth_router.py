"""Accounts: sign-up, sign-in (cookie or bearer token), sign-out, profile, password, sessions."""

from typing import Annotated

from fastapi import Depends, Request, Response, status

from app.controller.auth_controller import AuthController
from app.core.security import CurrentSession, CurrentUser, clear_session_cookie, client_key, login_limiter, set_session_cookie
from app.db.depend import DBSession
from app.endpoints.base.base_router import BaseRouter
from app.schemas.auth import PasswordChange, SessionOut, SignInRequest, SignUpRequest, TokenOut, UserOut


async def get_auth(session: DBSession) -> AuthController:
    return AuthController(session)


Auth = Annotated[AuthController, Depends(get_auth)]


class AuthRouter(BaseRouter):
    def __init__(self):
        super().__init__(prefix="/api/v1/auth", tags=["auth"])

    def _register_routes(self) -> None:
        self.add_route("POST", "/sign-up", self.sign_up, response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="Create an account (sets the session cookie)")
        self.add_route("POST", "/sign-in", self.sign_in, response_model=UserOut, summary="Sign in (sets the session cookie)")
        self.add_route("POST", "/token", self.token, response_model=TokenOut, summary="Sign in and get a bearer token (mobile, scripts)")
        self.add_route("POST", "/sign-out", self.sign_out, status_code=status.HTTP_204_NO_CONTENT, summary="End this session")
        self.add_route("GET", "/me", self.me, response_model=UserOut, summary="The signed-in user")
        self.add_route("POST", "/me/password", self.change_password, status_code=status.HTTP_204_NO_CONTENT, summary="Change the password (signs out other devices)")
        self.add_route("GET", "/sessions", self.sessions, response_model=list[SessionOut], summary="Signed-in devices")
        self.add_route("DELETE", "/sessions/{session_id}", self.revoke_session, status_code=status.HTTP_204_NO_CONTENT, summary="Sign a device out")

    @staticmethod
    async def sign_up(data: SignUpRequest, request: Request, response: Response, controller: Auth) -> UserOut:
        login_limiter.check(client_key(request))
        user = await controller.sign_up(data)
        set_session_cookie(response, await controller.start_session(user, request.headers.get("user-agent")))
        return UserOut.model_validate(user, from_attributes=True)

    @staticmethod
    async def sign_in(data: SignInRequest, request: Request, response: Response, controller: Auth) -> UserOut:
        login_limiter.check(client_key(request, data.email))
        user = await controller.sign_in(data)
        set_session_cookie(response, await controller.start_session(user, request.headers.get("user-agent")))
        return UserOut.model_validate(user, from_attributes=True)

    @staticmethod
    async def token(data: SignInRequest, request: Request, controller: Auth) -> TokenOut:
        login_limiter.check(client_key(request, data.email))
        user = await controller.sign_in(data)
        token = await controller.start_session(user, request.headers.get("user-agent"))
        return TokenOut(user=UserOut.model_validate(user, from_attributes=True), token=token)

    @staticmethod
    async def sign_out(current: CurrentSession, controller: Auth) -> Response:
        await controller.end_session(current[0])
        response = Response(status_code=status.HTTP_204_NO_CONTENT)
        clear_session_cookie(response)
        return response

    @staticmethod
    async def me(user: CurrentUser) -> UserOut:
        return UserOut.model_validate(user, from_attributes=True)

    @staticmethod
    async def change_password(data: PasswordChange, current: CurrentSession, controller: Auth) -> Response:
        await controller.change_password(current[1], current[0], data)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @staticmethod
    async def sessions(current: CurrentSession, controller: Auth) -> list[SessionOut]:
        rows = await controller.list_sessions(current[1])
        return [SessionOut.model_validate({**s.model_dump(), "current": s.id == current[0].id}) for s in rows]

    @staticmethod
    async def revoke_session(session_id: int, user: CurrentUser, controller: Auth) -> Response:
        await controller.revoke_session(user, session_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)


auth_router = AuthRouter()
