"""Mock AKR server for testing evaluation framework.

This module provides a FastAPI-based mock server that simulates the AKR system
with configurable quality modes for testing evaluation workflows in isolation.
"""

# ruff: noqa: E501, S311

import asyncio
import random
import time
from enum import Enum
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Histogram, Info, make_asgi_app
from pydantic import BaseModel, Field

from akr_evals.core.schemas import AKRResponse

logger = structlog.get_logger()

# Prometheus metrics
query_counter = Counter(
    "mock_akr_queries_total",
    "Total number of queries received",
    ["mode", "category"],
)
error_counter = Counter(
    "mock_akr_errors_total",
    "Total number of errors simulated",
    ["status_code", "mode"],
)
latency_histogram = Histogram(
    "mock_akr_latency_seconds",
    "Query latency in seconds",
    ["mode"],
)
confidence_histogram = Histogram(
    "mock_akr_confidence_score",
    "Confidence scores returned",
    ["mode"],
)
route_counter = Counter(
    "mock_akr_routes_total",
    "Total routes selected",
    ["mode", "route"],
)
server_info = Info("mock_akr_server", "Mock AKR server information")
server_info.info({"version": "1.0.0", "description": "Mock AKR server for evaluation testing"})

# Track server start time
SERVER_START_TIME = time.time()


class QualityMode(str, Enum):
    """Quality modes for mock AKR responses.

    Attributes:
        GOOD: 90% correct routing, 200-500ms latency, 0% errors
        DEGRADED: 70% correct routing, 500-2000ms latency, 5% errors
        BROKEN: 40% correct routing, 100-5000ms latency, 20% errors
    """

    GOOD = "good"
    DEGRADED = "degraded"
    BROKEN = "broken"


class QueryRequest(BaseModel):
    """Request model for /query endpoint.

    Attributes:
        query: User query string
        context: Optional context for the query
        golden_answer: Optional golden answer for controlled testing with degradation
        expected_route: Optional expected route for controlled routing testing
        expected_entities: Optional expected entities for entity-aware degradation
    """

    query: str = Field(..., min_length=1, max_length=5000, description="User query")
    context: dict[str, Any] | None = Field(default=None, description="Optional context")
    golden_answer: str | None = Field(
        default=None, description="Optional golden answer for controlled degradation testing"
    )
    expected_route: str | None = Field(
        default=None, description="Optional expected route for controlled routing"
    )
    expected_entities: list[str] | None = Field(
        default=None, description="Optional expected entities for entity-aware degradation"
    )


class ModeConfig(BaseModel):
    """Configuration for each quality mode.

    Attributes:
        correct_route_prob: Probability of correct routing (0.0-1.0)
        min_latency_ms: Minimum response latency in milliseconds
        max_latency_ms: Maximum response latency in milliseconds
        error_rate: Probability of returning an error (0.0-1.0)
        min_confidence: Minimum confidence score
        max_confidence: Maximum confidence score
    """

    correct_route_prob: float = Field(..., ge=0.0, le=1.0)
    min_latency_ms: int = Field(..., ge=0)
    max_latency_ms: int = Field(..., ge=0)
    error_rate: float = Field(..., ge=0.0, le=1.0)
    min_confidence: float = Field(..., ge=0.0, le=1.0)
    max_confidence: float = Field(..., ge=0.0, le=1.0)


# Mode configurations
MODE_CONFIGS = {
    QualityMode.GOOD: ModeConfig(
        correct_route_prob=0.9,
        min_latency_ms=200,
        max_latency_ms=500,
        error_rate=0.0,
        min_confidence=0.85,
        max_confidence=0.98,
    ),
    QualityMode.DEGRADED: ModeConfig(
        correct_route_prob=0.7,
        min_latency_ms=500,
        max_latency_ms=2000,
        error_rate=0.05,
        min_confidence=0.6,
        max_confidence=0.8,
    ),
    QualityMode.BROKEN: ModeConfig(
        correct_route_prob=0.4,
        min_latency_ms=100,
        max_latency_ms=5000,
        error_rate=0.2,
        min_confidence=0.3,
        max_confidence=0.6,
    ),
}


