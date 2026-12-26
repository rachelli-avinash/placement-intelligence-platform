from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from skills_engine import evaluate_user_skills
from auditlog import log_event

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select, delete, func
from sqlalchemy.orm import Session

from config import GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, JWT_SECRET, BACKEND_URL, FRONTEND_URL
from database import get_db
from deps import require_role
from models import User, GithubConnection, Consent, Evidence
from schemas import EvidenceOut, GithubStatus
from security import encrypt_text, decrypt_text
from routers.profile import get_or_create_profile

router = APIRouter(prefix="/api/github", tags=["github"])
student_only = require_role("student")

GITHUB_API = "https://api.github.com"
CALLBACK_URL = f"{BACKEND_URL}/api/github/callback"
MAX_REPOS = 30


def now():
    return datetime.now(timezone.utc)


def gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def get_connection(db: Session, user: User):
    return db.scalar(select(GithubConnection).where(GithubConnection.user_id == user.id))


def sync_repos(db: Session, user: User, token: str, login: str) -> int:
    """Fetch public repos + languages and replace the user's GitHub evidence."""
    with httpx.Client(timeout=20, headers=gh_headers(token)) as client:
        resp = client.get(
            f"{GITHUB_API}/users/{login}/repos",
            params={"type": "owner", "sort": "pushed", "per_page": 100},
        )
        resp.raise_for_status()
        repos = [r for r in resp.json() if not r["fork"]][:MAX_REPOS]

        items = []
        for repo in repos:
            languages = {}
            lang_resp = client.get(repo["languages_url"])
            if lang_resp.status_code == 200:
                languages = lang_resp.json()
            items.append(Evidence(
                user_id=user.id,
                college_id=user.college_id,
                source="github",
                kind="repo",
                external_id=str(repo["id"]),
                title=repo["name"],
                url=repo["html_url"],
                data={
                    "description": repo.get("description"),
                    "languages": languages,
                    "stars": repo["stargazers_count"],
                    "created_at": repo.get("created_at"),
                    "pushed_at": repo.get("pushed_at"),
                },
            ))

    db.execute(delete(Evidence).where(Evidence.user_id == user.id, Evidence.source == "github"))
    db.add_all(items)
    return len(items)


@router.get("/connect")
def connect(user: User = Depends(student_only)):
    state = jwt.encode(
        {"sub": str(user.id), "purpose": "github_oauth", "exp": now() + timedelta(minutes=10)},
        JWT_SECRET,
        algorithm="HS256",
    )
    # No "scope" on purpose: GitHub then grants read-only access to public data
    params = {"client_id": GITHUB_CLIENT_ID, "redirect_uri": CALLBACK_URL, "state": state}
    return {"url": "https://github.com/login/oauth/authorize?" + urlencode(params)}


@router.get("/callback")
def callback(code: str | None = None, state: str | None = None, db: Session = Depends(get_db)):
    failed = f"{FRONTEND_URL}/profile?github=error"
    if not code or not state:
        return RedirectResponse(failed)

    # The browser arrives here from GitHub without our login token,
    # so the signed "state" tells us which student started the flow.
    try:
        data = jwt.decode(state, JWT_SECRET, algorithms=["HS256"])
        if data.get("purpose") != "github_oauth":
            return RedirectResponse(failed)
        user = db.get(User, int(data["sub"]))
    except (jwt.PyJWTError, ValueError):
        return RedirectResponse(failed)
    if not user or user.role != "student":
        return RedirectResponse(failed)

    try:
        with httpx.Client(timeout=20) as client:
            tok = client.post(
                "https://github.com/login/oauth/access_token",
                data={
                    "client_id": GITHUB_CLIENT_ID,
                    "client_secret": GITHUB_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": CALLBACK_URL,
                },
                headers={"Accept": "application/json"},
            ).json()
            token = tok.get("access_token")
            if not token:
                return RedirectResponse(failed)
            me = client.get(f"{GITHUB_API}/user", headers=gh_headers(token))
            me.raise_for_status()
            me = me.json()
    except (httpx.HTTPError, ValueError):
        return RedirectResponse(failed)

    conn = get_connection(db, user)
    if not conn:
        conn = GithubConnection(user_id=user.id, college_id=user.college_id)
        db.add(conn)
    conn.github_login = me["login"]
    conn.github_id = me["id"]
    conn.token_encrypted = encrypt_text(token)
    conn.connected_at = now()

    db.add(Consent(user_id=user.id, college_id=user.college_id, purpose="github_import", granted_at=now()))
    profile = get_or_create_profile(db, user)
    profile.github_username = me["login"]  # now verified, not just typed in

    try:
        sync_repos(db, user, token, me["login"])
        conn.last_synced_at = now()
    except httpx.HTTPError:
        pass  # connected; the student can press "Refresh" later
    evaluate_user_skills(db, user)
    db.flush()
    log_event(db, college_id=user.college_id, action="github.connect",
              summary="GitHub connected with read-only access; consent granted",
              actor=user, subject=user, entity_type="github_connection", entity_id=conn.id,
              details={"github_login": me["login"], "purpose": "github_import"})
    db.commit()
    return RedirectResponse(f"{FRONTEND_URL}/profile?github=connected")


