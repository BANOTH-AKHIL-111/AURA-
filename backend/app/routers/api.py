from collections import defaultdict, deque
from datetime import datetime
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

import psycopg
from psycopg_pool import PoolTimeout
from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.core.auth import AccessDenied, Actor, AuthenticationUnavailable
from backend.app.core.rules import TAXONOMY, event, valid_pair
from backend.app.core.transport import TRANSPORT_ERRORS
from backend.app.repositories.postgres import DomainError, fail
from backend.app.schemas.contracts import (
    AnalysisView, ChangeStatus, Feedback, Filters, Intake, Resolution, SignIn, TicketView,
)
from backend.app.services import analytics
from backend.app.services.analysis import run_analysis

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)
LOCAL_ACTOR = Actor(UUID("2388f396-f328-4990-980d-7c440aa37ea0"), "analyst", "Service Desk")
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


class Limit:
    def __init__(self):
        self._windows = defaultdict(deque)
        self._lock = Lock()

    def check(self, key, limit, seconds):
        now = monotonic()
        with self._lock:
            if len(self._windows) >= 5000:
                for old_key in list(self._windows):
                    if self._windows[old_key][-1] < now - 600:
                        del self._windows[old_key]
                if len(self._windows) >= 5000 and key not in self._windows:
                    fail(429, "rate_limited", "Try again shortly.")
            window = self._windows[key]
            while window and window[0] <= now - seconds:
                window.popleft()
            if len(window) >= limit:
                fail(429, "rate_limited", "Try again after the current rate limit window.")
            window.append(now)


def identity(request: Request, token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    settings = request.app.state.settings
    if token is None and settings.app_env == "development" and settings.local_dashboard:
        origin = request.headers.get("origin")
        if (request.client and request.client.host in LOOPBACK_HOSTS
                and request.url.hostname in LOOPBACK_HOSTS
                and not any(name in request.headers for name in (
                    "forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto"
                ))
                and request.headers.get("sec-fetch-site") in {None, "none", "same-origin"}
                and (origin is None or origin == str(request.base_url).rstrip("/"))):
            request.app.state.limit.check(("actor", LOCAL_ACTOR.id), 120, 60)
            return LOCAL_ACTOR
    if token is None or len(token.credentials) > 8192:
        fail(401, "authentication_required", "Sign in to continue.")
    ip = request.client.host if request.client else "unknown"
    request.app.state.limit.check(("auth", ip), 240, 60)
    try:
        actor = request.app.state.auth.identify(token.credentials)
    except AccessDenied:
        fail(403, "invitation_required", "This account must be invited to the service desk.")
    except (AuthenticationUnavailable, *TRANSPORT_ERRORS):
        fail(503, "authentication_unavailable", "Authentication is currently unavailable.")
    except Exception as error:
        event("authentication_failed", error_type=type(error).__name__)
        fail(401, "authentication_required", "Sign in to continue.")
    request.app.state.limit.check(("actor", actor.id), 120, 60)
    return actor


def analyst(actor=Depends(identity)):
    if not actor.analyst:
        fail(403, "analyst_required", "This operation requires an analyst.")
    return actor


def replay_key(key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=100)] = None):
    if not key or key.strip() != key:
        fail(422, "missing_idempotency_key", "Supply a unique Idempotency-Key for this operation.")
    return key


def check_dates(date_from, date_to):
    if any(value is not None and value.utcoffset() is None for value in (date_from, date_to)):
        fail(422, "timezone_required", "Use an ISO date-time with an explicit timezone.")
    if date_from and date_to and date_from >= date_to:
        fail(422, "invalid_date_range", "The end date must follow the start date.")


def check_filters(filters):
    check_dates(filters.date_from, filters.date_to)
    if filters.category and filters.category not in TAXONOMY:
        fail(422, "unknown_taxonomy", "Choose a valid category.")
    if filters.subcategory and (
        (filters.category and not valid_pair(filters.category, filters.subcategory))
        or not any(filters.subcategory in values for values in TAXONOMY.values())
    ):
        fail(422, "unknown_taxonomy", "Choose a valid subcategory.")


def ticket_projection(row, actor, *, summary=False):
    public = TicketView.model_validate(row).model_dump()
    if summary:
        public["description"] = None
        public["resolution_summary"] = None
    if summary or not actor.analyst and row.get("owner_id") != actor.id:
        public["diagnostic_logs"] = None
    return public


def analysis_projection(row, actor):
    if not actor.analyst:
        row = {**row, "evidence": []}
        if row.get("recommendation"):
            row["recommendation"] = {**row["recommendation"], "paths": [
                {key: value for key, value in path.items() if key not in {"historical_ticket_id", "excerpt", "reason"}}
                for path in row["recommendation"]["paths"]
            ]}
    return row


@router.post("/auth/login")
def login(request: Request, body: SignIn):
    ip = request.client.host if request.client else "unknown"
    request.app.state.limit.check(("login", ip), 8, 60)
    try:
        return request.app.state.auth.login(body.email, body.password)
    except AccessDenied:
        fail(403, "invitation_required", "This account must be invited to the service desk.")
    except (AuthenticationUnavailable, *TRANSPORT_ERRORS):
        fail(503, "authentication_unavailable", "Authentication is currently unavailable.")
    except Exception:
        fail(401, "invalid_credentials", "The sign-in details could not be verified.")