# Response templates for different categories
RESPONSE_TEMPLATES = {
    "onboarding": {
        "doc": "To set up your development environment, {details}. This process typically takes about 30 minutes.",
        "search": "Based on recent onboarding guides, {details}. Check the #engineering channel for updates.",
        "expert": "For personalized onboarding assistance, {details}. Your assigned buddy can help with specific setup issues.",
    },
    "debugging": {
        "doc": "For debugging {issue}, consult the troubleshooting guide which covers {details}.",
        "search": "Recent issues similar to yours show {details}. Check Slack threads from the past week.",
        "expert": "This debugging issue requires expert assistance. {details}. Please escalate to the platform team.",
    },
    "architecture": {
        "doc": "The architecture for {component} follows {details}. See the design docs for complete specifications.",
        "search": "Based on recent architecture discussions, {details}. Review the ADR repository for context.",
        "expert": "For architectural decisions about {component}, {details}. Schedule time with the architecture review board.",
    },
    "incidents": {
        "doc": "During an incident involving {issue}, follow the runbook: {details}.",
        "search": "Similar incidents in the past involved {details}. Check incident reports for patterns.",
        "expert": "For critical incident response, {details}. Page the on-call engineer immediately.",
    },
    "policy": {
        "doc": "According to company policy on {topic}, {details}. This policy was last updated recently.",
        "search": "Based on policy updates, {details}. Check the #announcements channel for recent changes.",
        "expert": "For policy clarification on {topic}, {details}. Contact HR or legal for official interpretation.",
    },
}


# Possible routes for each category
CATEGORY_ROUTES = {
    "onboarding": ["doc", "search", "expert"],
    "debugging": ["doc", "search", "expert"],
    "architecture": ["doc", "search", "expert"],
    "incidents": ["doc", "search", "expert"],
    "policy": ["doc", "search", "expert"],
}


# Default sources for each route
ROUTE_SOURCES = {
    "doc": ["internal_docs", "confluence", "notion"],
    "search": ["slack_history", "github_issues", "jira"],
    "expert": ["expert_db", "team_directory", "on_call"],
}


