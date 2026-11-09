"""
Shared data shapes passed between screens.

Keeping this separate (rather than each screen inventing its own
shape) means the eventual gameplay screen and this final results
screen agree on what a "player result" looks like.
"""

from dataclasses import dataclass
from typing import Optional

from .avatars import AVATAR_COUNT


@dataclass
class PlayerResult:
    name: str
    score: int
    correct: int
    total_questions: int
    avatar_id: Optional[int] = None  # index into avatars.AVATAR_NAMES; None = placeholder


def demo_leaderboard():
    """Sample data so the final results screen can be built and
    previewed before real scoring/gameplay exists. Once the gameplay
    screen is built, it should set app.final_results to a real list
    of PlayerResult before calling app.goto("final_results")."""
    raw = [
        ("Jordan", 9850, 10),
        ("Priya", 9200, 9),
        ("Sam", 8400, 9),
        ("Alex", 7100, 8),
        ("Morgan", 6600, 7),
        ("Casey", 5300, 6),
        ("Riley", 4700, 6),
        ("Taylor", 3900, 5),
        ("Jamie", 3200, 4),
        ("Drew", 2100, 3),
        ("Quinn", 1400, 2),
        ("Avery", 600, 1),
    ]
    total_questions = 10
    return [
        PlayerResult(name=name, score=score, correct=correct, total_questions=total_questions,
                     avatar_id=(i * 7 + 3) % AVATAR_COUNT)
        for i, (name, score, correct) in enumerate(raw)
    ]
