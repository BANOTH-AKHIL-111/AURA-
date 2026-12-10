from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Level = Literal["low", "medium", "high"]
Priority = Literal["P1", "P2", "P3", "P4"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]
    password: str = Field(min_length=1, max_length=200, repr=False)


class Status(StrEnum):
    open = "open"
    in_progress = "in_progress"
    awaiting_clarification = "awaiting_clarification"
    escalated = "escalated"
    resolved = "resolved"


class Intake(Input):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: Text
    application: Label | None = None
    environment: Label | None = None
    impact: Level | None = None
    urgency: Level | None = None
    affected_users: int | None = Field(None, ge=0, le=10_000_000)
    diagnostic_logs: str | None = Field(None, max_length=8000)


class Classification(Input):
    category: Label | None
    subcategory: Label | None
    proposed_priority: Priority | None
    impact: Level | None
    urgency: Level | None
    confidence: float | None = Field(ge=0, le=1)
    reason: str = Field(min_length=1, max_length=600)
    missing_information: list[str] = Field(max_length=10)
    uncertain: bool


class PathDraft(Input):
    title: Label
    steps: list[Literal["confirm_scope", "check_status", "capture_error", "compare_environment",
                        "verify_connection", "check_peripheral", "confirm_version", "collect_timestamps"]] = Field(
        min_length=1, max_length=5
    )
    historical_ticket_id: Label | None
    excerpt: str | None = Field(max_length=650)
    reason: str = Field(min_length=1, max_length=450)
    prerequisites: str = Field(max_length=400)
    risks: str = Field(max_length=400)


class RecommendationDraft(Input):
    paths: list[PathDraft] = Field(max_length=3)
    clarification: list[str] = Field(max_length=5)
    conflicting_evidence: bool


class Versioned(Input):
    expected_version: int = Field(ge=1)


class Feedback(Versioned):
    analysis_id: UUID | None = None
    rating: Literal["useful", "incorrect", "unresolved"] | None = None
    comment: str | None = Field(None, min_length=1, max_length=1000)
    corrected_category: Label | None = None
    corrected_subcategory: Label | None = None
    corrected_impact: Level | None = None
    corrected_urgency: Level | None = None
    review_outcome: Literal["reviewed"] | None = None


class ChangeStatus(Versioned):
    status: Literal["in_progress", "awaiting_clarification", "escalated"]
    reason: Text


class Resolution(Versioned):
    resolution_summary: Text
    handling_method: Literal["manual", "ai_assisted"]
    used_analysis_id: UUID | None = None
    comparison_group_id: Label | None = None


class Filters(Input):
    q: Label | None = None
    category: Label | None = None
    subcategory: Label | None = None
    priority: Priority | None = None
    application: Label | None = None
    environment: Label | None = None
    assignment_group: Label | None = None
    status: Status | None = None
    review_required: bool | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    cursor: str | None = Field(None, max_length=350)
    limit: int = Field(25, ge=1, le=100)


class TicketView(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    application: str | None = None
    environment: str | None = None
    assignment_group: str | None = None
    diagnostic_logs: str | None = None
    impact: Level | None = None
    urgency: Level | None = None
    affected_users: int | None = None
    category: str | None = None
    subcategory: str | None = None
    priority: Priority | None = None
    status: Status
    handling_method: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None
    recommendation_at: datetime | None = None
    resolution_summary: str | None = None
    version: int


class AnalysisView(BaseModel):
    id: UUID
    ticket_id: UUID
    state: Literal["running", "completed", "failed"]
    classification: Classification | None = None
    effective_priority: Priority | None = None
    retrieval_status: str | None = None
    threshold: float = 0.85
    evidence: list[dict] = Field(default_factory=list)
    recommendation: dict | None = None
    source_type: Literal["historical_grounded", "tentative_ai", "none"] = "none"
    review_required: bool = False
    review_status: str = "not_required"
    reason_codes: list[str] = Field(default_factory=list)
    started_at: datetime
    finished_at: datetime | None = None
    recommended_at: datetime | None = None
    stage_durations_ms: dict[str, float] = Field(default_factory=dict)
