import os, subprocess, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]

def reported_path(path):
    return path if shutil.which('gitleaks') else '[redacted]'


def run(tmp_path, text, patterns):
    deny = tmp_path / "deny.txt"; deny.write_text(patterns)
    work = tmp_path / "tree"; work.mkdir(); (work / "a.md").write_text(text)
    return subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), "tree", str(work)],
                          env={**os.environ, "CASA_LAW_DENYLIST": str(deny)}, capture_output=True, text=True)

def test_sweep_refuses_a_listed_name(tmp_path):
    r = run(tmp_path, "the deed of Voorbeeld Holding B.V.\n", "Voorbeeld Holding\n")
    assert r.returncode != 0 and reported_path("a.md") in r.stdout + r.stderr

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
    assert result.returncode != 0 and reported_path("a.md") in result.stdout + result.stderr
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
        assert result.returncode != 0 and f"{reported_path('a.md')}:2:{added}" in result.stdout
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
        assert reported_path('a.md') + ':1' in result.stdout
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
    assert result.returncode != 0 and reported_path('a.md') + ':1' in result.stdout


def require_gitleaks():
    import shutil, pytest
    if not shutil.which('gitleaks'):
        pytest.skip('gitleaks binary is not installed')


def token():
    require_gitleaks()
    return 'ghp_' + 'aB3dE5gH7jK9mN2pQ4sT6vW8yZ1cD3fG5hJ7'


def gitleaks(repo, *args):
    return subprocess.run([str(ROOT / 'scripts/run-gitleaks.sh'), *args], cwd=repo,
                          capture_output=True, text=True)


def assert_leak(result):
    assert result.returncode == 1
    assert 'leaks found:' in result.stderr


def test_gitleaks_staged_scans_current_repository(tmp_path):
    secret = token()
    repo, _ = init_repo(tmp_path)
    (repo / 'a.md').write_text(secret + '\n')
    git_repo(repo, 'add', 'a.md')
    assert_leak(gitleaks(repo, 'staged'))
    (repo / 'a.md').write_text('clean\n')
    git_repo(repo, 'add', 'a.md')
    assert gitleaks(repo, 'staged').returncode == 0


