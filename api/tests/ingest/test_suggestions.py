"""The questions an index suggests, chosen from its own paths (spec: ingest, "An index suggests questions
from its own files")."""

from repolens.ingest.suggestions import LIMIT, OVERVIEW, suggestions

AUTH = "How does authentication work?"
ENDPOINTS = "Which API endpoints exist, and where are they defined?"
DATA = "How is data stored and read?"
TESTS = "What do the tests cover?"
DEPLOY = "How is it built and deployed?"
CONFIG = "How is it configured?"


def test_questions_follow_the_paths() -> None:
    paths = [
        "backend/app/core/security.py",
        "backend/app/api/routes/login.py",
        "backend/app/models.py",
        "backend/tests/api/routes/test_login.py",
        "docker-compose.yml",
    ]

    found = suggestions(paths)

    # The overview first, then the rules' order, cut at the limit: tests and deployment match too, but later.
    assert found == [OVERVIEW, AUTH, ENDPOINTS, DATA]
    assert len(found) == LIMIT


def test_each_rule_on_its_own() -> None:
    assert suggestions(["src/auth/tokens.py"]) == [OVERVIEW, AUTH]
    assert suggestions(["web/src/api.ts"]) == [OVERVIEW, ENDPOINTS]
    assert suggestions(["app/db.py"]) == [OVERVIEW, DATA]
    assert suggestions(["tests/test_cart.py"]) == [OVERVIEW, TESTS]
    assert suggestions(["web/src/cart.test.tsx"]) == [OVERVIEW, TESTS]
    assert suggestions(["Dockerfile"]) == [OVERVIEW, DEPLOY]
    assert suggestions(["config/settings.yaml"]) == [OVERVIEW, CONFIG]
    # Case does not matter.
    assert suggestions(["App/Auth/Login.PY"]) == [OVERVIEW, AUTH]


def test_a_word_inside_a_name_does_not_match() -> None:
    names = ["author.py", "apiary/hive.py", "testimony.md", "modelling/notes.txt", "dockerfiles.md"]
    names.append("configure.ac")

    assert suggestions(names) == [OVERVIEW]


def test_documentation_is_not_code() -> None:
    # API docs or a guide about tests say nothing of where the code keeps them.
    assert suggestions(["docs/api-reference.md", "docs/tests.rst", "guides/auth.txt"]) == [OVERVIEW]


def test_no_paths_still_give_the_overview() -> None:
    assert suggestions([]) == [OVERVIEW]
