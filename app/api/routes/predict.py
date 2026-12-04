"""Directional Prediction API Route.

Executes point-in-time quantitative time-series forecasting (XGBoost/LightGBM)
and multi-agent ensemble synthesis (ML + Gemma 3 12B LLM) through canonical service contracts.
"""

from datetime import date, datetime, timedelta, timezone
import html
import logging
import math
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import (
    get_ensemble_service,
    get_event_providers,
    get_news_provider,
    get_prediction_repository,
    get_prediction_service,
)
from app.events.cleaner import deduplicate_events, filter_events_point_in_time
from app.events.providers.base import BaseEventProvider
from app.news.cleaner import deduplicate_news, filter_news_point_in_time
from app.news.providers.base import BaseNewsProvider
from app.api.schemas import (
    ChartDataResponse,
    ChartForecastPointResponse,
    ChartHistoricalDirectionPointResponse,
    ChartPointResponse,
    DataQualityResponse,
    EnsembleDetailsResponse,
    InstrumentCatalogResponse,
    InstrumentItemResponse,
    LLMExplanationResponse,
    PredictionResponse,
    PredictRequest,
    QuoteContextResponse,
    TargetRangeResponse,
)
from zoneinfo import ZoneInfo
from app.llm.schemas import LLMExplanationResult
from app.database.repository import PredictionRepository
from app.prediction.contract import (
    PredictionDataQuality,
    PredictionRequest as DomainPredictionRequest,
    PredictionResult,
    PredictionStatus,
    QuoteContext,
)
from app.prediction.ensemble import (
    EnsemblePredictionResult,
    EnsembleService,
    EnsembleWeights,
)
from app.prediction.service import PredictionService

logger = logging.getLogger(__name__)

router = APIRouter()


def _sanitize_public_quote_error(msg: Optional[str]) -> Optional[str]:
    """Sanitize internal diagnostics in quote error messages to prevent leakage."""
    if not msg:
        return None
    if any(sep in msg for sep in ("\\", "/", "Traceback", "line ", "Exception")):
        return "Quote retrieval failed. Check server logs."
    return msg


def _map_quote_context(qc: Optional[QuoteContext]) -> Optional[QuoteContextResponse]:
    """Map domain QuoteContext to API QuoteContextResponse schema."""
    if not qc:
        return None
    return QuoteContextResponse(
        symbol=qc.symbol,
        last_price=qc.last_price,
        open_price=getattr(qc, "open_price", None),
        previous_close=getattr(qc, "previous_close", None),
        change=getattr(qc, "change", None),
        change_percent=getattr(qc, "change_percent", None),
        price_timestamp=qc.price_timestamp,
        retrieved_at=qc.retrieved_at,
        source=qc.source,
        session_state=qc.session_state,
        freshness_status=qc.freshness_status,
        is_delayed=qc.is_delayed,
        delay_minutes=qc.delay_minutes,
        price_type=qc.price_type,
        note=qc.note,
        error_message=_sanitize_public_quote_error(qc.error_message),
    )


def _map_data_quality(dq: Optional[PredictionDataQuality]) -> Optional[DataQualityResponse]:
    """Map domain PredictionDataQuality to API DataQualityResponse schema."""
    if not dq:
        return None
    return DataQualityResponse(
        total_bars_fetched=dq.total_bars_fetched,
        cleaned_bars=dq.cleaned_bars,
        warmup_bars_required=dq.warmup_bars_required,
        warmup_complete=dq.warmup_complete,
        latest_bar_timestamp=dq.latest_bar_timestamp,
        missing_feature_count=dq.missing_feature_count,
        is_stale=dq.is_stale,
        stale_days=dq.stale_days,
    )