class MockAKRServer:
    """Mock AKR server with configurable quality modes.

    This class encapsulates the state and logic for the mock server,
    allowing mode switching and response generation.
    """

    def __init__(self, initial_mode: QualityMode = QualityMode.GOOD) -> None:
        """Initialize mock server with a quality mode.

        Args:
            initial_mode: Initial quality mode (default: GOOD)
        """
        self.current_mode = initial_mode
        logger.info("mock_akr_initialized", mode=initial_mode.value)

    def set_mode(self, mode: QualityMode) -> None:
        """Set the current quality mode.

        Args:
            mode: Quality mode to switch to
        """
        self.current_mode = mode
        logger.info("mock_akr_mode_changed", mode=mode.value)

    def _detect_category(self, query: str) -> str:
        """Detect category from query keywords.

        Args:
            query: User query string

        Returns:
            Detected category (onboarding, debugging, architecture, incidents, policy)
        """
        query_lower = query.lower()

        # Simple keyword-based detection
        if any(
            keyword in query_lower
            for keyword in ["setup", "install", "getting started", "onboard", "new"]
        ):
            return "onboarding"
        if any(
            keyword in query_lower
            for keyword in ["debug", "error", "bug", "issue", "crash", "fail"]
        ):
            return "debugging"
        if any(
            keyword in query_lower
            for keyword in ["architecture", "design", "system", "component", "service"]
        ):
            return "architecture"
        if any(
            keyword in query_lower
            for keyword in ["incident", "outage", "down", "alert", "critical"]
        ):
            return "incidents"
        if any(keyword in query_lower for keyword in ["policy", "rule", "compliance", "legal"]):
            return "policy"

        # Default to onboarding
        return "onboarding"

    def _select_route(
        self, category: str, correct: bool, expected_route: str | None = None
    ) -> str:
        """Select a route based on whether it should be correct.

        Args:
            category: Detected category
            correct: Whether to return the correct route
            expected_route: The expected correct route (if known)

        Returns:
            Selected route
        """
        routes = CATEGORY_ROUTES.get(category, ["doc", "search", "expert"])

        if correct:
            # If we know the expected route, return it; otherwise default to 'doc'
            return expected_route if expected_route else "doc"

        # For incorrect routing, pick a different route
        correct_route = expected_route if expected_route else "doc"
        incorrect_routes = [r for r in routes if r != correct_route]
        return random.choice(incorrect_routes) if incorrect_routes else random.choice(routes)

    def _degrade_answer(
        self, golden_answer: str, expected_entities: list[str] | None = None
    ) -> str:
        """Apply entity-aware degradation to a golden answer based on mode.

        This method applies context-aware degradation that preserves sentences
        containing expected entities in GOOD mode, ensuring high pass rates while
        still demonstrating realistic degradation behavior.

        Args:
            golden_answer: The reference answer to degrade
            expected_entities: List of entities that should be preserved (if possible)

        Returns:
            Degraded answer text based on current mode and entity awareness
        """
        logger.debug(
            "degrade_answer_called",
            has_entities=expected_entities is not None,
            entity_count=len(expected_entities) if expected_entities else 0,
            mode=self.current_mode.value,
        )

        # If no entities provided, fall back to simple degradation
        if not expected_entities:
            logger.debug("no_entities_using_simple_degrade")
            return self._simple_degrade(golden_answer)

        # Parse into sentences (handle various sentence endings)
        import re

        sentences = re.split(r"(?<=[.!?])\s+", golden_answer)

        # Identify which sentences contain expected entities
        entity_sentence_indices = set()
        non_entity_sentence_indices = set()

        for i, sentence in enumerate(sentences):
            sentence_lower = sentence.lower()
            contains_entity = False

            for entity in expected_entities:
                # Check if any keyword from the entity appears in the sentence
                entity_keywords = [
                    word for word in entity.lower().split() if len(word) >= 3
                ]
                if any(keyword in sentence_lower for keyword in entity_keywords):
                    contains_entity = True
                    break

            if contains_entity:
                entity_sentence_indices.add(i)
            else:
                non_entity_sentence_indices.add(i)

        logger.debug(
            "entity_sentence_analysis",
            total_sentences=len(sentences),
            entity_sentences=len(entity_sentence_indices),
            non_entity_sentences=len(non_entity_sentence_indices),
            expected_entities=expected_entities,
        )

        # Apply mode-specific degradation
        if self.current_mode == QualityMode.GOOD:
            # GOOD mode: 95% perfect, 5% minimal degradation (remove non-entity sentences only)
            if random.random() < 0.95:
                # Return perfect answer
                logger.debug("good_mode_returning_perfect_answer")
                return golden_answer

            # Minimal degradation: remove 1 non-entity sentence if available
            if len(non_entity_sentence_indices) > 0:
                indices_to_keep = set(range(len(sentences))) - {
                    random.choice(list(non_entity_sentence_indices))
                }
                logger.debug("good_mode_minimal_degradation", removed_sentence_count=1)
                return " ".join(sentences[i] for i in sorted(indices_to_keep))

            # If no non-entity sentences, return perfect
            logger.debug("good_mode_no_non_entity_sentences_returning_perfect")
            return golden_answer

        elif self.current_mode == QualityMode.DEGRADED:
            # DEGRADED mode: 30% remove non-entity, 40% remove some entities, 30% moderate removal
            rand = random.random()

            if rand < 0.3:
                # Remove 1-2 non-entity sentences
                remove_count = min(len(non_entity_sentence_indices), random.randint(1, 2))
                if remove_count > 0:
                    to_remove = set(
                        random.sample(list(non_entity_sentence_indices), remove_count)
                    )
                    indices_to_keep = set(range(len(sentences))) - to_remove
                    return " ".join(sentences[i] for i in sorted(indices_to_keep))

            elif rand < 0.7:
                # Remove 1 entity sentence (causes some entity failures)
                if len(entity_sentence_indices) > 0:
                    to_remove = {random.choice(list(entity_sentence_indices))}
                    indices_to_keep = set(range(len(sentences))) - to_remove
                    result = " ".join(sentences[i] for i in sorted(indices_to_keep))
                    # Add vague ending
                    return result + " For more information, consult the documentation."

            # Moderate removal: keep only first 60%
            keep_count = max(1, int(len(sentences) * 0.6))
            return " ".join(sentences[:keep_count]) + "..."

        else:  # BROKEN mode
            # BROKEN mode: Aggressive degradation, often remove entity sentences
            if random.random() < 0.6:
                # Very vague generic response
                return "You'll need to follow the documented procedures and guidelines. See the design docs for complete specifications."

            # Keep only 40% of sentences
            keep_count = max(1, int(len(sentences) * 0.4))
            return " ".join(sentences[:keep_count]) + "..."

    def _simple_degrade(self, golden_answer: str) -> str:
        """Simple degradation fallback when no entities provided.

        Args:
            golden_answer: The reference answer to degrade

        Returns:
            Degraded answer text
        """
        config = MODE_CONFIGS[self.current_mode]

        # Map mode to degradation level
        if self.current_mode == QualityMode.GOOD:
            degradation = 0.05 if random.random() < 0.9 else 0.2
        elif self.current_mode == QualityMode.DEGRADED:
            rand = random.random()
            if rand < 0.3:
                degradation = 0.2
            elif rand < 0.7:
                degradation = 0.45
            else:
                degradation = 0.7
        else:  # BROKEN
            degradation = 0.8 if random.random() < 0.6 else 0.5

        # Apply simple sentence-based degradation
        if degradation < 0.1:
            return golden_answer

        sentences = golden_answer.split(". ")
        if degradation < 0.3:
            if len(sentences) > 1:
                return ". ".join(sentences[:-1]) + "."
            return golden_answer[:int(len(golden_answer) * 0.8)]

        if degradation < 0.6:
            midpoint = len(sentences) // 2
            if midpoint > 0:
                return (
                    ". ".join(sentences[:midpoint])
                    + ". For more information, consult the documentation."
                )
            return golden_answer[:int(len(golden_answer) * 0.5)] + "..."

        return "You'll need to follow the documented procedures and guidelines. See the design docs for complete specifications."

    def _generate_answer(
        self,
        query: str,
        category: str,
        route: str,
        golden_answer: str | None = None,
        expected_entities: list[str] | None = None,
    ) -> str:
        """Generate a realistic answer based on query, category, and route.

        Args:
            query: User query
            category: Detected category
            route: Selected route
            golden_answer: Optional golden answer to use as base (for controlled testing)
            expected_entities: Optional expected entities for entity-aware degradation

        Returns:
            Generated answer text
        """
        # If golden answer provided, apply entity-aware degradation
        if golden_answer:
            return self._degrade_answer(golden_answer, expected_entities)

        # Fallback: generate generic response if no golden answer provided
        templates = RESPONSE_TEMPLATES.get(category, RESPONSE_TEMPLATES["onboarding"])
        template = templates.get(route, templates["doc"])

        # Extract key terms from query for personalization
        query_words = query.lower().split()
        key_terms = [w for w in query_words if len(w) > 4][:2]  # Take first 2 longer words

        # Generate contextual details
        if route == "doc":
            details = "you'll need to follow the documented procedures and guidelines"
        elif route == "search":
            details = "several team members have encountered similar questions"
        else:  # expert
            details = "an expert can provide personalized guidance"

        # Format template
        issue_or_component = " ".join(key_terms) if key_terms else "this topic"
        topic = issue_or_component

        return template.format(
            details=details, issue=issue_or_component, component=issue_or_component, topic=topic
        )

    async def generate_response(
        self,
        query: str,
        golden_answer: str | None = None,
        expected_route: str | None = None,
        expected_entities: list[str] | None = None,
    ) -> AKRResponse:
        """Generate a mock AKR response based on current mode.

        Args:
            query: User query string
            golden_answer: Optional golden answer for controlled degradation testing
            expected_route: Optional expected route for controlled routing
            expected_entities: Optional expected entities for entity-aware degradation

        Returns:
            Generated AKRResponse

        Raises:
            HTTPException: If error should be simulated based on mode
        """
        config = MODE_CONFIGS[self.current_mode]

        # Detect category from query (before error simulation for metrics)
        category = self._detect_category(query)

        # Record query in metrics
        query_counter.labels(mode=self.current_mode.value, category=category).inc()

        # Simulate errors based on error rate
        if random.random() < config.error_rate:
            error_types = [
                (500, "Internal server error"),
                (503, "Service temporarily unavailable"),
                (408, "Request timeout"),
            ]
            status_code, detail = random.choice(error_types)

            # Record error in metrics
            error_counter.labels(status_code=str(status_code), mode=self.current_mode.value).inc()

            logger.warning(
                "mock_akr_error_simulated", status_code=status_code, mode=self.current_mode.value
            )
            raise HTTPException(status_code=status_code, detail=detail)

        # Determine if route should be correct
        # If expected_route is provided (controlled testing), use it in GOOD mode
        if expected_route and self.current_mode == QualityMode.GOOD:
            route = expected_route
        else:
            is_correct = random.random() < config.correct_route_prob
            route = self._select_route(category, is_correct, expected_route)

        # Record route selection
        route_counter.labels(mode=self.current_mode.value, route=route).inc()

        # Generate answer (with entity-aware degradation if entities provided)
        answer = self._generate_answer(query, category, route, golden_answer, expected_entities)

        # Generate confidence score
        confidence = random.uniform(config.min_confidence, config.max_confidence)

        # Record confidence score
        confidence_histogram.labels(mode=self.current_mode.value).observe(confidence)

        # Select sources based on route
        available_sources = ROUTE_SOURCES.get(route, ["internal_docs"])
        num_sources = min(len(available_sources), random.randint(1, 2))
        sources = random.sample(available_sources, k=num_sources)

        # Simulate latency
        latency_ms = random.randint(config.min_latency_ms, config.max_latency_ms)
        latency_seconds = latency_ms / 1000.0

        # Record latency
        latency_histogram.labels(mode=self.current_mode.value).observe(latency_seconds)

        await asyncio.sleep(latency_seconds)

        response = AKRResponse(
            answer=answer,
            route=route,
            confidence=confidence,
            sources=sources,
            latency_ms=latency_ms,
        )

        logger.info(
            "mock_akr_response_generated",
            mode=self.current_mode.value,
            category=category,
            route=route,
            confidence=confidence,
            latency_ms=latency_ms,
        )

        return response


