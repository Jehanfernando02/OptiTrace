"""Stage 1: safety floors from engineer-confirmed criticality."""

# Criticality label -> minimum monitoring tier
CRITICALITY_TO_FLOOR = {
    "critical": "deep",
    "high": "medium",
    "medium": "basic",
    "low": "basic",
}


def floor_for(criticality):
    """Minimum tier for a criticality label. Unknown labels fall back to basic."""
    return CRITICALITY_TO_FLOOR.get(criticality, "basic")