def _sanitize_and_bound_text(val: Any, max_length: int = 2000) -> str:
    """Sanitize untrusted model text, escape HTML entities, and enforce strict length bounds.

    Ordering & Invariants:
    1. Handle None, non-string types, and malformed inputs safely.
    2. Strip non-printable control characters except standard space/tab/newline.
    3. Apply raw-input length bounding before HTML escaping to prevent runaway expansion.
    4. Escape HTML entities so model output cannot execute or inject markup.
    5. Enforce final max_length bound without slicing any HTML entity in half.
    """
    if val is None:
        return ""
    if not isinstance(val, str):
        val = str(val)

    # Strip non-printable control characters except standard space/tab/newline
    cleaned = "".join(ch for ch in val if ch in ("\n", "\r", "\t") or ch.isprintable()).strip()
    if not cleaned:
        return ""

    # Apply raw-input length bounding before HTML escaping
    raw_bounded = cleaned[:max_length]

    # Escape HTML entities so model-generated text cannot inject markup
    escaped = html.escape(raw_bounded)

    # If escaped text exceeds max_length, truncate cleanly without splitting an entity
    if len(escaped) > max_length:
        suffix = " [truncated]"
        if max_length <= len(suffix):
            candidate = escaped[:max_length]
            last_amp = candidate.rfind("&")
            if last_amp != -1 and candidate.rfind(";", last_amp) == -1:
                candidate = candidate[:last_amp]
            return candidate

        budget = max_length - len(suffix)
        candidate = escaped[:budget]
        # Avoid cutting an HTML entity in half (e.g. '&quot;' -> '&qu')
        last_amp = candidate.rfind("&")
        if last_amp != -1 and candidate.rfind(";", last_amp) == -1:
            candidate = candidate[:last_amp]
        return candidate + suffix

    return escaped


def _sanitize_and_bound_string_list(
    items: Any,
    max_items: int = 25,
    max_item_length: int = 500,
) -> List[str]:
    """Sanitize list of untrusted strings with element-level and collection bounds."""
    if not items:
        return []

    if isinstance(items, dict):
        raw_list = list(items.values())[:max_items]
    elif isinstance(items, (list, tuple, set)):
        raw_list = list(items)[:max_items]
    else:
        raw_list = [items]

    sanitized: List[str] = []
    for elem in raw_list:
        if elem is None:
            continue
        if isinstance(elem, dict):
            val = elem.get("text") or elem.get("summary") or elem.get("content") or str(elem)
        else:
            val = elem
        clean_elem = _sanitize_and_bound_text(val, max_length=max_item_length)
        if clean_elem:
            sanitized.append(clean_elem)
    return sanitized


def _map_llm_explanation(exp: Optional[LLMExplanationResult]) -> Optional[LLMExplanationResponse]:
    """Map domain LLMExplanationResult to API LLMExplanationResponse schema with bounds and HTML escaping."""
    if not exp:
        return None
    raw_status = exp.status.value if hasattr(exp.status, "value") else str(exp.status)
    status_str = _sanitize_and_bound_text(raw_status, max_length=50)

    summary_str = _sanitize_and_bound_text(exp.summary, max_length=2000)
    evidence_list = _sanitize_and_bound_string_list(exp.supporting_evidence, max_items=25, max_item_length=500)
    limitations_list = _sanitize_and_bound_string_list(exp.limitations, max_items=25, max_item_length=500)
    model_str = _sanitize_and_bound_text(exp.model, max_length=100)
    direction_str = _sanitize_and_bound_text(exp.direction, max_length=30) if exp.direction else None
    confidence_str = _sanitize_and_bound_text(exp.confidence, max_length=30) if exp.confidence else None
    disclaimer_str = _sanitize_and_bound_text(exp.disclaimer, max_length=500)

    return LLMExplanationResponse(
        status=status_str,
        summary=summary_str,
        supporting_evidence=evidence_list,
        limitations=limitations_list,
        model=model_str,
        generated_at=exp.generated_at,
        direction=direction_str,
        confidence=confidence_str,
        disclaimer=disclaimer_str,
    )