# Create FastAPI app
app = FastAPI(
    title="Mock AKR Server",
    description="Mock server simulating AKR system for evaluation testing",
    version="1.0.0",
)

# Global server instance
mock_server = MockAKRServer()


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Health check endpoint.

    Returns:
        Health status with server information
    """
    uptime_seconds = int(time.time() - SERVER_START_TIME)
    return {
        "status": "healthy",
        "mode": mock_server.current_mode.value,
        "version": "1.0.0",
        "uptime_seconds": uptime_seconds,
    }


@app.post("/query")
async def query(request: QueryRequest) -> AKRResponse:
    """Query endpoint that generates mock AKR responses.

    Args:
        request: Query request with query, golden answer, expected route, and entities

    Returns:
        Generated AKR response

    Raises:
        HTTPException: If error simulation is triggered
    """
    logger.info(
        "mock_akr_query_received",
        query=request.query[:100],
        has_golden=request.golden_answer is not None,
        has_entities=request.expected_entities is not None,
        entity_count=len(request.expected_entities) if request.expected_entities else 0,
    )
    return await mock_server.generate_response(
        request.query,
        request.golden_answer,
        request.expected_route,
        request.expected_entities,
    )


@app.post("/mode/{mode}")
async def set_mode(mode: QualityMode) -> dict[str, str]:
    """Set the current quality mode.

    Args:
        mode: Quality mode to switch to

    Returns:
        Confirmation with new mode
    """
    mock_server.set_mode(mode)
    return {"status": "success", "mode": mode.value}


@app.get("/mode")
async def get_mode() -> dict[str, str]:
    """Get the current quality mode.

    Returns:
        Current mode
    """
    return {"mode": mock_server.current_mode.value}


# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)