def test_gitleaks_range_catches_merge_only_secret(tmp_path):
    secret = token()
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
    assert gitleaks(repo, 'tree').returncode == 0
    assert gitleaks(repo, 'range', base + '..HEAD').returncode == 0
    git_repo(repo, 'merge', '--no-commit', '--no-ff', 'side')
    (repo / 'a.md').write_text(secret + '\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'merge')
    for args in (('tree',), ('range', base + '..HEAD')):
        assert_leak(gitleaks(repo, *args))


def push_repo(tmp_path):
    repo, deny = init_repo(tmp_path)
    deny.write_text('Fictieve Firma\n')
    (repo / 'scripts').symlink_to(ROOT / 'scripts')
    (repo / '.gitleaks.toml').symlink_to(ROOT / '.gitleaks.toml')
    remote = tmp_path / 'remote.git'
    git_repo(repo, 'init', '--bare', '-q', str(remote))
    git_repo(repo, 'remote', 'add', 'origin', str(remote))
    return repo, deny


def push(repo, deny, refspec='HEAD:refs/heads/main'):
    return subprocess.run(['git', '-c', f'core.hooksPath={ROOT / ".githooks"}',
                           'push', 'origin', refspec], cwd=repo,
                          env={**os.environ, 'CASA_LAW_DENYLIST': str(deny)},
                          capture_output=True, text=True)


def test_first_push_ignores_stale_tracking_refs(tmp_path):
    secret = token()
    repo, deny = push_repo(tmp_path)
    (repo / 'a.md').write_text('Fictieve Firma\n' + secret + '\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    old = tmp_path / 'old.git'
    git_repo(repo, 'clone', '--bare', '.', str(old))
    git_repo(repo, 'remote', 'set-url', 'origin', str(old))
    git_repo(repo, 'fetch', 'origin')
    git_repo(repo, 'remote', 'set-url', 'origin', str(tmp_path / 'remote.git'))
    result = push(repo, deny)
    assert result.returncode != 0 and 'a.md:1:' in (result.stdout + result.stderr)
    deny.write_text('Other Firm\n')
    assert_leak(push(repo, deny))


def test_newline_path_on_first_push_and_update(tmp_path):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    git_repo(repo, 'commit', '--allow-empty', '-qm', 'base')
    name = '.venv\nnotes'
    (repo / name).write_text('Fictieve Firma\n')
    git_repo(repo, 'add', name)
    git_repo(repo, 'commit', '-qm', 'add')
    assert name + ':1:' in sweep_repo(repo, deny, 'range', 'HEAD').stdout
    first = push(repo, deny)
    assert first.returncode != 0 and name + ':1:' in (first.stdout + first.stderr)
    tip = git_repo(repo, 'rev-parse', 'HEAD')
    git_repo(repo, 'checkout', '--detach', 'HEAD^')
    assert push(repo, deny).returncode == 0
    git_repo(repo, 'checkout', '--detach', tip)
    update = push(repo, deny)
    assert update.returncode != 0 and name + ':1:' in (update.stdout + update.stderr)


def test_push_checks_renamed_path_even_for_known_blob(tmp_path):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    (repo / 'a.md').write_text('clean\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    assert push(repo, deny).returncode == 0
    git_repo(repo, 'mv', 'a.md', 'Fictieve Firma.md')
    git_repo(repo, 'commit', '-qm', 'rename')
    result = push(repo, deny)
    assert result.returncode != 0 and '[redacted]' in (result.stdout + result.stderr)
    assert 'Fictieve' not in result.stdout + result.stderr
    assert 'Firma' not in result.stdout + result.stderr


def test_matching_paths_are_redacted_in_all_modes(tmp_path):
    repo, deny = init_repo(tmp_path)
    deny.write_text('Fictieve Firma\n')
    name = 'Fictieve Firma.txt'
    (repo / name).write_text('Fictieve Firma\n')
    git_repo(repo, 'add', name)
    staged = sweep_repo(repo, deny, 'staged')
    git_repo(repo, 'commit', '-qm', 'add')
    for result in (staged, sweep_repo(repo, deny, 'tree', str(repo)),
                   sweep_repo(repo, deny, 'range', 'HEAD')):
        assert result.returncode == 1 and '[redacted]:1' in result.stdout
        assert 'Fictieve' not in result.stdout + result.stderr
        assert 'Firma' not in result.stdout + result.stderr


def test_push_scans_commit_messages_with_both_guards(tmp_path):
    secret = token()
    repo, deny = push_repo(tmp_path)
    (repo / 'a.md').write_text('clean\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'subject\n\nFictieve Firma\n' + secret)
    short = git_repo(repo, 'rev-parse', '--short', 'HEAD')
    git_repo(repo, 'commit', '--allow-empty', '-qm', 'tip')
    result = push(repo, deny)
    assert result.returncode != 0 and f'{short}:commit:7' in (result.stdout + result.stderr)
    assert 'Fictieve' not in result.stdout + result.stderr
    assert 'Firma' not in result.stdout + result.stderr
    deny.write_text('Other Firm\n')
    assert_leak(gitleaks(repo, 'range', 'HEAD'))
    assert_leak(push(repo, deny))


def test_sweep_reports_invalid_utf8_and_nul_locations(tmp_path):
    repo, deny = init_repo(tmp_path)
    deny.write_text('Fictieve Firma\n')
    (repo / 'a.md').write_bytes(b'\xffFictieve Firma\n')
    (repo / 'b.md').write_bytes(b'\0Fictieve Firma\n')
    git_repo(repo, 'add', 'a.md', 'b.md')
    staged = sweep_repo(repo, deny, 'staged')
    git_repo(repo, 'commit', '-qm', 'add')
    for result in (staged, sweep_repo(repo, deny, 'tree', str(repo)),
                   sweep_repo(repo, deny, 'range', 'HEAD')):
        assert result.returncode == 1
        locations = sorted(line.split(':')[:2] for line in result.stdout.splitlines())
        assert locations == [[reported_path(name), '1'] for name in ('a.md', 'b.md')]


def test_first_push_scans_shared_blob_under_venv_once(tmp_path):
    repo, deny = push_repo(tmp_path)
    (repo / '.venv').mkdir()
    for name in ('.venv/a', 'z'):
        (repo / name).write_text('Fictieve Firma\n')
    git_repo(repo, 'add', '-f', '.venv/a', 'z')
    git_repo(repo, 'commit', '-qm', 'add')
    short = git_repo(repo, 'rev-parse', '--short', 'HEAD:z')
    result = push(repo, deny)
    assert result.returncode != 0 and f"{reported_path('.venv/a')}:1:{short}" in (result.stdout + result.stderr)
    assert (result.stdout + result.stderr).count(f':1:{short}') == 1


def check_text_push(tmp_path, binary):
    secret = token()
    repo, deny = push_repo(tmp_path)
    if not binary:
        (repo / '.gitattributes').write_text('a.md -diff\n')
        git_repo(repo, 'add', '.gitattributes')
    (repo / 'a.md').write_bytes((b'\0' if binary else b'') + secret.encode() + b'\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'add')
    assert_leak(gitleaks(repo, 'tree'))
    assert_leak(gitleaks(repo, 'range', 'HEAD'))
    assert_leak(push(repo, deny))


def test_push_scans_nul_secret(tmp_path):
    check_text_push(tmp_path, True)


def test_push_scans_secret_with_diff_disabled(tmp_path):
    check_text_push(tmp_path, False)


def test_push_scans_secret_in_path(tmp_path):
    name = token() + '.md'
    repo, deny = push_repo(tmp_path)
    (repo / name).write_text('clean\n')
    git_repo(repo, 'add', name)
    git_repo(repo, 'commit', '-qm', 'add')
    assert_leak(push(repo, deny))


def test_range_scans_unchanged_files_in_selected_commit(tmp_path):
    repo, deny = init_repo(tmp_path)
    (repo / 'a.md').write_text('Voorbeeld Holding\n')
    git_repo(repo, 'add', 'a.md')
    git_repo(repo, 'commit', '-qm', 'base')
    git_repo(repo, 'commit', '--allow-empty', '-qm', 'update')
    result = sweep_repo(repo, deny, 'range', 'HEAD^..HEAD')
    assert result.returncode == 1 and reported_path('a.md') + ':1:' in result.stdout


def tag_repo(tmp_path):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    git_repo(repo, 'commit', '--allow-empty', '-qm', 'base')
    assert push(repo, deny).returncode == 0
    return repo, deny


def test_push_refuses_annotated_tag_with_listed_name(tmp_path):
    repo, deny = tag_repo(tmp_path)
    git_repo(repo, 'tag', '-a', 'v1.0', '-m', 'Release\n\nFictieve Firma')
    short = git_repo(repo, 'rev-parse', '--short', 'v1.0')
    result = push(repo, deny, 'refs/tags/v1.0')
    output = result.stdout + result.stderr
    assert result.returncode != 0 and f'{short}:tag:8' in output
    assert 'Fictieve' not in output and 'Firma' not in output


def test_push_refuses_annotated_tag_with_secret(tmp_path):
    repo, deny = tag_repo(tmp_path)
    secret = token()
    git_repo(repo, 'tag', '-a', 'v1.0', '-m', 'Release\n\n' + secret)
    git_repo(repo, 'tag', '-a', 'outer', 'v1.0', '-m', 'Clean notes')
    for tag in ('v1.0', 'outer'):
        result = push(repo, deny, 'refs/tags/' + tag)
        assert_leak(result)
        assert secret not in result.stdout + result.stderr


def svg_repo(tmp_path):
    repo, deny = push_repo(tmp_path)
    (repo / 'diagram.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg">\n'
        f'<metadata>https://example.invalid/?token={token()}</metadata>\n</svg>\n')
    git_repo(repo, 'add', 'diagram.svg')
    return repo, deny


def assert_svg_leak(repo, result, path):
    assert_leak(result)
    output = result.stdout + result.stderr
    assert path in output and git_repo(repo, 'rev-parse', '--short', ':' + path) in output
    assert token() not in output


def test_staged_refuses_svg_secret(tmp_path):
    repo, _ = svg_repo(tmp_path)
    (repo / 'diagram.svg').write_text('<svg/>\n')
    assert_svg_leak(repo, gitleaks(repo, 'staged'), 'diagram.svg')


def test_push_refuses_svg_secret(tmp_path):
    repo, deny = svg_repo(tmp_path)
    git_repo(repo, 'commit', '-qm', 'diagram')
    assert_svg_leak(repo, push(repo, deny), 'diagram.svg')


def test_push_refuses_renamed_svg_secret(tmp_path):
    repo, deny = svg_repo(tmp_path)
    git_repo(repo, 'commit', '-qm', 'diagram')
    # Seed the remote with the old, unguarded SVG so the update only renames it.
    git_repo(tmp_path / 'remote.git', 'fetch', str(repo), 'HEAD:refs/heads/main')
    git_repo(repo, 'mv', 'diagram.svg', 'diagram.txt')
    git_repo(repo, 'commit', '-qm', 'rename')
    assert_svg_leak(repo, push(repo, deny), 'diagram.txt')


def test_push_refuses_listed_author(tmp_path):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    git_repo(repo, '-c', 'user.name=Fictieve Firma', 'commit', '--allow-empty', '-qm', 'base')
    result = push(repo, deny)
    output = result.stdout + result.stderr
    assert result.returncode != 0 and ':commit:2' in output
    assert 'Fictieve Firma' not in output


def test_push_refuses_listed_tag_name(tmp_path):
    repo, deny = tag_repo(tmp_path)
    deny.write_text('FictieveFirma\n')
    git_repo(repo, 'tag', '-a', 'FictieveFirma', '-m', 'Release')
    result = push(repo, deny, 'refs/tags/FictieveFirma:refs/tags/release')
    output = result.stdout + result.stderr
    assert result.returncode != 0 and ':tag:3' in output
    assert 'FictieveFirma' not in output


def test_push_refuses_file_tag(tmp_path):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    (repo / 'draft').write_text('clean\n')
    git_repo(repo, 'add', 'draft')
    git_repo(repo, 'commit', '-qm', 'base')
    git_repo(repo, 'tag', '-a', 'file', 'HEAD:draft', '-m', 'Release')
    result = push(repo, deny, 'refs/tags/file')
    assert result.returncode != 0 and 'guard only reads commits' in result.stderr


def test_push_refuses_stored_zip_secret(tmp_path):
    import zipfile
    repo, deny = push_repo(tmp_path)
    with zipfile.ZipFile(repo / 'draft.zip', 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr('draft.txt', '\n' + token() + '\n')
    git_repo(repo, 'add', 'draft.zip')
    git_repo(repo, 'commit', '-qm', 'archive')
    result = push(repo, deny)
    assert_leak(result)
    assert 'draft.zip' in result.stdout + result.stderr
    assert token() not in result.stdout + result.stderr


def test_push_redacts_secret_path_on_name_hit(tmp_path):
    repo, deny = push_repo(tmp_path)
    name = token() + '.md'
    (repo / name).write_text('Fictieve Firma\n')
    git_repo(repo, 'add', name)
    git_repo(repo, 'commit', '-qm', 'draft')
    result = push(repo, deny)
    output = result.stdout + result.stderr
    assert result.returncode != 0 and '[redacted]:1:' in output
    assert token() not in output and 'Fictieve Firma' not in output


def push_after_api_key(tmp_path, name, content):
    require_gitleaks()
    repo, deny = push_repo(tmp_path)
    (repo / 'Config.yaml').write_text('api_key:\n')
    (repo / name).write_text(content)
    git_repo(repo, 'add', 'Config.yaml', name)
    git_repo(repo, 'commit', '-qm', 'add')
    return push(repo, deny)


def test_push_refuses_password_path_after_api_key(tmp_path):
    name = 'production_service_password=' + 'ZebraMountainRoad2026'
    assert_leak(push_after_api_key(tmp_path, name, 'clean\n'))


def test_push_redacts_password_path_after_api_key(tmp_path):
    name = 'production_service_password=' + 'ZebraMountainRoad2026'
    result = push_after_api_key(tmp_path, name, token() + '\n')
    assert_leak(result)
    assert name not in result.stdout + result.stderr


def test_push_accepts_clean_xml_after_api_key(tmp_path):
    result = push_after_api_key(tmp_path, 'NederlandseWetgeving2026.xml', '<wetten/>')
    assert result.returncode == 0
