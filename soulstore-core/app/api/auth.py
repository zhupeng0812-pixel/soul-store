import html
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.config import settings
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import (
    DingtalkBindRequest,
    DingtalkConfigResponse,
    DingtalkLoginRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserInfo,
)
from app.schemas.dingtalk import (
    DingtalkDesktopLoginCompleteRequest,
    DingtalkDesktopLoginCompleteResponse,
    DingtalkDesktopLoginExchangeRequest,
    DingtalkDesktopLoginStartRequest,
    DingtalkDesktopLoginStartResponse,
    DingtalkDesktopLoginStatusResponse,
    DingtalkMobileLoginExchangeRequest,
    DingtalkMobileLoginStartRequest,
    DingtalkMobileLoginStartResponse,
    DingtalkLoginOptionsResponse,
)
from app.services import org_dingtalk_service
from app.services.auth_service import login as do_login
from app.services.auth_service import login_with_dingtalk, refresh_tokens, user_to_info
from app.services.dingtalk_desktop_login_service import (
    complete_dingtalk_desktop_login,
    exchange_dingtalk_desktop_login,
    get_dingtalk_desktop_login_status,
    start_dingtalk_desktop_login,
)
from app.services.dingtalk_mobile_login_service import (
    exchange_dingtalk_mobile_login,
    start_dingtalk_mobile_login,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _render_dingtalk_bridge_page(*, ok: bool, title: str, detail: str) -> HTMLResponse:
    safe_title = html.escape(title)
    safe_detail = html.escape(detail)
    accent = "#16a34a" if ok else "#dc2626"
    label = "Success" if ok else "Failed"
    badge_background = "rgba(22, 163, 74, 0.08)" if ok else "rgba(220, 38, 38, 0.08)"
    body = f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{safe_title}</title>
    <style>
      :root {{
        color-scheme: light;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      }}
      body {{
        margin: 0;
        min-height: 100vh;
        display: grid;
        place-items: center;
        background: #f5f7fb;
        color: #0f172a;
      }}
      main {{
        width: min(480px, calc(100vw - 32px));
        padding: 28px 24px;
        border-radius: 20px;
        background: #ffffff;
        box-shadow: 0 18px 60px rgba(15, 23, 42, 0.12);
      }}
      .badge {{
        display: inline-flex;
        align-items: center;
        padding: 6px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: {accent};
        background: {badge_background};
      }}
      h1 {{
        margin: 16px 0 10px;
        font-size: 26px;
        line-height: 1.2;
      }}
      p {{
        margin: 0;
        color: #475569;
        line-height: 1.65;
      }}
    </style>
  </head>
  <body>
    <main>
      <div class="badge">{label}</div>
      <h1>{safe_title}</h1>
      <p>{safe_detail}</p>
    </main>
  </body>
</html>"""
    return HTMLResponse(content=body, status_code=200 if ok else 400)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await do_login(db, body.username, body.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    return await refresh_tokens(db, body.refresh_token)


@router.get("/dingtalk/login-options", response_model=DingtalkLoginOptionsResponse)
async def dingtalk_login_options(
    db: AsyncSession = Depends(get_db),
):
    items = await org_dingtalk_service.list_public_login_options(db)
    return DingtalkLoginOptionsResponse(organizations=items)


@router.get("/dingtalk/config", response_model=DingtalkConfigResponse)
async def dingtalk_config(
    org_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    if org_id:
        return await org_dingtalk_service.get_public_login_config(db, org_id)

    enabled = bool(
        settings.dingtalk_app_key
        and settings.dingtalk_app_secret
        and settings.dingtalk_redirect_uri
    )
    return DingtalkConfigResponse(
        enabled=enabled,
        app_key=settings.dingtalk_app_key if enabled else "",
        redirect_uri=settings.dingtalk_redirect_uri if enabled else "",
    )


@router.post("/dingtalk", response_model=TokenResponse)
async def auth_dingtalk(
    body: DingtalkLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    return await login_with_dingtalk(db, body.auth_code, org_id=body.org_id)


@router.post("/dingtalk/desktop/start", response_model=DingtalkDesktopLoginStartResponse)
async def start_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginStartRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await start_dingtalk_desktop_login(
        db,
        org_id=body.org_id,
        redirect=body.redirect,
    )
    await db.commit()
    return result


@router.get("/dingtalk/desktop/status", response_model=DingtalkDesktopLoginStatusResponse)
async def get_dingtalk_desktop_auth_status(
    login_id: uuid.UUID,
    poll_token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await get_dingtalk_desktop_login_status(
        db,
        login_id=login_id,
        poll_token=poll_token,
    )
    await db.commit()
    return result


@router.post("/dingtalk/desktop/complete", response_model=DingtalkDesktopLoginCompleteResponse)
async def complete_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginCompleteRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await complete_dingtalk_desktop_login(
        db,
        auth_code=body.auth_code,
        state_token=body.state,
    )
    await db.commit()
    return result


@router.get("/dingtalk/desktop/callback", response_class=HTMLResponse)
async def dingtalk_desktop_callback(
    code: str | None = Query(default=None),
    authCode: str | None = Query(default=None),
    state: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    auth_code = (authCode or code or "").strip()
    state_token = (state or "").strip()
    if not auth_code or not state_token:
        return _render_dingtalk_bridge_page(
            ok=False,
            title="桌面端授权回调无效",
            detail="缺少 code 或 state，请返回 SoulStore Desktop 重新发起钉钉登录。",
        )

    try:
        await complete_dingtalk_desktop_login(
            db,
            auth_code=auth_code,
            state_token=state_token,
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        detail = getattr(exc, "detail", None) or "授权结果写回失败，请返回 SoulStore Desktop 重试。"
        return _render_dingtalk_bridge_page(
            ok=False,
            title="桌面端授权失败",
            detail=str(detail),
        )

    return _render_dingtalk_bridge_page(
        ok=True,
        title="桌面端授权已确认",
        detail="授权结果已经回写到 SoulStore Core。现在可以返回 SoulStore Desktop，应用会继续完成登录。",
    )


@router.post("/dingtalk/desktop/exchange", response_model=TokenResponse)
async def exchange_dingtalk_desktop_auth(
    body: DingtalkDesktopLoginExchangeRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await exchange_dingtalk_desktop_login(
        db,
        login_id=body.login_id,
        poll_token=body.poll_token,
    )
    await db.commit()
    return result


@router.post("/dingtalk/mobile/start", response_model=DingtalkMobileLoginStartResponse)
async def start_dingtalk_mobile_auth(
    body: DingtalkMobileLoginStartRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await start_dingtalk_mobile_login(
        db,
        org_id=body.org_id,
    )
    await db.commit()
    return result


@router.post("/dingtalk/mobile/exchange", response_model=TokenResponse)
async def exchange_dingtalk_mobile_auth(
    body: DingtalkMobileLoginExchangeRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await exchange_dingtalk_mobile_login(
        db,
        auth_code=body.auth_code,
        state_token=body.state,
    )
    await db.commit()
    return result


@router.post("/dingtalk/bind", response_model=UserInfo)
async def bind_dingtalk(
    body: DingtalkBindRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.services.dingtalk_service import exchange_auth_code, get_user_info
    from app.services.org_dingtalk_service import resolve_runtime_login_config
    from app.services.user_service import bind_dingtalk as do_bind

    target_org_id = current_user.org_id or body.org_id
    config = await resolve_runtime_login_config(db, target_org_id)
    token_data = await exchange_auth_code(
        body.auth_code,
        app_key=config.app_key,
        app_secret=config.app_secret,
    )
    dt_access_token = token_data.get("accessToken") or token_data.get("access_token")
    if not dt_access_token:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="钉钉授权失败，未返回 access token",
        )
    dt_user = await get_user_info(dt_access_token)
    user = await do_bind(db, current_user, dt_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


@router.delete("/dingtalk/bind", response_model=UserInfo)
async def unbind_dingtalk(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.services.user_service import unbind_dingtalk as do_unbind

    user = await do_unbind(db, current_user)
    await db.commit()
    await db.refresh(user)
    return user_to_info(user)


@router.post("/logout")
async def logout():
    return {"message": "ok"}


@router.get("/me", response_model=UserInfo)
async def me(current_user: User = Depends(get_current_user)):
    return user_to_info(current_user)
