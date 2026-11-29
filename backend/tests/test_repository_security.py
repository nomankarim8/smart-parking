from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_repository_dockerignore_excludes_environment_and_uploads():
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    for required in (".env", ".env.*", "backend/app/uploads", "venv", "backups"):
        assert required in dockerignore


def test_gitignore_excludes_runtime_uploads():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "backend/app/uploads/*" in gitignore
