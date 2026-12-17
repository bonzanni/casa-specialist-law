import os, subprocess, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def run(tmp_path, text, patterns):
    deny = tmp_path / "deny.txt"; deny.write_text(patterns)
    work = tmp_path / "tree"; work.mkdir(); (work / "a.md").write_text(text)
    return subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), "tree", str(work)],
                          env={**os.environ, "CASA_LAW_DENYLIST": str(deny)}, capture_output=True, text=True)

def test_sweep_refuses_a_listed_name(tmp_path):
    r = run(tmp_path, "the deed of Voorbeeld Holding B.V.\n", "Voorbeeld Holding\n")
    assert r.returncode != 0 and "a.md" in r.stdout + r.stderr

def test_sweep_passes_clean_text(tmp_path):
    assert run(tmp_path, "artikel 2:216 BW\n", "Voorbeeld Holding\n").returncode == 0

def test_sweep_fails_without_a_list(tmp_path):
    r = subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), "tree", str(tmp_path)],
                       env={**os.environ, "CASA_LAW_DENYLIST": str(tmp_path / "missing")}, capture_output=True)
    assert r.returncode != 0


def init_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "test"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.invalid"], check=True)
    deny = tmp_path / "deny.txt"
    deny.write_text("Voorbeeld Holding\n")
    return repo, deny


def git_repo(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def sweep_repo(repo, deny, *args):
    return subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), *args], cwd=repo,
                          env={**os.environ, "CASA_LAW_DENYLIST": str(deny)}, capture_output=True, text=True)


def test_staged_scans_index_not_working_copy(tmp_path):
    repo, deny = init_repo(tmp_path)
    file = repo / "a.md"
    file.write_text("Voorbeeld Holding\n")
    git_repo(repo, "add", "a.md")
    result = sweep_repo(repo, deny, "staged")
    assert result.returncode != 0 and "a.md" in result.stdout + result.stderr
    file.write_text("clean\n")
    git_repo(repo, "add", "a.md")
    file.write_text("Voorbeeld Holding\n")
    assert sweep_repo(repo, deny, "staged").returncode == 0


def test_range_scans_names_removed_by_later_commit(tmp_path):
    repo, deny = init_repo(tmp_path)
    file = repo / "a.md"
    file.write_text("clean\n")
    git_repo(repo, "add", "a.md")
    git_repo(repo, "commit", "-qm", "base")
    base = git_repo(repo, "rev-parse", "HEAD")
    file.write_text("clean\nVoorbeeld Holding\n")
    git_repo(repo, "commit", "-qam", "add")
    added = git_repo(repo, "rev-parse", "--short", "HEAD:a.md")
    file.write_text("clean\n")
    git_repo(repo, "commit", "-qam", "remove")
    for revision in (base + "..HEAD", "HEAD"):
        result = sweep_repo(repo, deny, "range", revision)
        assert result.returncode != 0 and f"a.md:2:{added}" in result.stdout
        assert "Voorbeeld Holding" not in result.stdout + result.stderr


def test_range_passes_clean_commits(tmp_path):
    repo, deny = init_repo(tmp_path)
    file = repo / "a.md"
    file.write_text("clean\n")
    git_repo(repo, "add", "a.md")
    git_repo(repo, "commit", "-qm", "base")
    base = git_repo(repo, "rev-parse", "HEAD")
    file.write_text("clean\nother\n")
    git_repo(repo, "commit", "-qam", "update")
    assert sweep_repo(repo, deny, "range", base + "..HEAD").returncode == 0


