"""Portfolio tags layered on top of the unchanged pre-registered strategies.

These tags do not change the signal, the tracker, or which fixtures are
recorded.  They only annotate actionable rows in the notification email so the
reader can map each signal to the paper-trading position it belongs to:

* ``S1-core``  : water T-60m / water T-90m / conflict T-120m, receiving side, 0.5-1.0 line
* ``S1-broad`` : same strategies and receiving side, 0-1.0 line (excluding core)
* ``S2``       : conflict T-10m, one of the five major leagues, receiving side
  (kept for classification; conflict_t10 is tracked but excluded from email)

"receiving" means ``side_line >= 0`` (``is_giving`` is false).
"""

from __future__ import annotations

from dataclasses import dataclass

from .engine import AnalysisResult

TOP5_LEAGUES = frozenset({"英超", "西甲", "意甲", "德甲", "法甲"})
SHORT_LINE_STRATEGIES = frozenset({"water_t60", "water_t90", "conflict_t120"})
EPS = 1e-9


@dataclass(frozen=True)
class PositionTag:
    key: str
    stake_hint: str  # bankroll percentage per bet

    @property
    def email_mark(self) -> str:
        return f"{self.key} ({self.stake_hint})"


S1_CORE = PositionTag("S1-core", "0.75-1.0%")
S1_BROAD = PositionTag("S1-broad", "0.5%")
S2 = PositionTag("S2", "0.25%")

ALL_TAGS: tuple[PositionTag, ...] = (S1_CORE, S1_BROAD, S2)


def position_of(result: AnalysisResult) -> PositionTag | None:
    """Return the position tag for an actionable result, or ``None``."""
    if not result.actionable or result.side_line is None or result.is_giving:
        return None

    line = float(result.side_line)
    if result.strategy in SHORT_LINE_STRATEGIES:
        if line < -EPS or line > 1.0 + EPS:
            return None
        if line > 0.25 + EPS:
            return S1_CORE
        return S1_BROAD

    if (
        result.strategy == "conflict_t10"
        and (result.match.league or "").strip() in TOP5_LEAGUES
    ):
        return S2
    return None


def position_counts(results: list[AnalysisResult]) -> dict[str, int]:
    """Count mutually exclusive position tags among the given results."""
    counts = {tag.key: 0 for tag in ALL_TAGS}
    for result in results:
        tag = position_of(result)
        if tag is not None:
            counts[tag.key] += 1
    return counts


def position_summary(results: list[AnalysisResult]) -> str:
    """One-line summary for the email body."""
    counts = position_counts(results)
    parts = [
        f"{tag.key} {counts[tag.key]}（{tag.stake_hint}/注）"
        for tag in ALL_TAGS
        if counts[tag.key]
    ]
    other = len(results) - sum(counts.values())
    if other:
        parts.append(f"其他 {other}")
    return " | ".join(parts) if parts else "无"
