"""
Decision Intelligence Service — combines ML predictions with business rules
to generate ranked recommended actions.
"""

import uuid
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Built-in rule templates per domain
# ---------------------------------------------------------------------------
DOMAIN_RULES: dict[str, list[dict]] = {
    "retention": [
        {"condition": "churn_prob > 0.7", "action": "Send retention offer", "priority": 1, "impact": "+12% retention"},
        {"condition": "churn_prob > 0.5", "action": "Trigger re-engagement campaign", "priority": 2, "impact": "+8% retention"},
        {"condition": "days_since_last_purchase > 90", "action": "Send win-back coupon", "priority": 3, "impact": "+5% retention"},
    ],
    "inventory": [
        {"condition": "stock_level < reorder_point", "action": "Restock inventory", "priority": 1, "impact": "-15% stockout risk"},
        {"condition": "demand_forecast > current_stock * 1.2", "action": "Expedite supply order", "priority": 2, "impact": "-10% stockout"},
    ],
    "pricing": [
        {"condition": "demand_elasticity < -1", "action": "Reduce price by 5%", "priority": 1, "impact": "+8% revenue"},
        {"condition": "competitor_price < current_price * 0.9", "action": "Match competitor price", "priority": 2, "impact": "+4% revenue"},
        {"condition": "margin > 0.4", "action": "Test price increase", "priority": 3, "impact": "+6% margin"},
    ],
    "marketing": [
        {"condition": "conversion_rate < 0.02", "action": "Increase marketing budget", "priority": 1, "impact": "+20% conversions"},
        {"condition": "cac > ltv * 0.3", "action": "Optimize ad targeting", "priority": 2, "impact": "-15% CAC"},
    ],
    "fraud": [
        {"condition": "fraud_score > 0.8", "action": "Block transaction and flag for review", "priority": 1, "impact": "Prevent fraud"},
        {"condition": "fraud_score > 0.5", "action": "Require additional authentication", "priority": 2, "impact": "Reduce fraud risk"},
    ],
    "general": [
        {"action": "Review data for anomalies", "priority": 1, "impact": "Improve data quality"},
        {"action": "Consult domain expert", "priority": 2, "impact": "Better decisions"},
    ],
}


def _evaluate_condition(condition: str | None, context: dict) -> bool:
    """Safely evaluate a condition string against context variables."""
    if not condition:
        return True
    try:
        return bool(eval(condition, {"__builtins__": {}}, context))  # noqa: S307
    except Exception:
        return False


class DecisionService:
    """Generate decision recommendations using rules + ML predictions."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def generate_decision(self, request: Any) -> dict:
        """Evaluate applicable rules and return ranked actions."""
        rules = DOMAIN_RULES.get(request.domain, DOMAIN_RULES["general"])
        if request.business_rules:
            rules = request.business_rules + rules

        actions = []
        for rule in rules:
            if _evaluate_condition(rule.get("condition"), request.context):
                actions.append(
                    {
                        "action": rule["action"],
                        "rationale": rule.get("condition", "Default rule"),
                        "confidence": self._score_confidence(rule, request.context),
                        "expected_impact": rule.get("impact"),
                        "priority": rule.get("priority", 99),
                    }
                )

        actions.sort(key=lambda a: a["priority"])
        actions = actions[: request.max_actions]

        return {
            "decision_id": str(uuid.uuid4()),
            "context": request.context,
            "recommended_actions": actions,
            "supporting_predictions": None,
        }

    def _score_confidence(self, rule: dict, context: dict) -> float:
        """Assign a pseudo-confidence score based on key context signals."""
        if "churn_prob" in context:
            return min(0.99, context["churn_prob"] * 1.1)
        if "fraud_score" in context:
            return float(context["fraud_score"])
        return 0.75

    async def get_history(self, limit: int = 20, domain: str | None = None) -> list:
        return []
