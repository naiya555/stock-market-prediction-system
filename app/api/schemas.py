"""Pydantic Request and Response Schemas for Phase 13 FastAPI REST API.

Defines typed, validated data contracts for health checks, prediction requests,
historical prediction queries, feedback handling, and macroeconomic/regulatory events.
"""

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Error Schemas
# ---------------------------------------------------------------------------


class ErrorDetail(BaseModel):
    """Detailed error description."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error description")
    details: Any | None = Field(None, description="Optional diagnostic details")


class ErrorResponse(BaseModel):
    """Canonical error response wrapper."""

    error: ErrorDetail


# ---------------------------------------------------------------------------
# Health Check Schemas
# ---------------------------------------------------------------------------


class DependencyStatus(BaseModel):
    """Status diagnostic for an individual system dependency."""

    status: str = Field(..., description="Dependency status: 'ok', 'degraded', or 'unreachable'")
    details: str | None = Field(None, description="Optional diagnostic context without sensitive data")


class HealthResponse(BaseModel):
    """Comprehensive readiness and health response payload."""

    status: str = Field(..., description="High-level application status: 'healthy' or 'degraded'")
    app_name: str = Field(..., description="Application name")
    environment: str = Field(..., description="Active runtime environment")
    timestamp: str = Field(..., description="ISO 8601 UTC timestamp of health evaluation")
    dependencies: dict[str, DependencyStatus] = Field(
        default_factory=dict,
        description="Individual dependency health states",
    )


# ---------------------------------------------------------------------------
# Instrument Catalog Schemas
# ---------------------------------------------------------------------------


class InstrumentItemResponse(BaseModel):
    """Canonical instrument status and model compatibility definition."""

    symbol: str = Field(..., description="Canonical ticker symbol (e.g. 'BHARTIARTL')")
    name: str = Field(..., description="Official human-readable instrument name")
    instrument_type: str = Field(..., description="'EQUITY' or 'INDEX'")
    exchange: str = Field(default="NSE", description="Exchange code")
    status: str = Field(..., description="'SUPPORTED' or 'BLOCKED'")
    capability_status: str | None = Field(default=None, description="Detailed capability status")
    actionable_prerequisite: str | None = Field(default=None, description="Prerequisite required to enable this instrument")
    compatible_models: list[str] = Field(default_factory=list, description="List of compatible model names")
    reason: str = Field(..., description="Availability status rationale or blocking constraint")


class InstrumentCatalogResponse(BaseModel):
    """Collection of registered instruments and their model availability status."""

    instruments: list[InstrumentItemResponse]
    supported_count: int
    blocked_count: int


# ---------------------------------------------------------------------------
# Prediction Schemas
# ---------------------------------------------------------------------------


class PredictRequest(BaseModel):
    """Directional stock movement inference request specification."""

    symbol: str = Field(
        ...,
        min_length=1,
        max_length=30,
        description="NSE/BSE stock or index ticker symbol (e.g. 'BHARTIARTL' or 'NIFTY_TELECOMMUNICATIONS')",
        examples=["BHARTIARTL"],
    )
    model_name: str | None = Field(
        default="auto",
        pattern=r"^(auto|xgboost|lightgbm|ensemble)$",
        description="Model architecture: 'auto' (automatic routing), 'xgboost', 'lightgbm', or 'ensemble'",
    )
    as_of_date: datetime | None = Field(
        default=None,
        description="Point-in-time reference cutoff datetime. Defaults to current UTC time.",
    )
    lookback_days: int = Field(
        default=5 * 365,
        ge=35,
        le=3650,
        description="Historical calendar days requested for technical indicator warmup (min 35)",
    )
    max_stale_days: int = Field(
        default=7,
        ge=1,
        le=90,
        description="Maximum allowable calendar days between latest bar and as_of_date",
    )
    allow_stale_data: bool = Field(
        default=True,
        description="Whether to proceed with inference if market data exceeds staleness threshold",
    )
    persist: bool = Field(
        default=True,
        description="Whether to record the prediction immutably in SQLite database",
    )
    ml_weight: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Custom quantitative ML weight for ensemble synthesis (default 0.70)",
    )
    llm_weight: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Custom qualitative LLM weight for ensemble synthesis (default 0.30)",
    )
    include_live_quote: bool = Field(
        default=True,
        description="Whether to query current verified quote data for price context during live inference",
    )

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("symbol cannot be empty or whitespace.")
        clean = v.strip().upper()
        # Reject control characters (CR, LF, tabs, non-printables)
        if any(ord(c) < 32 or ord(c) == 127 for c in v):
            raise ValueError("symbol contains invalid control characters or line breaks.")
        # Validate against supported ticker grammar (letters, digits, dot, hyphen, underscore, caret)
        if not re.match(r"^[A-Z0-9_\-\.\^]{1,30}$", clean):
            raise ValueError(f"symbol '{clean}' does not match supported ticker format.")
        return clean


class DataQualityResponse(BaseModel):
    """Input data health diagnostics for the prediction observation."""

    total_bars_fetched: int
    cleaned_bars: int
    warmup_bars_required: int
    warmup_complete: bool
    latest_bar_timestamp: str | None = None
    missing_feature_count: int
    is_stale: bool
    stale_days: int | None = None


# Alias for compatibility
PredictionDataQualityResponse = DataQualityResponse


class TargetRangeResponse(BaseModel):
    """Estimated next-session price bounds based on market volatility."""

    lower_bound: float
    upper_bound: float
    reference_price: float
    method: str


class QuoteContextResponse(BaseModel):
    """Observed market quote context distinguishing observed prices from forecasts."""

    symbol: str
    last_price: float | None = None
    price_timestamp: str | None = None
    retrieved_at: str | None = None
    source: str = "none"
    session_state: str = "UNKNOWN"
    freshness_status: str = "UNAVAILABLE"
    is_delayed: bool = True
    delay_minutes: int = 15
    price_type: str = "LAST_TRADED_PRICE"
    open_price: float | None = None
    previous_close: float | None = None
    change: float | None = None
    change_percent: float | None = None
    note: str = (
        "Last traded price reflects observed exchange/provider market data and is NOT a predicted "
        "opening or closing price. The directional model forecasts return direction (UP/DOWN), "
        "not explicit price targets. Quotes from Yahoo Finance are delayed by ~15 minutes."
    )
    error_message: str | None = None


class LLMExplanationResponse(BaseModel):
    """Evidence-grounded qualitative context explanation (Day 55)."""

    status: str
    summary: str
    supporting_evidence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    model: str
    generated_at: str
    direction: str | None = None
    confidence: str | None = None
    disclaimer: str | None = None


class EnsembleDetailsResponse(BaseModel):
    """Detailed multi-agent ensemble synthesis breakdown."""

    agreement_status: str
    combined_probability_up: float | None = None
    combined_probability_down: float | None = None
    weights_used: dict[str, float]
    requested_weights: dict[str, float] | None = None
    fallback_reason: str | None = None
    integrated_positive_factors: list[str]
    integrated_negative_factors: list[str]
    downside_risks: list[str]
    source_references: list[str]
    target_range: TargetRangeResponse | None = None
    llm_direction: str | None = None
    llm_reasoning_summary: str | None = None
    llm_confidence: str | None = None
    explanation: LLMExplanationResponse | None = None


class PredictionResponse(BaseModel):
    """Structured directional prediction inference response."""

    prediction_id: str | None = Field(
        None,
        description="Unique UUID identifier if persisted to database",
    )
    symbol: str
    prediction_timestamp: str
    latest_input_timestamp: str | None = None
    status: str
    predicted_direction: str | None = None
    predicted_label: int | None = None
    probability_up: float | None = None
    probability_down: float | None = None
    model_name: str
    model_version: str
    is_probability_calibrated: bool = False
    probability_calibration: str = "uncalibrated"
    data_quality: DataQualityResponse | None = None
    ensemble: EnsembleDetailsResponse | None = None
    explanation: LLMExplanationResponse | None = None
    reason: str | None = Field(
        None,
        description="One or two concise sentences grounded in actual model features, recent price behaviour and verified events.",
    )
    quote_context: QuoteContextResponse | None = None
    capability_status: str | None = None
    actionable_prerequisite: str | None = None
    routing_metadata: dict[str, Any] | None = None
    error_message: str | None = None
    disclaimer: str


# ---------------------------------------------------------------------------
# History Schemas
# ---------------------------------------------------------------------------


class ActualOutcomeResponse(BaseModel):
    """Verified market outcome linked to a prediction."""

    target_date: str
    actual_direction: str
    actual_label: int
    actual_return: float
    actual_close: float
    reference_close: float | None = None
    source: str
    recorded_at: str


class HistoryItemResponse(BaseModel):
    """Historical prediction record with optional verified outcome."""

    prediction_id: str
    symbol: str
    model_name: str
    model_version: str
    prediction_timestamp: str
    latest_input_timestamp: str | None = None
    status: str
    predicted_direction: str | None = None
    predicted_label: int | None = None
    probability_up: float | None = None
    probability_down: float | None = None
    is_probability_calibrated: bool = False
    probability_calibration: str = "uncalibrated"
    created_at: str
    actual: ActualOutcomeResponse | None = None
    raw_result: dict[str, Any] | None = None
    why_prediction: dict[str, Any] | None = None


class HistoryResponse(BaseModel):
    """Paginated collection of historical predictions."""

    items: list[HistoryItemResponse]
    total: int = Field(..., description="Total count matching filters")
    limit: int = Field(..., description="Pagination limit applied")
    offset: int = Field(..., description="Pagination offset applied")


# ---------------------------------------------------------------------------
# Feedback Schemas
# ---------------------------------------------------------------------------


class FeedbackRequest(BaseModel):
    """Feedback payload for a past prediction."""

    prediction_id: str = Field(..., min_length=1, description="Associated prediction UUID")
    feedback_type: str = Field(
        ...,
        min_length=1,
        description="Feedback category (e.g. 'accuracy_comment', 'flag', 'general')",
    )
    comments: str | None = Field(None, max_length=2000, description="Optional user comments")
    rating: int | None = Field(None, ge=1, le=5, description="Optional 1-5 rating")

    @field_validator("prediction_id", "feedback_type")
    @classmethod
    def validate_identifiers(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Field cannot be empty or whitespace.")
        if any(ord(c) < 32 or ord(c) == 127 for c in v):
            raise ValueError("Field contains invalid control characters or line breaks.")
        if not re.match(r"^[A-Za-z0-9_\-]{1,64}$", clean):
            raise ValueError("Field contains invalid characters; only alphanumeric, dash, and underscore allowed.")
        return clean


class FeedbackResponse(BaseModel):
    """Response acknowledging feedback submission status."""

    status: str
    message: str
    route: str


# ---------------------------------------------------------------------------
# Event Schemas
# ---------------------------------------------------------------------------


class EventItemResponse(BaseModel):
    """Canonical macroeconomic or regulatory announcement item."""

    event_id: str
    title: str
    category: str
    event_type: str
    source_org: str
    published_at: str | None = None
    announced_at: str | None = None
    effective_at: str | None = None
    ingested_at: str
    url: str | None = None
    affected_sectors: list[str]
    affected_symbols: list[str]
    summary: str | None = None
    provider: str
    is_verified: bool


class EventsResponse(BaseModel):
    """Response containing ingested macroeconomic and regulatory events."""

    events: list[EventItemResponse]
    count: int
    providers_queried: list[str]


# ---------------------------------------------------------------------------
# Model Comparison & Evaluation Schemas (Phase 15)
# ---------------------------------------------------------------------------


class ModelPerformanceResponse(BaseModel):
    """Aggregated performance metrics for a specific model architecture."""

    model_name: str
    total_predictions: int
    verified_sessions: int
    pending_sessions: int
    correct_predictions: int
    incorrect_predictions: int
    directional_accuracy: float | None = None
    precision_up: float | None = None
    recall_up: float | None = None
    f1_up: float | None = None
    precision_down: float | None = None
    recall_down: float | None = None
    f1_down: float | None = None
    brier_score: float | None = None


class PairwiseComparisonResponse(BaseModel):
    """Side-by-side performance comparison on identical trading sessions."""

    model_a: str
    model_b: str
    matched_sessions: int
    agreement_count: int
    agreement_rate: float | None = None
    agreement_accuracy: float | None = None
    divergence_count: int
    divergence_rate: float | None = None
    divergence_accuracy_a: float | None = None
    divergence_accuracy_b: float | None = None
    model_a_superior_count: int
    model_b_superior_count: int
    both_correct_count: int
    both_incorrect_count: int
    accuracy_delta: float | None = None


class ModelComparisonResponse(BaseModel):
    """Response containing comparative metrics across Python ML, LLM, and Ensemble."""

    symbol: str | None = None
    total_records_analyzed: int
    models: list[ModelPerformanceResponse]
    pairwise_comparisons: list[PairwiseComparisonResponse]
    ensemble_lift_over_ml: float | None = None
    ensemble_lift_over_llm: float | None = None
    disclaimer: str


# ---------------------------------------------------------------------------
# Chat Assistant Schemas
# ---------------------------------------------------------------------------


class ChatMessage(BaseModel):
    """Single turn in a chat assistant dialogue."""

    role: str = Field(..., pattern=r"^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    """User prompt to the market chat assistant with optional analysis context."""

    message: str = Field(..., min_length=1, max_length=2000, description="User question or inquiry")
    symbol: str | None = Field(None, max_length=30, description="Currently viewed instrument ticker")
    instrument: str | None = Field(None, max_length=30, description="Alias for symbol passed by client")
    prediction_context: dict[str, Any] | None = Field(None, description="Active prediction result context")
    conversation_history: list[ChatMessage] | None = Field(default_factory=list, description="Prior conversation turns")


class ChatResponse(BaseModel):
    """Structured response from the market chat assistant."""

    reply: str
    model: str
    sources: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    timestamp: str


# ---------------------------------------------------------------------------
# Chart Schemas (Phase 5)
# ---------------------------------------------------------------------------


class ChartPointResponse(BaseModel):
    """Single point-in-time observation for interactive charting."""

    timestamp: str
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float
    volume: int | None = None
    change: float | None = None
    change_percent: float | None = None


class ChartForecastPointResponse(BaseModel):
    """Forward-looking directional forecast point cleanly separated from history."""

    timestamp: str
    direction: str
    reference_price: float
    predicted_price: float | None = None
    probability_up: float | None = None
    probability_down: float | None = None
    horizon: str = "Next Trading Session (Close-to-Close)"
    label: str = "Model Forecast Point"


class ChartHistoricalDirectionPointResponse(BaseModel):
    """Verified historical directional prediction record mapped to its target session."""

    prediction_id: str
    origin_date: str
    target_date: str
    predicted_direction: str
    probability: float | None = None
    probability_up: float | None = None
    probability_down: float | None = None
    model_name: str = "ensemble"
    actual_direction: str | None = None
    actual_close: float | None = None
    reference_close: float | None = None
    actual_return_pct: float | None = None
    is_correct: bool | None = None


class ChartDataResponse(BaseModel):
    """Structured payload for live-updating and historical charts."""

    symbol: str
    instrument_name: str | None = None
    range: str
    interval: str
    data_points: list[ChartPointResponse]
    forecast_point: ChartForecastPointResponse | None = None
    historical_predictions: list[ChartHistoricalDirectionPointResponse] = Field(default_factory=list)
    historical_numerical_available: bool = False
    last_updated: str
    source: str
    is_delayed: bool = True
    session_state: str | None = None
    note: str