def test_range_catches_anchored_expression(tmp_path):
    repo, deny = init_repo(tmp_path)
    deny.write_text('^Fictieve Firma$\n')
    (repo / 'a.md').write_text('Fictieve Firma\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'add')
    assert sweep_repo(repo, deny, 'range', 'HEAD').returncode != 0


def test_carriage_return_is_content_and_never_reported(tmp_path):
    repo, deny = init_repo(tmp_path)
    deny.write_text('Fictieve Firma\n')
    (repo / 'a.md').write_bytes(b'text\rFictieve Firma\n')
    git_repo(repo, 'add', 'a.md')
    staged = sweep_repo(repo, deny, 'staged')
    git_repo(repo, 'commit', '-qm', 'add')
    ranged = sweep_repo(repo, deny, 'range', 'HEAD')
    for result in (staged, ranged):
        assert result.returncode != 0
        assert 'a.md:1' in result.stdout
        assert 'Fictieve' not in result.stdout + result.stderr
        assert 'Firma' not in result.stdout + result.stderr


def test_range_catches_merge_only_content(tmp_path):
    repo, deny = init_repo(tmp_path)
    (repo / 'a.md').write_text('base\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    base = git_repo(repo, 'rev-parse', 'HEAD')
    git_repo(repo, 'checkout', '-qb', 'side')
    (repo / 'side').write_text('side\n')
    git_repo(repo, 'add', 'side')
    git_repo(repo, 'commit', '-qm', 'side')
    git_repo(repo, 'checkout', '-q', '--detach', base)
    (repo / 'main').write_text('main\n')
    git_repo(repo, 'add', 'main')
    git_repo(repo, 'commit', '-qm', 'main')
    git_repo(repo, 'merge', '--no-commit', '--no-ff', 'side')
    (repo / 'a.md').write_text('Voorbeeld Holding\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'merge')
    assert sweep_repo(repo, deny, 'range', base + '..HEAD').returncode != 0


def test_range_accepts_multiple_revision_arguments(tmp_path):
    repo, deny = init_repo(tmp_path)
    (repo / 'a.md').write_text('clean\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    base = git_repo(repo, 'rev-parse', 'HEAD')
    (repo / 'a.md').write_text('Voorbeeld Holding\n')
    git_repo(repo, 'commit', '-qam', 'add')
    result = sweep_repo(repo, deny, 'range', 'HEAD', '--not', base)
    assert result.returncode != 0 and 'a.md:1' in result.stdout


def test_gitleaks_staged_scans_current_repository(tmp_path):
    import shutil, pytest
    if not shutil.which('gitleaks'):
        pytest.skip('gitleaks binary is not installed')
    repo, _ = init_repo(tmp_path)
    secret = 'ghp_' + 'aB3dE5gH7jK9mN2pQ4sT6vW8yZ1cD3fG5hJ7'
    (repo / 'a.md').write_text(secret + '\n')
    git_repo(repo, 'add', 'a.md')
    result = subprocess.run([str(ROOT / 'scripts/run-gitleaks.sh'), 'staged'], cwd=repo,
                            capture_output=True, text=True)
    assert result.returncode != 0


def test_gitleaks_range_catches_merge_only_secret(tmp_path):
    import shutil, pytest
    if not shutil.which('gitleaks'):
        pytest.skip('gitleaks binary is not installed')
    repo, _ = init_repo(tmp_path)
    (repo / 'a.md').write_text('base\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    base = git_repo(repo, 'rev-parse', 'HEAD')
    git_repo(repo, 'checkout', '-qb', 'side')
    (repo / 'side').write_text('side\n')
    git_repo(repo, 'add', 'side')
    git_repo(repo, 'commit', '-qm', 'side')
    git_repo(repo, 'checkout', '-q', '--detach', base)
    (repo / 'main').write_text('main\n')
    git_repo(repo, 'add', 'main')
    git_repo(repo, 'commit', '-qm', 'main')
    git_repo(repo, 'merge', '--no-commit', '--no-ff', 'side')
    secret = 'ghp_' + 'aB3dE5gH7jK9mN2pQ4sT6vW8yZ1cD3fG5hJ7'
    (repo / 'a.md').write_text(secret + '\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'merge')
    for args in (('tree',), ('range', base + '..HEAD')):
        result = subprocess.run([str(ROOT / 'scripts/run-gitleaks.sh'), *args], cwd=repo,
                                capture_output=True, text=True)
        assert result.returncode != 0