@router.get("/status", response_model=GithubStatus)
def status(user: User = Depends(student_only), db: Session = Depends(get_db)):
    conn = get_connection(db, user)
    if not conn:
        return GithubStatus(connected=False)
    count = db.scalar(
        select(func.count()).select_from(Evidence)
        .where(Evidence.user_id == user.id, Evidence.source == "github")
    )
    return GithubStatus(
        connected=True,
        github_login=conn.github_login,
        connected_at=conn.connected_at,
        last_synced_at=conn.last_synced_at,
        repo_count=count or 0,
    )


@router.post("/sync")
def sync(user: User = Depends(student_only), db: Session = Depends(get_db)):
    conn = get_connection(db, user)
    if not conn:
        raise HTTPException(400, "GitHub is not connected")
    try:
        count = sync_repos(db, user, decrypt_text(conn.token_encrypted), conn.github_login)
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach GitHub. Please try again.")
    conn.last_synced_at = now()
    evaluate_user_skills(db, user)
    log_event(db, college_id=user.college_id, action="github.sync",
              summary=f"Repositories refreshed ({count} imported)", actor=user, subject=user,
              entity_type="github_connection", entity_id=conn.id)
    db.commit()
    return {"repos": count}


@router.get("/repos", response_model=list[EvidenceOut])
def repos(user: User = Depends(student_only), db: Session = Depends(get_db)):
    return db.scalars(
        select(Evidence)
        .where(Evidence.user_id == user.id, Evidence.source == "github")
        .order_by(Evidence.id)
    ).all()


@router.delete("/connection", status_code=204)
def disconnect(user: User = Depends(student_only), db: Session = Depends(get_db)):
    conn = get_connection(db, user)
    if not conn:
        return
    # Revoke on GitHub's side too, so access really ends
    try:
        httpx.request(
            "DELETE",
            f"{GITHUB_API}/applications/{GITHUB_CLIENT_ID}/grant",
            auth=(GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET),
            json={"access_token": decrypt_text(conn.token_encrypted)},
            headers={"Accept": "application/vnd.github+json"},
            timeout=15,
        )
    except httpx.HTTPError:
        pass  # we still delete our copy below

    db.delete(conn)
    db.execute(delete(Evidence).where(Evidence.user_id == user.id, Evidence.source == "github"))
    for consent in db.scalars(
        select(Consent).where(
            Consent.user_id == user.id,
            Consent.purpose == "github_import",
            Consent.revoked_at.is_(None),
        )
    ):
        consent.revoked_at = now()

    db.flush()
    evaluate_user_skills(db, user)
    log_event(db, college_id=user.college_id, action="github.disconnect",
              summary="GitHub disconnected; consent revoked; token and imported repositories deleted",
              actor=user, subject=user, entity_type="user", entity_id=user.id,
              details={"purpose": "github_import"})
    db.commit()