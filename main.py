"""
Trivial Raspberry - entry point.

We're building this screen by screen, following the redrawn admin
wireframe (host device flow), plus the final results screen (game
over) which isn't part of that wireframe. Built so far:
  - Start screen (main menu, AdminStart.dc.html)
  - Create screen (AdminCreate.dc.html)
  - New Quiz screen (AdminNewQuiz.dc.html)
  - Add Question screen (AdminAddQuestion.dc.html)
  - Settings screen (AdminSettings.dc.html)
  - Host a Quiz screen (AdminHost.dc.html)
  - Lobby screen (AdminLobby.dc.html) - real player connection: starts
    a local server (quiz_app/server.py) that players join from their
    own phone's browser on the same WiFi, and shows them live as they
    connect
  - Edit a Quiz / Edit Quiz Questions / Edit Question screens
    (AdminEditQuizList.dc.html, AdminEditQuizQuestions.dc.html,
    AdminEditQuestion.dc.html)
  - Gameplay screen (per-question host display + timer, AdminGameplay.dc.html)
  - Interim Results screen (between-question leaderboard, AdminInterimResults.dc.html)
  - Final results screen (end-of-game leaderboard, AdminFinalResults.dc.html)
  - Past Results screen - browse every previously hosted game's saved
    scoreboard (quiz_app/data/results/*.csv), written automatically
    once each game ends, and see where to download them from another
    device (quiz_app/admin_server.py)

Lobby -> Gameplay -> Interim Results loops through every question in
the hosted quiz, then hands off to Final Results, with real
player-facing web pages and real speed-based scoring behind it (see
quiz_app/server.py). Press F5 from anywhere to jump straight to the
final results screen with sample data, to preview it.

A second, always-on local web server (quiz_app/admin_server.py,
distinct from the per-game player server above) starts here too, for
as long as the app runs - so the host can grab saved results CSVs from
another device on the same WiFi at any time, not just while a game
happens to be live. See the Past Results screen for where its address
is shown.

The Settings screen's ADA accommodations (text size, high-contrast
theme) are applied here at startup from whatever was last saved
(quiz_app/data/settings.json), and again immediately whenever Settings
is saved - see quiz_app/colors.py and quiz_app/fonts.py.

Run with:
    python3 main.py
"""

from quiz_app import colors, fonts, storage
from quiz_app.admin_server import AdminServer
from quiz_app.app import App, GAME_NAME
from quiz_app.screens.start_screen import StartScreen
from quiz_app.screens.create_screen import CreateScreen
from quiz_app.screens.new_quiz_screen import NewQuizScreen
from quiz_app.screens.add_question_screen import AddQuestionScreen
from quiz_app.screens.settings_screen import SettingsScreen
from quiz_app.screens.host_screen import HostScreen
from quiz_app.screens.lobby_screen import LobbyScreen
from quiz_app.screens.edit_quiz_list_screen import EditQuizListScreen
from quiz_app.screens.edit_quiz_questions_screen import EditQuizQuestionsScreen
from quiz_app.screens.edit_question_screen import EditQuestionScreen
from quiz_app.screens.final_results_screen import FinalResultsScreen
from quiz_app.screens.gameplay_screen import GameplayScreen
from quiz_app.screens.interim_results_screen import InterimResultsScreen
from quiz_app.screens.past_results_screen import PastResultsScreen
from quiz_app.screens.import_export_screen import ImportExportScreen


def main():
    settings = storage.load_settings()
    colors.apply_high_contrast(settings["high_contrast"])
    fonts.set_text_scale(settings["text_size"])

    # Independent of hosting a game - runs for the app's whole
    # lifetime so results are downloadable "later", not just while a
    # game happens to be live. See quiz_app/admin_server.py.
    admin_server = AdminServer()
    admin_server.start()

    app = App(title=GAME_NAME)
    app.admin_server = admin_server

    app.register("start", StartScreen())
    app.register("host", HostScreen())
    app.register("create", CreateScreen())
    app.register("new_quiz", NewQuizScreen())
    app.register("add_question", AddQuestionScreen())
    app.register("edit_quiz_list", EditQuizListScreen())
    app.register("edit_quiz_questions", EditQuizQuestionsScreen())
    app.register("edit_question", EditQuestionScreen())
    app.register("settings", SettingsScreen(back_to="start"))
    app.register("lobby", LobbyScreen())
    app.register("gameplay", GameplayScreen())
    app.register("interim_results", InterimResultsScreen())
    app.register("final_results", FinalResultsScreen())
    app.register("past_results", PastResultsScreen())
    app.register("import_export", ImportExportScreen())

    app.run(start_screen_name="start")


if __name__ == "__main__":
    main()
