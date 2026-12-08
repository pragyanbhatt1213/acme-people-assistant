import re
from pathlib import Path


def test_repository_sql_does_not_build_statements_from_strings() -> None:
    repository_dir = Path(__file__).resolve().parents[2] / "app" / "repositories"
    banned_patterns = (
        re.compile(r"text\s*\(\s*f[\"']"),
        re.compile(r"\.format\s*\("),
        re.compile(r"%\s*\("),
    )
    for source_path in repository_dir.glob("*.py"):
        source = source_path.read_text()
        assert not any(pattern.search(source) for pattern in banned_patterns), source_path.name