def _map_ensemble_details(res: EnsemblePredictionResult) -> EnsembleDetailsResponse:
    """Map EnsemblePredictionResult to API EnsembleDetailsResponse schema."""
    tr = None
    if res.target_range:
        tr = TargetRangeResponse(
            lower_bound=res.target_range.lower_bound,
            upper_bound=res.target_range.upper_bound,
            reference_price=res.target_range.reference_price,
            method=res.target_range.method,
        )

    llm_summary = None
    llm_conf = None
    llm_dir = None
    if res.llm_reasoning:
        llm_summary = _sanitize_and_bound_text(res.llm_reasoning.reasoning_summary, max_length=2000)
        llm_conf = _sanitize_and_bound_text(res.llm_reasoning.confidence_assessment, max_length=100)
        raw_dir = (
            res.llm_reasoning.direction.value
            if hasattr(res.llm_reasoning.direction, "value")
            else str(res.llm_reasoning.direction)
        )
        llm_dir = _sanitize_and_bound_text(raw_dir, max_length=30)

    pos_factors = _sanitize_and_bound_string_list(res.integrated_positive_factors, max_items=25, max_item_length=500)
    neg_factors = _sanitize_and_bound_string_list(res.integrated_negative_factors, max_items=25, max_item_length=500)
    downside = _sanitize_and_bound_string_list(res.downside_risks, max_items=25, max_item_length=500)
    sources = _sanitize_and_bound_string_list(res.source_references, max_items=50, max_item_length=200)

    return EnsembleDetailsResponse(
        agreement_status=res.agreement_status.value,
        combined_probability_up=res.combined_probability_up,
        combined_probability_down=res.combined_probability_down,
        weights_used=res.weights_used,
        requested_weights=res.requested_weights,
        fallback_reason=_sanitize_and_bound_text(res.fallback_reason, max_length=500) if res.fallback_reason else None,
        integrated_positive_factors=pos_factors,
        integrated_negative_factors=neg_factors,
        downside_risks=downside,
        source_references=sources,
        target_range=tr,
        llm_direction=llm_dir,
        llm_reasoning_summary=llm_summary,
        llm_confidence=llm_conf,
        explanation=_map_llm_explanation(res.explanation),
    )


def _sanitize_public_error_message(msg: Optional[str], model_name: str, symbol: Optional[str] = None) -> Optional[str]:
    """Sanitize internal diagnostics to prevent filesystem path and exception leakage."""
    if not msg:
        return None
    logger.warning("Internal prediction diagnostic for '%s' (model=%s): %s", symbol or "unknown", model_name, msg)
    lower = msg.lower()
    if "index-specific forecasting model" in lower or "cannot be reused for sectoral index" in lower or "sectoral" in lower or "index" in lower or "broad-market" in lower:
        sym_part = f" for '{symbol}'" if symbol else ""
        return f"Index-specific forecasting model unavailable{sym_part}. BHARTIARTL equity models cannot be reused for sectoral indices."
    if "no trained model artifact found" in lower or "cannot be cross-applied to" in lower or "trained specifically for 'bhartiartl'" in lower:
        sym_part = f" for equity instrument '{symbol}'" if symbol else ""
        return (
            f"No trained model artifact found{sym_part}. "
            f"Default models are trained specifically for 'BHARTIARTL' and cannot be cross-applied to other equities."
        )
    if "artifact not found" in lower or "not found at" in lower:
        return f"Model artifact unavailable for '{model_name}'. Model must be trained and persisted prior to inference."
    if "failed to deserialize" in lower or "failed to load" in lower:
        return f"Model artifact could not be deserialized for '{model_name}'."
    if "unsupported model" in lower:
        return f"Unsupported model architecture '{model_name}'."
    if "feature matrix assembly failed" in lower:
        return f"Feature matrix assembly failed for '{model_name}'."
    if any(sep in msg for sep in ("\\", "/", "Traceback", "line ")):
        return f"Prediction computation failed for '{model_name}'. Check server logs."
    return msg


@router.get(
    "/instruments",
    response_model=InstrumentCatalogResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Registered Instruments and Model Availability",
    description=(
        "Returns the canonical catalog of registered equity and index instruments, "
        "specifying whether each instrument is supported by production models or blocked."
    ),
)
def get_instruments(
    prediction_service: PredictionService = Depends(get_prediction_service),
) -> InstrumentCatalogResponse:
    """Return registered instruments and their model availability status."""
    catalog = prediction_service.get_instrument_catalog()
    items = [
        InstrumentItemResponse(
            symbol=inst["symbol"],
            name=inst["name"],
            instrument_type=inst["instrument_type"],
            exchange=inst.get("exchange", "NSE"),
            status=inst["status"],
            capability_status=inst.get("capability_status"),
            actionable_prerequisite=inst.get("actionable_prerequisite"),
            compatible_models=inst.get("compatible_models", []),
            reason=inst["reason"],
        )
        for inst in catalog
    ]
    supported = sum(1 for i in items if i.status == "SUPPORTED")
    blocked = len(items) - supported
    return InstrumentCatalogResponse(
        instruments=items,
        supported_count=supported,
        blocked_count=blocked,
    )


