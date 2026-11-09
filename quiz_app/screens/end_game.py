"""
Shared "end the game now" flow for the Gameplay and Interim Results
screens: the host confirms in a dialog, then everyone who joined gets
their final rank/score (server.finish_game), the results so far are
saved like any finished game, and the host lands on Final Results.
A question that was still being answered when the host quit is
discarded (not scored)."""

from .. import storage
from ..models import PlayerResult
from ..ui.confirm_dialog import ConfirmDialog


def make_end_dialog(app, questions_played, on_cancel):
    return ConfirmDialog(
        app.surface.get_size(),
        "End the game now?",
        "Players get their results so far. This can't be undone.",
        confirm_label="END GAME",
        on_confirm=lambda: end_game_early(app, questions_played),
        on_cancel=on_cancel,
    )


def end_game_early(app, questions_played):
    quiz = getattr(app, "game_quiz", None) or {}
    server = getattr(app, "game_server", None)
    board = server.scoreboard() if server is not None else []
    app.final_results = [
        PlayerResult(name=p["name"], score=p["score"], correct=p["correct"],
                     total_questions=questions_played, avatar_id=p.get("avatar_id"))
        for p in board
    ]
    storage.save_game_results(quiz.get("name", "Untitled Quiz"), app.final_results)
    if server is not None:
        server.finish_game()
    app.goto("final_results")
