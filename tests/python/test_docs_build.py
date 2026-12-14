import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "tests/data"


def git(repo, *args, env=None):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


@pytest.fixture
def document_repo(tmp_path):
    assert shutil.which("git"), "Git is required for documentation build tests"
    repo = tmp_path / "repo"
    shutil.copytree(DATA / "samples_data/docs-build", repo)
    git(repo, "init")
    git(repo, "config", "user.name", "Fictional Writer")
    git(repo, "config", "user.email", "writer@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "config", "tag.gpgsign", "false")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "Fictional document")
    # Each tag points to its own commit, tagged on a different day than the
    # commit, so the revision table must show the commit's date.
    for tag in json.loads((repo / "tags.json").read_text()):
        env = dict(os.environ, GIT_COMMITTER_DATE=tag["commit_date"])
        git(repo, "commit", "--allow-empty", "-m", tag["name"], env=env)
        env = dict(os.environ, GIT_COMMITTER_DATE=tag["tag_date"])
        if tag["message"] is None:
            git(repo, "tag", tag["name"], env=env)
        else:
            git(repo, "tag", "-a", tag["name"], "-m", tag["message"], env=env)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "pandoc"
    shutil.copyfile(DATA / "mocks_data/docs-build/pandoc", stub)
    stub.chmod(0o755)
    env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return repo, env


def build(repo, env):
    return subprocess.run(
        ["sh", str(ROOT / "scripts/build-docs.sh")],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )


def test_build_selects_documents_orders_chapters_and_replaces_table(document_repo):
    repo, env = document_repo
    result = build(repo, env)
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (repo / "public").iterdir()) == ["example.pdf"]
    expected = (DATA / "expected_results/docs-build/example.md").read_text()
    assert (repo / "public/example.pdf").read_text() == expected
    assert git(repo, "diff", "--exit-code").stdout == ""


def test_no_documents_fails_clearly(document_repo):
    repo, env = document_repo
    (repo / "docs/example/00-index.md").unlink()
    result = build(repo, env)
    assert result.returncode != 0
    assert "No documents found" in result.stderr
    assert not (repo / "public").exists()


def test_pandoc_failure_propagates(document_repo):
    repo, env = document_repo
    result = build(repo, dict(env, PANDOC_FAIL="1"))
    assert result.returncode == 17
    assert not (repo / "public").exists()


def test_build_preserves_existing_unrelated_files(document_repo):
    repo, env = document_repo
    for directory in ("build", "public"):
        (repo / directory).mkdir()
        shutil.copyfile(repo / "tags.json", repo / directory / "keep.json")
    assert build(repo, env).returncode == 0
    for directory in ("build", "public"):
        assert (repo / directory / "keep.json").read_bytes() == (
            repo / "tags.json"
        ).read_bytes()


def test_missing_document_id_fails(document_repo):
    repo, env = document_repo
    index = repo / "docs/example/00-index.md"
    shutil.copyfile(repo / "docs/ignored/README.md", index)
    result = build(repo, env)
    assert result.returncode != 0
    assert "Invalid or missing document_id" in result.stderr


def test_document_without_tags_builds_header_only_table(document_repo):
    repo, env = document_repo
    for name in git(repo, "tag", "--list").stdout.splitlines():
        git(repo, "tag", "-d", name)
    result = build(repo, env)
    assert result.returncode == 0, result.stderr
    expected = (DATA / "expected_results/docs-build/example-no-tags.md").read_text()
    assert (repo / "public/example.pdf").read_text() == expected