@router.post(
    "",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute Next-Session Directional Stock Prediction",
    description=(
        "Executes point-in-time directional inference using either pure quantitative ML "
        "(XGBoost, LightGBM) or synthesized Multi-Agent Ensemble (ML + Gemma 3 12B). "
        "Preserves immutable audit trail and calibrated probability blending."
    ),
)
def predict(
    payload: PredictRequest,
    prediction_service: PredictionService = Depends(get_prediction_service),
    ensemble_service: EnsembleService = Depends(get_ensemble_service),
    repository: PredictionRepository = Depends(get_prediction_repository),
    news_provider: BaseNewsProvider = Depends(get_news_provider),
    event_providers: List[BaseEventProvider] = Depends(get_event_providers),
) -> PredictionResponse:
    """Validate request, run inference through existing services, and return structured response."""
    clean_symbol = payload.symbol.strip().upper()
    if not clean_symbol:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Stock symbol cannot be empty or whitespace.",
        )

    # Centralized Model Routing
    from app.prediction.router import model_router
    routing = model_router.route_prediction(
        symbol_or_alias=clean_symbol,
        requested_model=payload.model_name if payload.model_name != "auto" else None,
    )

    if not routing.is_supported:
        from app.api.schemas import PredictionDataQualityResponse
        now_iso = datetime.now(timezone.utc).isoformat()
        return PredictionResponse(
            prediction_id=None,
            symbol=clean_symbol,
            prediction_timestamp=now_iso,
            latest_input_timestamp=None,
            status="MODEL_UNAVAILABLE",
            predicted_direction=None,
            predicted_label=None,
            probability_up=None,
            probability_down=None,
            model_name=payload.model_name or "auto",
            model_version="unavailable",
            is_probability_calibrated=False,
            probability_calibration="uncalibrated",
            data_quality=PredictionDataQualityResponse(
                total_bars_fetched=0,
                cleaned_bars=0,
                warmup_bars_required=34,
                warmup_complete=False,
                latest_bar_timestamp=None,
                missing_feature_count=0,
                is_stale=False,
                stale_days=None,
            ),
            ensemble=None,
            explanation=None,
            quote_context=None,
            capability_status=routing.capability_status.value,
            actionable_prerequisite=routing.actionable_prerequisite,
            routing_metadata=routing.components_selected,
            error_message=_sanitize_public_error_message(routing.reason, payload.model_name or "auto", clean_symbol),
            disclaimer=(
                f"Instrument '{clean_symbol}' is currently unavailable for forecasting: {routing.reason} "
                f"Prerequisite: {routing.actionable_prerequisite or 'None'}"
            ),
        )

    selected_model = routing.routed_model if payload.model_name in ("auto", None) else payload.model_name

    # 1. Handle Multi-Agent Ensemble Synthesis
    if selected_model == "ensemble":
        custom_weights = None
        if payload.ml_weight is not None or payload.llm_weight is not None:
            w_ml = payload.ml_weight if payload.ml_weight is not None else round(1.0 - (payload.llm_weight or 0.0), 6)
            w_llm = payload.llm_weight if payload.llm_weight is not None else round(1.0 - (payload.ml_weight or 0.0), 6)
            if not math.isfinite(w_ml) or not math.isfinite(w_llm) or w_ml < 0.0 or w_llm < 0.0 or (w_ml + w_llm) <= 0.0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Ensemble weights must be non-negative finite numbers and sum to greater than zero.",
                )
            try:
                custom_weights = EnsembleWeights(
                    ml_weight=w_ml,
                    llm_weight=w_llm,
                )
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Invalid ensemble weights: {exc}",
                )

        domain_req = DomainPredictionRequest(
            symbol=clean_symbol,
            model_name="xgboost",  # Base ML engine for ensemble
            as_of_date=payload.as_of_date,
            lookback_days=payload.lookback_days,
            max_stale_days=payload.max_stale_days,
            allow_stale_data=payload.allow_stale_data,
            include_live_quote=payload.include_live_quote,
        )

        # Establish timezone-aware point-in-time information cutoff
        if payload.as_of_date is not None:
            if payload.as_of_date.tzinfo is None:
                cutoff_time = payload.as_of_date.replace(tzinfo=timezone.utc)
            else:
                cutoff_time = payload.as_of_date
        else:
            cutoff_time = datetime.now(timezone.utc)

        # 1a. Acquire and filter point-in-time news articles
        articles = []
        if news_provider is not None:
            try:
                raw_news = news_provider.fetch_news(
                    symbol=clean_symbol,
                    end_date=cutoff_time,
                    limit=20,
                )
                if raw_news:
                    cleaned_news = deduplicate_news(raw_news)
                    news_window = timedelta(days=min(payload.lookback_days, 14))
                    articles = filter_news_point_in_time(
                        cleaned_news.articles,
                        as_of_time=cutoff_time,
                        lookback_window=news_window,
                    )
            except Exception as exc:
                logger.warning(
                    "News acquisition failed for '%s': %s. Continuing ensemble without news context.",
                    clean_symbol,
                    exc,
                )
                articles = []

        # 1b. Acquire and filter point-in-time macro/regulatory events
        events = []
        if event_providers:
            base_symbol = clean_symbol.rsplit(".", 1)[0]
            raw_events = []
            for ep in event_providers:
                try:
                    evs = ep.fetch_events(end_date=cutoff_time, limit=20)
                    if evs:
                        raw_events.extend(evs)
                except Exception as exc:
                    logger.warning(
                        "Event provider '%s' failed: %s. Continuing with remaining providers.",
                        getattr(ep, "name", type(ep).__name__),
                        exc,
                    )
            if raw_events:
                try:
                    cleaned_evs = deduplicate_events(raw_events)
                    events_window = timedelta(days=min(payload.lookback_days, 30))
                    pit_events = filter_events_point_in_time(
                        cleaned_evs.events,
                        as_of_time=cutoff_time,
                        lookback_window=events_window,
                    )
                    # Filter for relevance: general market events or matching this symbol
                    events = [
                        ev for ev in pit_events
                        if not ev.affected_symbols or base_symbol in ev.affected_symbols
                    ]
                except Exception as exc:
                    logger.warning(
                        "Event cleaning or filtering failed: %s. Continuing ensemble without event context.",
                        exc,
                    )
                    events = []

        try:
            ensemble_res = ensemble_service.predict_ensemble(
                request=domain_req,
                articles=articles,
                events=events,
                weights=custom_weights,
                persist=False,  # Single-point persistence handled below to prevent duplicate inserts
            )
        except Exception as exc:
            logger.error("Ensemble prediction service error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Ensemble prediction service encountered an unexpected error.",
            )

        # Retrieve prediction ID if persisted
        pred_id = None
        if payload.persist and ensemble_res.status == PredictionStatus.SUCCESS:
            try:
                canonical_result = ensemble_res.to_prediction_result()
                pred_id = repository.save_prediction(canonical_result)
            except Exception as exc:
                logger.error("Failed to persist ensemble prediction for %s: %s", clean_symbol, exc)

        dq_api = None
        if ensemble_res.ml_prediction and ensemble_res.ml_prediction.data_quality:
            dq_api = _map_data_quality(ensemble_res.ml_prediction.data_quality)

        ens_quote_ctx = ensemble_res.quote_context or (
            ensemble_res.ml_prediction.quote_context if ensemble_res.ml_prediction else None
        )

        ens_reason = None
        if ensemble_res.explanation and ensemble_res.explanation.summary:
            ens_reason = ensemble_res.explanation.summary
        elif ensemble_res.llm_reasoning and ensemble_res.llm_reasoning.reasoning_summary:
            ens_reason = ensemble_res.llm_reasoning.reasoning_summary
        elif ensemble_res.status == PredictionStatus.SUCCESS:
            ens_dir = ensemble_res.combined_direction or "NEUTRAL"
            ens_reason = (
                f"Multi-agent ensemble projects {ens_dir} movement for {clean_symbol} based on "
                f"blended quantitative tree signals and macroeconomic event evidence."
            )

        return PredictionResponse(
            prediction_id=pred_id,
            symbol=ensemble_res.symbol,
            prediction_timestamp=ensemble_res.prediction_timestamp,
            latest_input_timestamp=ensemble_res.latest_input_timestamp,
            status=ensemble_res.status.value,
            predicted_direction=ensemble_res.combined_direction,
            predicted_label=ensemble_res.combined_label,
            probability_up=ensemble_res.combined_probability_up,
            probability_down=ensemble_res.combined_probability_down,
            model_name="ensemble",
            model_version=ensemble_res.model_version,
            is_probability_calibrated=False,
            probability_calibration="uncalibrated",
            data_quality=dq_api,
            ensemble=_map_ensemble_details(ensemble_res),
            explanation=_map_llm_explanation(ensemble_res.explanation),
            reason=ens_reason,
            quote_context=_map_quote_context(ens_quote_ctx),
            capability_status=routing.capability_status.value,
            actionable_prerequisite=routing.actionable_prerequisite,
            routing_metadata=routing.components_selected,
            error_message=_sanitize_public_error_message(ensemble_res.error_message, "ensemble", clean_symbol),
            disclaimer=ensemble_res.disclaimer,
        )

    # 2. Handle Standalone Quantitative ML Prediction (XGBoost / LightGBM)
    if selected_model not in ("xgboost", "lightgbm"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported model architecture '{selected_model}'. Must be 'xgboost', 'lightgbm', or 'ensemble'.",
        )

    domain_req = DomainPredictionRequest(
        symbol=clean_symbol,
        model_name=selected_model,
        as_of_date=payload.as_of_date,
        lookback_days=payload.lookback_days,
        max_stale_days=payload.max_stale_days,
        allow_stale_data=payload.allow_stale_data,
        include_live_quote=payload.include_live_quote,
    )

    try:
        ml_res = prediction_service.predict(domain_req)
    except Exception as exc:
        logger.error("Prediction service failure for %s: %s", clean_symbol, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prediction service encountered an unexpected error.",
        )

    pred_id = None
    if payload.persist and ml_res.status == PredictionStatus.SUCCESS:
        try:
            pred_id = repository.save_prediction(ml_res)
        except Exception as exc:
            logger.error("Failed to persist prediction for %s: %s", clean_symbol, exc)

    ml_reason = None
    if ml_res.status == PredictionStatus.SUCCESS:
        dir_str = ml_res.predicted_direction or "NEUTRAL"
        prob_info = f" with {ml_res.probability_up:.1%} P(UP)" if ml_res.probability_up is not None else ""
        ml_reason = (
            f"Quantitative model {ml_res.model_name.upper()} forecasts {dir_str} return for the next session{prob_info}, "
            f"grounded in momentum and volatility indicators for {clean_symbol}."
        )

    return PredictionResponse(
        prediction_id=pred_id,
        symbol=ml_res.symbol,
        prediction_timestamp=ml_res.prediction_timestamp,
        latest_input_timestamp=ml_res.latest_input_timestamp,
        status=ml_res.status.value,
        predicted_direction=ml_res.predicted_direction,
        predicted_label=ml_res.predicted_label,
        probability_up=ml_res.probability_up,
        probability_down=ml_res.probability_down,
        model_name=ml_res.model_name,
        model_version=ml_res.model_version,
        is_probability_calibrated=ml_res.is_probability_calibrated,
        probability_calibration=ml_res.probability_calibration,
        data_quality=_map_data_quality(ml_res.data_quality),
        ensemble=None,
        reason=ml_reason,
        quote_context=_map_quote_context(ml_res.quote_context),
        capability_status=routing.capability_status.value,
        actionable_prerequisite=routing.actionable_prerequisite,
        routing_metadata=routing.components_selected,
        error_message=_sanitize_public_error_message(ml_res.error_message, selected_model, clean_symbol),
        disclaimer=ml_res.disclaimer,
    )