@router.get("/session")
def session(actor=Depends(identity)):
    return {"id": actor.id, "role": actor.role, "assignment_group": actor.group}


@router.get("/taxonomy")
def taxonomy(_=Depends(identity)):
    return TAXONOMY


@router.post("/tickets", status_code=201, response_model=TicketView)
def create_ticket(body: Intake, request: Request, actor=Depends(identity), key=Depends(replay_key)):
    row = request.app.state.repo.create(actor, key, request.state.request_id, body.model_dump())
    return ticket_projection(row, actor)


@router.get("/tickets")
def list_tickets(request: Request, filters: Annotated[Filters, Query()], actor=Depends(identity)):
    check_filters(filters)
    page = request.app.state.repo.list(actor, filters)
    page["items"] = [
        {**ticket_projection(row, actor, summary=True), "issue_excerpt": row["description"][:160],
         **({"review_summary": row["review_summary"]} if "review_summary" in row else {})}
        for row in page["items"]
    ]
    return page


@router.get("/tickets/{ticket_id}", response_model=TicketView)
def ticket(ticket_id: UUID, request: Request, actor=Depends(identity)):
    return ticket_projection(request.app.state.repo.get_ticket(actor, ticket_id), actor)


@router.get("/tickets/{ticket_id}/analysis", response_model=AnalysisView)
def latest(ticket_id: UUID, request: Request, actor=Depends(identity)):
    return analysis_projection(request.app.state.repo.get_analysis(actor, ticket_id), actor)


@router.post("/tickets/{ticket_id}/analyze", response_model=AnalysisView, responses={202: {"model": AnalysisView}})
def analyze(ticket_id: UUID, request: Request, response: Response, actor=Depends(identity), key=Depends(replay_key)):
    app = request.app.state
    app.limit.check(("ai-minute", actor.id), 6, 60)
    app.limit.check(("ai-window", actor.id), 30, 600)
    app.limit.check(("ai-global", "all"), 80, 600)
    if not app.ai_slots.acquire(blocking=False):
        fail(429, "analysis_capacity", "Analysis is busy. Retry shortly.")
    try:
        record, attempt, started = app.repo.claim(actor, ticket_id, key, request.state.request_id)
        if started:
            try:
                result = run_analysis(app.settings, app.ai, app.repo, actor, record)
            except Exception:
                try:
                    app.repo.finish(actor, attempt, None, request.state.request_id)
                except (psycopg.Error, PoolTimeout, DomainError):
                    pass
                raise
            attempt = app.repo.finish(actor, attempt, result, request.state.request_id)
        elif attempt["state"] == "running":
            response.status_code = status.HTTP_202_ACCEPTED
            response.headers["Location"] = f"/api/tickets/{ticket_id}/analysis"
        return analysis_projection(attempt, actor)
    finally:
        app.ai_slots.release()


@router.get("/historical-tickets")
def historical_list(request: Request, filters: Annotated[Filters, Query()], actor=Depends(analyst)):
    check_filters(filters)
    return request.app.state.repo.list(actor, filters, history=True)


@router.get("/historical-tickets/{historical_id}")
def historical_ticket(historical_id: str, request: Request, actor=Depends(analyst)):
    if not 1 <= len(historical_id) <= 120:
        fail(422, "invalid_historical_id", "Provide a valid historical ID.")
    return request.app.state.repo.historical(actor, historical_id)


@router.post("/tickets/{ticket_id}/feedback", status_code=201)
def feedback(ticket_id: UUID, body: Feedback, request: Request, actor=Depends(analyst), key=Depends(replay_key)):
    return request.app.state.repo.mutate(actor, ticket_id, "feedback", key, request.state.request_id, body.model_dump())


@router.patch("/tickets/{ticket_id}/status", response_model=TicketView)
def change_status(ticket_id: UUID, body: ChangeStatus, request: Request,
                  actor=Depends(analyst), key=Depends(replay_key)):
    return request.app.state.repo.mutate(actor, ticket_id, "status", key, request.state.request_id, body.model_dump())


@router.post("/tickets/{ticket_id}/resolve", response_model=TicketView)
def resolve(ticket_id: UUID, body: Resolution, request: Request, actor=Depends(analyst), key=Depends(replay_key)):
    return request.app.state.repo.mutate(actor, ticket_id, "resolve", key, request.state.request_id, body.model_dump())


@router.get("/analytics/overview")
def overview(request: Request, date_from: datetime | None = None, date_to: datetime | None = None,
             assignment_group: str | None = Query(None, max_length=120), actor=Depends(identity)):
    check_dates(date_from, date_to)
    return analytics.overview(request.app.state.repo, actor,
                              Filters(date_from=date_from, date_to=date_to, assignment_group=assignment_group))


@router.get("/analytics/mttr")
def mttr(request: Request, date_from: datetime | None = None, date_to: datetime | None = None,
         comparison_group_id: str | None = Query(None, max_length=120), actor=Depends(analyst)):
    check_dates(date_from, date_to)
    return analytics.mttr(request.app.state.repo, actor, date_from, date_to, comparison_group_id)


@router.get("/evaluation/results")
def evaluation(request: Request, run_id: UUID | None = None, actor=Depends(analyst)):
    return request.app.state.repo.evaluation(actor, run_id)
