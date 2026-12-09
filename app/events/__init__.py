"""Macroeconomic, Regulatory, and External Events Package.

Provides schemas, providers, deduplication, and point-in-time filtering for
RBI monetary policy, SEBI circulars, government announcements, and external market observations.
"""

from app.events.aligner import (
    AlignedEventSession,
    AlignmentStatus,
    EventSessionAligner,
    SessionPhase,
)
from app.events.calendar import (
    IST,
    MARKET_CLOSE_TIME,
    MARKET_OPEN_TIME,
    BaseTradingCalendar,
    ExchangeTradingCalendar,
    MarketDataTradingCalendar,
)
from app.events.cleaner import (
    EventCleaningResult,
    EventDeduplicationSummary,
    deduplicate_events,
    filter_events_point_in_time,
)
from app.events.impact import (
    NON_CAUSAL_DISCLAIMER,
    AggregateImpactSummary,
    EventImpactAnalyzer,
    EventImpactMeasurement,
)
from app.events.providers import (
    SUPPORTED_EXTERNAL_SERIES,
    BaseEventProvider,
    EventProviderError,
    ExternalMarketProvider,
    RBIEventProvider,
    SEBIEventProvider,
)
from app.events.schemas import (
    EventCategory,
    ExternalMarketObservation,
    MacroEvent,
    StructuredEventValue,
)

__all__ = [
    "IST",
    "MARKET_CLOSE_TIME",
    "MARKET_OPEN_TIME",
    "NON_CAUSAL_DISCLAIMER",
    "SUPPORTED_EXTERNAL_SERIES",
    "AggregateImpactSummary",
    "AlignedEventSession",
    "AlignmentStatus",
    "BaseEventProvider",
    "BaseTradingCalendar",
    "EventCategory",
    "EventCleaningResult",
    "EventDeduplicationSummary",
    "EventImpactAnalyzer",
    "EventImpactMeasurement",
    "EventProviderError",
    "EventSessionAligner",
    "ExchangeTradingCalendar",
    "ExternalMarketObservation",
    "ExternalMarketProvider",
    "MacroEvent",
    "MarketDataTradingCalendar",
    "RBIEventProvider",
    "SEBIEventProvider",
    "SessionPhase",
    "StructuredEventValue",
    "deduplicate_events",
    "filter_events_point_in_time",
]