@router.get(
    "/chart-data",
    response_model=ChartDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Historical and Intraday Chart Observations",
    description="Returns verified historical or intraday candles for interactive charting, plus optional forecast point.",
)
def get_chart_data(
    symbol: str = "BHARTIARTL",
    time_range: str = Query("1m", alias="range"),
    repository: PredictionRepository = Depends(get_prediction_repository),
) -> ChartDataResponse:
    """Return verified time-series data points and optional forward forecast point."""
    clean_symbol = symbol.strip().upper()
    clean_range = time_range.strip().lower()
    if clean_range not in ("today", "5d", "1m", "6m", "1y"):
        clean_range = "1m"

    from app.market.instruments import INSTRUMENT_REGISTRY, is_index, resolve_canonical_symbol
    from app.market.providers.nifty_indices_provider import NiftyIndicesProvider
    from app.market.providers.yfinance_provider import YFinanceProvider, INDEX_SYMBOL_MAP
    import yfinance as yf

    canon_sym = resolve_canonical_symbol(clean_symbol)
    inst_name = INSTRUMENT_REGISTRY[canon_sym].name if canon_sym in INSTRUMENT_REGISTRY else clean_symbol
    now_utc = datetime.now(timezone.utc)
    now_ist_str = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()

    pts: List[ChartPointResponse] = []
    source_name = "yfinance"
    note = "Prices reflect confirmed provider market observations with ~15m exchange delay."

    if canon_sym == "NIFTY_TELECOMMUNICATIONS":
        source_name = "niftyindices.com"
        note = "Official Nifty Indices sectoral index: historical daily closes published at end-of-day."
        nip = NiftyIndicesProvider()
        days_map = {"today": 30, "5d": 30, "1m": 45, "6m": 185, "1y": 370}
        days = days_map.get(clean_range, 45)
        start_dt = now_utc - timedelta(days=days)
        try:
            records = nip.fetch_historical_ohlcv(clean_symbol, start_dt, now_utc)
            if clean_range == "today" and len(records) > 0:
                records = records[-1:]
            elif clean_range == "5d" and len(records) > 5:
                records = records[-5:]
            for r in records:
                pts.append(ChartPointResponse(
                    timestamp=r.timestamp.isoformat(),
                    open=r.open,
                    high=r.high,
                    low=r.low,
                    close=r.close,
                    volume=r.volume,
                ))
        except Exception as exc:
            logger.warning("Failed to fetch NiftyIndices chart data: %s", exc)
    else:
        query_sym = INDEX_SYMBOL_MAP.get(clean_symbol, clean_symbol)
        if not query_sym.startswith("^") and not query_sym.endswith(".NS") and not query_sym.endswith(".BO"):
            query_sym = f"{query_sym}.NS"

        try:
            ticker = yf.Ticker(query_sym)
            if clean_range == "today":
                df = ticker.history(period="1d", interval="5m", auto_adjust=False)
                if df is None or df.empty:
                    df = ticker.history(period="5d", interval="5m", auto_adjust=False)
                    if df is not None and not df.empty:
                        latest_date = df.index[-1].date()
                        df = df[df.index.date == latest_date]
                        note = f"Session closed; displaying latest completed session ({latest_date.strftime('%d %b %Y')})."
            elif clean_range == "5d":
                df = ticker.history(period="5d", interval="15m", auto_adjust=False)
            elif clean_range == "1m":
                df = ticker.history(period="1mo", interval="1d", auto_adjust=False)
            elif clean_range == "6m":
                df = ticker.history(period="6mo", interval="1d", auto_adjust=False)
            elif clean_range == "1y":
                df = ticker.history(period="1y", interval="1d", auto_adjust=False)
            else:
                df = ticker.history(period="1mo", interval="1d", auto_adjust=False)

            if df is not None and not df.empty:
                for idx, row in df.iterrows():
                    ts = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else idx
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
                    else:
                        ts = ts.astimezone(ZoneInfo("Asia/Kolkata"))
                    close_val = float(row["Close"]) if not math.isnan(row["Close"]) else 0.0
                    if close_val <= 0.0:
                        continue
                    open_val = float(row["Open"]) if not math.isnan(row["Open"]) else None
                    high_val = float(row["High"]) if not math.isnan(row["High"]) else None
                    low_val = float(row["Low"]) if not math.isnan(row["Low"]) else None
                    vol_val = int(row["Volume"]) if ("Volume" in row and not math.isnan(row["Volume"])) else None
                    pts.append(ChartPointResponse(
                        timestamp=ts.isoformat(),
                        open=open_val,
                        high=high_val,
                        low=low_val,
                        close=close_val,
                        volume=vol_val,
                    ))
        except Exception as exc:
            logger.warning("Failed to fetch yfinance chart data for %s: %s", clean_symbol, exc)

    # Compute consecutive changes
    for i in range(len(pts)):
        if i == 0:
            pts[i].change = 0.0
            pts[i].change_percent = 0.0
        else:
            prev_c = pts[i-1].close
            diff = pts[i].close - prev_c
            pts[i].change = round(diff, 2)
            pts[i].change_percent = round((diff / prev_c) * 100, 2) if prev_c > 0 else 0.0

    # Build forecast point and genuine historical directional records (read-only)
    f_point = None
    historical_preds: List[ChartHistoricalDirectionPointResponse] = []
    try:
        from app.market.session import NSE_HOLIDAYS_2026, _get_next_trading_day

        def _parse_ist_date(raw_ts: Any) -> Optional[date]:
            if not raw_ts:
                return None
            dt = datetime.fromisoformat(str(raw_ts))
            if dt.tzinfo is not None:
                dt = dt.astimezone(ZoneInfo("Asia/Kolkata"))
            return dt.date()

        recent_preds = repository.list_predictions(symbol=canon_sym, limit=200)
        latest_target_str: Optional[str] = None
        if recent_preds:
            p = recent_preds[0]
            if p.get("predicted_direction") in ("UP", "DOWN") and pts:
                last_pt = pts[-1]
                last_dt = datetime.fromisoformat(last_pt.timestamp)
                next_session_day = _get_next_trading_day(last_dt.date(), NSE_HOLIDAYS_2026)
                latest_target_str = next_session_day.isoformat()
                target_dt = datetime.combine(
                    next_session_day,
                    last_dt.timetz() if last_dt.tzinfo else last_dt.time(),
                ).isoformat()
                f_point = ChartForecastPointResponse(
                    timestamp=target_dt,
                    direction=p["predicted_direction"],
                    reference_price=last_pt.close,
                    predicted_price=None,
                    probability_up=p.get("probability_up"),
                    probability_down=p.get("probability_down"),
                    horizon="Next Trading Session (Close-to-Close)",
                    label=f"Predicted {p['predicted_direction']} (Direction Only — Numerical Forecast Unavailable)",
                )

        # Resolve realized outcomes in-memory from retrieved bars / persisted actuals (never fabricate or write DB)
        pts_by_date = {pt.timestamp[:10]: pt for pt in pts}
        seen_pairs: set[tuple[str, str]] = set()
        for rec in recent_preds:
            direction = rec.get("predicted_direction")
            if direction not in ("UP", "DOWN"):
                continue
            origin_d = _parse_ist_date(rec.get("latest_input_timestamp") or rec.get("prediction_timestamp"))
            if origin_d is None:
                continue
            origin_str = origin_d.isoformat()
            target_str = _get_next_trading_day(origin_d, NSE_HOLIDAYS_2026).isoformat()
            if latest_target_str and target_str >= latest_target_str:
                continue
            pair = (origin_str, target_str)
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            p_up = rec.get("probability_up")
            p_down = rec.get("probability_down")
            prob = p_up if direction == "UP" else p_down

            actual_dir: Optional[str] = None
            actual_close: Optional[float] = None
            ref_close: Optional[float] = None
            actual_ret_pct: Optional[float] = None
            is_correct: Optional[bool] = None

            persisted_actual = repository.get_actual(rec["prediction_id"])
            if persisted_actual and persisted_actual.get("actual_direction") in ("UP", "DOWN"):
                actual_dir = persisted_actual["actual_direction"]
                actual_close = persisted_actual.get("actual_close")
                actual_ret_pct = persisted_actual.get("actual_return")
                is_correct = persisted_actual.get("is_correct")
            else:
                origin_pt = pts_by_date.get(origin_str)
                target_pt = pts_by_date.get(target_str)
                if origin_pt is not None and target_pt is not None and origin_pt.close > 0:
                    ref_close = origin_pt.close
                    actual_close = target_pt.close
                    diff = target_pt.close - origin_pt.close
                    actual_ret_pct = round((diff / origin_pt.close) * 100.0, 2)
                    actual_dir = "UP" if diff >= 0 else "DOWN"
                    is_correct = (actual_dir == direction)

            historical_preds.append(
                ChartHistoricalDirectionPointResponse(
                    prediction_id=rec["prediction_id"],
                    origin_date=origin_str,
                    target_date=target_str,
                    predicted_direction=direction,
                    probability=prob,
                    probability_up=p_up,
                    probability_down=p_down,
                    model_name=rec.get("model_name") or "ensemble",
                    actual_direction=actual_dir,
                    actual_close=actual_close,
                    reference_close=ref_close,
                    actual_return_pct=actual_ret_pct,
                    is_correct=is_correct,
                )
            )
        historical_preds.sort(key=lambda item: (item.target_date, item.origin_date))
    except Exception as exc:
        logger.warning("Could not append forecast point to chart: %s", exc)

    interval_str = "5m" if clean_range == "today" else ("15m" if clean_range == "5d" else "1d")

    return ChartDataResponse(
        symbol=clean_symbol,
        instrument_name=inst_name,
        range=clean_range,
        interval=interval_str,
        data_points=pts,
        forecast_point=f_point,
        historical_predictions=historical_preds,
        historical_numerical_available=False,
        last_updated=now_ist_str,
        source=source_name,
        is_delayed=True,
        session_state="CLOSED" if not pts else None,
        note=note,
    )
