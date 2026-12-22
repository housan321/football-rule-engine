from __future__ import annotations

import unittest
from datetime import datetime

from rule_engine.engine import AnalysisResult
from rule_engine.models import Match
from rule_engine.positions import (
    S1_BROAD,
    S1_CORE,
    S2,
    position_counts,
    position_of,
    position_summary,
)


def make_result(
    strategy: str = "water_t60",
    league: str = "测试联赛",
    side_line: float | None = 0.75,
    is_giving: bool = False,
    actionable: bool = True,
) -> AnalysisResult:
    match = Match(
        fixture_id=1,
        match_time=datetime(2026, 11, 8, 12, 0),
        league=league,
        home="主队",
        away="客队",
    )
    return AnalysisResult(
        match=match,
        strategy=strategy,
        strategy_label=strategy,
        analysis_time=datetime(2026, 11, 8, 11, 0),
        prev_time=datetime(2026, 11, 8, 10, 0),
        direction="home",
        triggered=True,
        confidence=100,
        confidence_label="触发",
        stake="1单位",
        summary="",
        reason="测试",
        line=-0.5,
        water=0.90,
        side_line=side_line,
        is_giving=is_giving,
        experimental_default=True,
        actionable=actionable,
    )


class PositionTests(unittest.TestCase):
    def test_s1_core_short_receiving(self):
        for line in (0.5, 0.75, 1.0):
            self.assertEqual(
                position_of(make_result("water_t60", side_line=line)), S1_CORE
            )
            self.assertEqual(
                position_of(make_result("water_t90", side_line=line)), S1_CORE
            )
            self.assertEqual(
                position_of(make_result("conflict_t120", side_line=line)), S1_CORE
            )

    def test_s1_broad_includes_pk_and_quarter(self):
        for line in (0.0, 0.25):
            self.assertEqual(
                position_of(make_result("water_t60", side_line=line)), S1_BROAD
            )
            self.assertEqual(
                position_of(make_result("water_t90", side_line=line)), S1_BROAD
            )

    def test_s1_rejects_long_or_giving(self):
        self.assertIsNone(position_of(make_result("water_t60", side_line=1.25)))
        self.assertIsNone(
            position_of(make_result("water_t60", side_line=-0.5, is_giving=True))
        )

    def test_s2_top5_receiving(self):
        for league in ("英超", "西甲", "意甲", "德甲", "法甲"):
            self.assertEqual(
                position_of(make_result("conflict_t10", league=league, side_line=0.5)),
                S2,
            )

    def test_s2_rejects_non_top5_or_giving(self):
        self.assertIsNone(
            position_of(make_result("conflict_t10", league="英冠", side_line=0.5))
        )
        self.assertIsNone(
            position_of(
                make_result("conflict_t10", league="英超", side_line=-0.5, is_giving=True)
            )
        )

    def test_non_actionable_has_no_tag(self):
        self.assertIsNone(
            position_of(make_result("water_t60", side_line=0.75, actionable=False))
        )

    def test_counts_and_summary(self):
        results = [
            make_result("water_t60", side_line=0.75),
            make_result("conflict_t120", side_line=1.0),
            make_result("water_t60", side_line=0.25),
            make_result("conflict_t10", league="英超", side_line=0.5),
            make_result("conflict_t10", league="英冠", side_line=0.5),
            make_result("water_t60", side_line=-0.5, is_giving=True),
        ]
        self.assertEqual(
            position_counts(results), {"S1-core": 2, "S1-broad": 1, "S2": 1}
        )
        summary = position_summary(results)
        self.assertIn("S1-core 2", summary)
        self.assertIn("S1-broad 1", summary)
        self.assertIn("S2 1", summary)
        self.assertIn("其他 2", summary)


if __name__ == "__main__":
    unittest.main()
