from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.auth import COOKIE_NAME, SESSION_MAX_AGE, issue_cookie_value
from app.config import settings

router = APIRouter()


class LoginRequest(BaseModel):
    password: str


class AuthStatus(BaseModel):
    # gate_enabled=False -> the app is open, no login needed
    gate_enabled: bool
    # read_only=True -> public build: the frontend hides every write
    # control (Capture), and the server refuses /api writes outright.
    read_only: bool = False


@router.get("/auth-status", response_model=AuthStatus)
def auth_status():
    """Check whether the administrative authentication gate is enabled.

    Indicates whether the application requires password authentication
    before accessing administrative and content-management features. If the gate
    is disabled, all routes are accessible without logging in.

    Query Parameters:
        None.

    Response:
        AuthStatus: Object indicating gate status:
            - gate_enabled (bool): True if administrative password protection is active.
    """
    return AuthStatus(
        gate_enabled=bool(settings.admin_password),
        read_only=bool(settings.read_only),
    )


@router.post("/login")
def login(body: LoginRequest, response: Response):
    """Authenticate administrator and set session cookie.

    Validates the supplied password against the configured admin password. On
    success, sets an HTTP-only, secure session cookie. If the authentication
    gate is not configured, the login attempt succeeds automatically.

    Request Body:
        body (LoginRequest): Authentication credentials:
            - password (str): The administrator password.

    Response:
        dict: Authentication result:
            - On success: `{"ok": True}` or `{"ok": True, "note": "auth gate is not enabled"}`.
            - On failure: 401 status code with `{"detail": "Wrong password"}`.
    """
    if not settings.admin_password:
        return {"ok": True, "note": "auth gate is not enabled"}
    if body.password != settings.admin_password:
        response.status_code = 401
        return {"detail": "Wrong password"}
    # SameSite=None; Secure so the cookie survives a cross-site hop, which only
    # happens when the frontend is served from a different origin than the API.
    # The Render deploy is same-origin.
    response.set_cookie(
        COOKIE_NAME,
        issue_cookie_value(),
        httponly=True,
        samesite="none",
        secure=True,
        max_age=SESSION_MAX_AGE,
    )
    return {"ok": True}


@router.post("/logout")
def logout(response: Response):
    """Log out administrator and clear the session cookie.

    Deletes the authentication session cookie from the client by instructing
    the browser to remove it.

    Query Parameters:
        None.

    Response:
        dict: Logout confirmation:
            - ok (bool): True indicating the session cookie was cleared.
    """
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}
