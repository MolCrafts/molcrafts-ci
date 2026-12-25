"""Real Git/source/cache boundaries, including interruption and concurrent hooks."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from molcrafts_ci import validation as v


@pytest.fixture
def repo(tmp_path):
    for args in (
        ["init", "-q"],
        ["config", "user.name", "test"],
        ["config", "user.email", "test@example.test"],
    ):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/partners.env").write_text(
        "CI_PROFILE=rust-python\nCI_REF=" + "a" * 40 + "\n"
    )
    (tmp_path / "core.rs").write_text("core")
    (tmp_path / "python.py").write_text("python")
    (tmp_path / "Cargo.lock").write_text("locked")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=tmp_path, check=True)
    return tmp_path


def test_profile_uses_exact_release(repo):
    pins = repo / ".github/partners.env"
    pins.write_text("CI_REF=v0.3.0\n")
    assert v.pins(repo)["CI_REF"] == "v0.3.0"
    for ref in ("latest", "v1", "dev", "v1.2.3-extra"):
        pins.write_text(f"CI_REF={ref}\n")
        with pytest.raises(ValueError, match="CI_REF"):
            v.pins(repo)


@pytest.fixture
def config():
    return dict(
        name="synthetic",
        global_inputs=["Cargo.lock", ".github/*"],
        gates=[
            dict(id="core", stage="pre-push", inputs=["core.rs"], run="printf c >> .git/count"),
            dict(
                id="python",
                stage="pre-push",
                inputs=["python.py"],
                depends_on=["core"],
                run="printf p >> .git/count",
            ),
        ],
    )


def execute(repo, config, full=False):
    runner = v.Runner(repo, config)
    assert runner.execute(runner.select(), full=full) == 0
    return (repo / ".git/count").read_text()


def test_success_reused_and_full_forces_execution(repo, config):
    assert execute(repo, config) == "cp"
    assert execute(repo, config) == "cp"
    assert execute(repo, config, full=True) == "cpcp"


@pytest.mark.parametrize("path", ["core.rs", "Cargo.lock", "unknown.txt", ".github/partners.env"])
def test_shared_unknown_lock_and_pin_changes_invalidate_consumers(repo, config, path):
    execute(repo, config)
    target = repo / path
    target.write_text(
        target.read_text().replace("a" * 40, "b" * 40) if path.endswith(".env") else "changed"
    )
    assert execute(repo, config) == "cpcp"


def test_python_only_preserves_core_success(repo, config):
    execute(repo, config)
    (repo / "python.py").write_text("changed")
    assert execute(repo, config) == "cpp"


def test_formatting_glob_cannot_hide_unknown_native_inputs(repo, config):
    config["gates"].insert(0, dict(id="style", stage="pre-commit", inputs=["**"], run="true"))
    assert execute(repo, config) == "cp"
    (repo / "unknown.cpp").write_text("new shared implementation")
    assert execute(repo, config) == "cpcp"


def test_partner_source_content_invalidates_native_consumers(repo, config):
    partner = repo / ".git/partner"
    partner.mkdir()
    subprocess.run(["git", "init", "-q", str(partner)], check=True)
    source = partner / "bridge.h"
    source.write_text("layout one")
    config["repositories"] = {"binding": str(partner)}
    config["gates"][0]["repositories"] = ["binding"]
    assert execute(repo, config) == "cp"
    assert execute(repo, config) == "cp"
    source.write_text("layout two")
    assert execute(repo, config) == "cpcp"


def test_partner_source_mutation_never_enters_success_cache(repo, config):
    partner = repo / ".git/partner"
    partner.mkdir()
    subprocess.run(["git", "init", "-q", str(partner)], check=True)
    source = partner / "bridge.h"
    source.write_text("initial")
    config["repositories"] = {"binding": str(partner)}
    config["gates"][0]["repositories"] = ["binding"]
    config["gates"][0]["run"] = f"printf mutated > '{source}'"
    runner = v.Runner(repo, config)
    with pytest.raises(ValueError, match="source changed"):
        runner.execute(runner.select())
    assert not list((repo / ".git/molci/success").glob("*.json"))


def test_artifact_export_keeps_other_products_in_success_receipt(repo, config, monkeypatch):
    hashed = []
    original = v.Runner.artifacts

    def track(self, key, gate):
        hashed.append(gate["id"])
        return original(self, key, gate)

    monkeypatch.setattr(v.Runner, "artifacts", track)
    gate = config["gates"][0]
    gate.update(
        produces=["*.whl", "*.tar.gz"],
        artifact_directory="OUTPUT",
        artifact_environment="TESTED_WHEEL",
        artifact_export="*.whl",
        run='printf wheel > "$OUTPUT/a.whl"; printf sdist > "$OUTPUT/a.tar.gz"',
    )
    config["gates"][1]["run"] = '[ "$(cat "$TESTED_WHEEL")" = wheel ]; printf p >> .git/count'
    assert execute(repo, config) == "p"
    assert execute(repo, config) == "p"
    assert hashed.count("core") == 2  # once when built and once on the cache hit
    sdist = next((repo / ".git/molci/artifacts").glob("*/*.tar.gz"))
    sdist.write_text("corrupt")
    assert execute(repo, config) == "p"
    assert sdist.read_text() == "sdist"


def test_missing_workspace_binary_invalidates_the_producer(repo, config):
    config["gates"][0]["workspace_artifacts"] = [".git/built-binary"]
    config["gates"][0]["run"] += "; printf executable > .git/built-binary"
    assert execute(repo, config) == "cp"
    assert execute(repo, config) == "cp"
    (repo / ".git/built-binary").unlink()
    assert execute(repo, config) == "cpc"
    assert (repo / ".git/built-binary").read_text() == "executable"


def verify(repo, config) -> int:
    runner = v.Runner(repo, config)
    return runner.execute(runner.select())


def test_cached_success_restores_the_workspace_state_it_left(repo, config):
    # The gate installs the wheel it tests; a failing run of other sources
    # installs its own build. Back on the tested sources, the cached success
    # must put the tested wheel back, not credit the other build.
    gate = config["gates"][0]
    gate.update(
        produces=["*.whl"],
        artifact_directory="WHEEL_DIR",
        artifact_environment="TESTED_WHEEL",
        run='cp core.rs "$WHEEL_DIR/core.whl"; cp core.rs .git/installed; grep -qx core core.rs',
        restore='cp "$TESTED_WHEEL" .git/installed',
    )
    config["gates"] = [gate]
    installed = repo / ".git/installed"
    assert verify(repo, config) == 0
    (repo / "core.rs").write_text("broken")
    assert verify(repo, config) != 0
    assert installed.read_text() == "broken"
    (repo / "core.rs").write_text("core")
    assert verify(repo, config) == 0
    assert installed.read_text() == "core"


def test_failed_restore_fails_the_cached_gate(repo, config):
    config["gates"][0]["restore"] = "[ ! -f .git/fail ]"
    assert verify(repo, config) == 0
    assert verify(repo, config) == 0
    (repo / ".git/fail").touch()
    assert verify(repo, config) != 0
    assert (repo / ".git/count").read_text() == "cp"


@pytest.fixture
def uv_calls(repo, monkeypatch):
    """A uv on PATH that records its arguments, names a fake interpreter for
    `python -c` and fails pytest unless core.rs holds the tested source."""
    tools = repo / ".git/bin"
    tools.mkdir()
    calls = repo / ".git/uv-calls"
    uv = tools / "uv"
    uv.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$*\" >> '{calls}'\n"
        'case "$*" in\n'
        '  *"python -c"*) printf /fake/python ;;\n'
        '  *" pytest -q"*) grep -qx core core.rs ;;\n'
        "esac\n"
    )
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    return calls


def test_cached_python_reinstalls_its_tested_wheel(repo, uv_calls):
    # The rust-python profile's own `python` restore.
    config = v.profile(repo)
    gate = next(g for g in config["gates"] if g["id"] == "python")
    gate.update(
        run='cp core.rs "$MOLPY_WHEEL_DIR/molcrafts_molpy-0-py3-none-any.whl"; '
        "grep -qx core core.rs",
        inputs=["core.rs"],
        extra_inputs=[],
        depends_on=[],
        tools=[],
    )
    config["gates"] = [gate]
    assert verify(repo, config) == 0
    (repo / "core.rs").write_text("broken")
    assert verify(repo, config) != 0
    (repo / "core.rs").write_text("core")
    runner = v.Runner(repo, config)
    assert runner.execute(runner.select()) == 0
    wheel = Path(runner.env["MOLPY_TESTED_WHEEL"])
    assert wheel.read_text() == "core"
    (install,) = [c for c in uv_calls.read_text().splitlines() if c.startswith("pip install")]
    assert install.endswith(f"--no-deps --reinstall {wheel.as_posix()}")


def test_cached_molpack_python_reinstalls_its_tested_wheels(repo, uv_calls):
    # The molpack profile's own `python` gate and restore; only the two wheel
    # builds are replaced.
    (repo / ".gitignore").write_text(".venv/\n")
    pins = repo / ".github/partners.env"
    pins.write_text(pins.read_text().replace("rust-python", "molpack"))
    config = v.profile(repo)
    gates = {g["id"]: g for g in config["gates"]}
    gates["molpy-wheel"].update(
        run='cp core.rs "$MOLPY_WHEEL_DIR/molcrafts_molpy-0-py3-none-any.whl"; '
        "mkdir -p python/.venv; printf environment > python/.venv/pyvenv.cfg",
        inputs=["core.rs"],
        depends_on=[],
        repositories=[],
    )
    gates["molpack-wheel"].update(
        run='cp core.rs "$MOLPACK_WHEEL_DIR/molpack-0-py3-none-any.whl"',
        inputs=["core.rs"],
        repositories=[],
    )
    config["gates"] = [gates[name] for name in ("molpy-wheel", "molpack-wheel", "python")]
    for gate in config["gates"]:
        gate["tools"] = []
    assert verify(repo, config) == 0
    (repo / "core.rs").write_text("broken")
    assert verify(repo, config) != 0
    (repo / "core.rs").write_text("core")
    uv_calls.unlink()
    runner = v.Runner(repo, config)
    assert runner.execute(runner.select()) == 0
    wheels = [Path(runner.env[n]) for n in ("MOLPY_TESTED_WHEEL", "MOLPACK_TESTED_WHEEL")]
    assert [w.read_text() for w in wheels] == ["core", "core"]
    (install,) = [c for c in uv_calls.read_text().splitlines() if c.startswith("pip install")]
    assert install.endswith("--force-reinstall " + " ".join(w.as_posix() for w in wheels))
    assert not [c for c in uv_calls.read_text().splitlines() if c.endswith(" pytest -q")]


def test_molpack_exports_its_wheel_without_the_venv_marker(repo, config):
    (repo / ".gitignore").write_text(".venv/\n")
    pins = repo / ".github/partners.env"
    pins.write_text(pins.read_text().replace("rust-python", "molpack"))
    gate = next(g for g in v.profile(repo)["gates"] if g["id"] == "molpy-wheel")
    gate.update(
        run=(
            'printf wheel > "$MOLPY_WHEEL_DIR/molcrafts_molpy-test.whl"; '
            "mkdir -p python/.venv; printf environment > python/.venv/pyvenv.cfg"
        ),
        depends_on=[],
        tools=[],
        repositories=[],
    )
    config["gates"] = [gate]
    runner = v.Runner(repo, config)
    assert runner.execute(runner.select()) == 0
    assert Path(runner.env["MOLPY_TESTED_WHEEL"]).read_text() == "wheel"


def test_native_selection_omits_only_explicitly_unsupported_platforms(repo, config, monkeypatch):
    config["gates"][1]["os"] = ["Windows"]
    monkeypatch.setattr(v.platform, "system", lambda: "Darwin")
    runner = v.Runner(repo, config)
    assert [g["id"] for g in runner.select()] == ["core"]
    with pytest.raises(ValueError, match="UNSUPPORTED PLATFORM"):
        runner.select(gate="python")


def test_profile_command_and_target_are_cache_inputs(repo, config):
    execute(repo, config)
    config["gates"][1]["run"] = "printf P >> .git/count"
    assert execute(repo, config) == "cpcP"
    runner = v.Runner(repo, config)
    runner.platform = "Other-Architecture"
    assert runner.execute(runner.select()) == 0
    assert (repo / ".git/count").read_text() == "cpcPcP"


@pytest.mark.parametrize("failure", ["exit 7", "kill -TERM $$"])
def test_failure_or_interruption_never_cached(repo, config, failure):
    config["gates"][0]["run"] += "; " + failure
    for _ in range(2):
        runner = v.Runner(repo, config)
        assert runner.execute(runner.select()) != 0
    assert (repo / ".git/count").read_text() == "cc"
    assert not list((repo / ".git/molci/success").glob("*.json"))


def test_mutating_source_never_cached(repo, config):
    config["gates"][0]["run"] = "printf changed > core.rs"
    runner = v.Runner(repo, config)
    with pytest.raises(ValueError, match="source changed"):
        runner.execute(runner.select())
    assert not list((repo / ".git/molci/success").glob("*.json"))


def test_artifact_corruption_invalidates_producer_and_reuses_only_verified_bytes(repo, config):
    config["gates"][0]["produces"] = ["*.whl"]
    config["gates"][0]["artifact_directory"] = "MOLPY_WHEEL_DIR"
    config["gates"][0]["run"] += '; printf wheel > "$MOLPY_WHEEL_DIR/test.whl"'
    execute(repo, config)
    wheel = next((repo / ".git/molci/artifacts").glob("*/*.whl"))
    wheel.write_text("corrupted")
    assert execute(repo, config) == "cpc"
    assert wheel.read_text() == "wheel"


def test_all_pushed_refs_must_match_verified_snapshot(repo):
    sha = v.git(repo, "rev-parse", "HEAD")
    row = f"refs/heads/dev {sha} refs/heads/dev {'0' * 40}"
    assert v.push_commit(repo, row + "\n" + row.replace("dev", "other")) == sha
    (repo / "core.rs").write_text("changed")
    with pytest.raises(ValueError, match="uncommitted"):
        v.push_commit(repo, row)
    subprocess.run(["git", "commit", "-qam", "next"], cwd=repo, check=True)
    with pytest.raises(ValueError, match="differs from HEAD"):
        v.push_commit(repo, row)
    with pytest.raises(ValueError, match="missing Git push refs"):
        v.push_commit(repo, "")


def test_concurrent_runs_share_one_completed_success(repo, config):
    config["gates"][0]["run"] = "sleep 0.2; printf c >> .git/count"
    script = (
        "import json; from pathlib import Path; from molcrafts_ci.validation import Runner; "
        f"r=Runner(Path({str(repo)!r}),json.loads({json.dumps(config)!r})); "
        "raise SystemExit(r.execute(r.select()))"
    )
    children = [
        subprocess.Popen(
            [sys.executable, "-c", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=os.environ,
        )
        for _ in range(2)
    ]
    for child in children:
        stdout, stderr = child.communicate(timeout=20)
        assert child.returncode == 0, (stdout, stderr)
    assert (repo / ".git/count").read_text() == "cp"


@pytest.mark.parametrize("beside", ["worktree", "own directories", "same directories"])
def test_only_runs_that_share_a_workspace_wait_for_each_other(
    repo, config, tmp_path_factory, beside
):
    meeting = tmp_path_factory.mktemp("meeting")
    # Each gate reports itself, then waits for the other one to be running too.
    meet = (
        f"touch {meeting}/$RUN_NAME; for i in $(seq 30); do "
        f'[ "$(ls {meeting} | wc -l)" = 2 ] && exit 0; sleep 0.1; done; '
        f"rm {meeting}/$RUN_NAME; exit 9"
    )
    config["gates"] = [
        dict(id="core", stage="pre-push", inputs=["core.rs"], run=meet),
        dict(id="python", stage="pre-push", inputs=["python.py"], run=meet),
    ]
    other = repo
    if beside == "worktree":
        other = tmp_path_factory.mktemp("trees") / "other"
        subprocess.run(["git", "worktree", "add", "-q", str(other)], cwd=repo, check=True)
    runs = []
    for name, root, gate in (("a", repo, "core"), ("b", other, "python")):
        code = (
            "import json,sys; from pathlib import Path; "
            "from molcrafts_ci.validation import Runner; "
            f"r=Runner(Path({str(root)!r}),json.loads({json.dumps(json.dumps(config))})); "
            f"sys.exit(r.execute(r.select(gate={gate!r})))"
        )
        env = {**os.environ, "RUN_NAME": name}
        if beside == "own directories":
            env |= {
                "CARGO_TARGET_DIR": f"/target-{name}",
                "UV_PROJECT_ENVIRONMENT": f"/venv-{name}",
            }
        runs.append(subprocess.Popen([sys.executable, "-c", code], env=env))
    codes = [run.wait(timeout=60) for run in runs]
    assert codes == ([9, 9] if beside == "same directories" else [0, 0])


def test_runs_side_by_side_share_a_prerequisite_and_do_not_wait_for_the_rest(
    repo, config, tmp_path_factory
):
    meeting = tmp_path_factory.mktemp("meeting")
    meet = (
        f"touch {meeting}/$RUN_NAME; for i in $(seq 100); do "
        f'[ "$(ls {meeting} | wc -l)" = 2 ] && exit 0; sleep 0.1; done; exit 9'
    )
    build = "printf x >> .git/builds; sleep 1"
    config["gates"] = [
        dict(id="core", stage="pre-push", inputs=["core.rs"], run=build),
        dict(id="python", stage="pre-push", inputs=["python.py"], run=meet, depends_on=["core"]),
        dict(id="docs", stage="pre-push", inputs=["README.md"], run=meet, depends_on=["core"]),
    ]
    runs = []
    for gate in ("python", "docs"):
        code = (
            "import json,sys; from pathlib import Path; "
            "from molcrafts_ci.validation import Runner; "
            f"r=Runner(Path({str(repo)!r}),json.loads({json.dumps(json.dumps(config))})); "
            f"sys.exit(r.execute(r.select(gate={gate!r})))"
        )
        env = {
            **os.environ,
            "RUN_NAME": gate,
            "CARGO_TARGET_DIR": f"/target-{gate}",
            "UV_PROJECT_ENVIRONMENT": f"/venv-{gate}",
        }
        runs.append(subprocess.Popen([sys.executable, "-c", code], env=env))
    assert [run.wait(timeout=60) for run in runs] == [0, 0]
    assert (repo / ".git/builds").read_text() == "x"


def result_action():
    path = Path(__file__).parents[1] / "actions/validation-result/result.py"
    spec = importlib.util.spec_from_file_location("validation_result", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def result_needs(matrix="{}", ports="{}"):
    outputs = {"validate": "true", "native": "true", "matrix": matrix, "ports": ports}
    return {
        "context": {"result": "success", "outputs": outputs},
        "native": {"result": "success"},
        "platform": {"result": "success" if matrix else "skipped"},
        "ports": {"result": "success" if ports else "skipped"},
    }


def test_result_rejects_missing_skipped_failed_and_cancelled_platforms():
    check = result_action().check
    assert check(result_needs()) == []
    for status in ["skipped", "failure", "cancelled", None]:
        for job in ["context", "native", "platform", "ports"]:
            needs = result_needs()
            needs[job]["result"] = status
            assert check(needs), (job, status)
    for decision in ["false", "", None]:
        needs = result_needs()
        needs["context"]["outputs"]["validate"] = decision
        assert check(needs)
    for job in ["platform", "ports"]:
        needs = result_needs()
        del needs[job]
        assert check(needs)


def test_result_expects_a_job_without_lanes_to_be_skipped():
    check = result_action().check
    assert check(result_needs(matrix="")) == []
    assert check(result_needs(ports="")) == []
    assert check(result_needs(matrix="", ports="")) == []  # a pull request: native alone
    needs = result_needs(matrix="", ports="")
    needs["context"]["outputs"]["native"] = "false"
    needs["native"]["result"] = "skipped"
    assert check(needs)
    needs = result_needs(matrix="")
    needs["platform"]["result"] = "failure"
    assert check(needs)


@pytest.mark.parametrize("master", ["true", "false"])
@pytest.mark.parametrize(
    "profile,native,linux,ports",
    [
        ("rust-python", "true", ["wasm"], ["windows", "macos"]),
        ("rust-python", "false", ["linux", "wasm"], ["windows", "macos"]),
        ("cpp-python", "true", [], ["macos", "windows"]),
        ("cpp-python", "false", ["linux"], ["macos", "windows"]),
        ("molpack", "true", [], ["macos", "windows"]),
    ],
)
def test_plan_separates_linux_from_the_lanes_of_master(
    tmp_path, profile, native, linux, ports, master
):
    action = Path(__file__).parents[1] / "actions/validation-plan"
    step = yaml.safe_load((action / "action.yml").read_text(encoding="utf-8"))["runs"]["steps"][0]
    out = tmp_path / "output"
    env = os.environ | {
        "NATIVE": native,
        "MASTER": master,
        "PROFILE": profile,
        "GITHUB_ACTION_PATH": str(action),
        "GITHUB_OUTPUT": str(out),
    }
    subprocess.run(["bash", "-e", "-c", step["run"]], env=env, check=True)
    got = dict(line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines())

    def lanes(text):
        return [row["lane"] for row in json.loads(text)["include"]] if text else []

    assert lanes(got["matrix"]) == linux
    assert lanes(got["ports"]) == (ports if master == "true" else [])


def test_full_failure_revokes_an_existing_success(repo, config):
    config["gates"][0]["run"] = "[ ! -f .git/fail ]"
    execute(repo, config)
    (repo / ".git/fail").touch()
    for full in (True, False):
        runner = v.Runner(repo, config)
        assert runner.execute(runner.select(), full=full) != 0


def test_build_environment_and_ignored_corpus_invalidate(repo, config, monkeypatch):
    config["gates"][0]["extra_inputs"] = ["ignored/**/*"]
    (repo / ".git/info/exclude").write_text("ignored/\n")
    execute(repo, config)
    (repo / "ignored").mkdir()
    (repo / "ignored/fixture").write_text("fixture")
    assert execute(repo, config) == "cpcp"
    monkeypatch.setenv("RUSTFLAGS", "-C opt-level=1")
    assert execute(repo, config) == "cpcpcp"


@pytest.mark.parametrize("status", [0, 23])
def test_hpc_submission_is_not_completed_verification(repo, config, monkeypatch, status):
    launcher = repo / "fake-runner"
    launcher.write_text(f"#!/bin/sh\nexit {status}\n")
    launcher.chmod(0o755)
    monkeypatch.setenv("MOLCRAFTS_HOOK_RUNNER", str(launcher))
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    monkeypatch.setattr(v, "profile", lambda root: config)
    code = v.main(["verify", "--root", str(repo)])
    assert code == (2 if status == 0 else status)
    assert not (repo / ".git/count").exists()


def test_hpc_rejects_a_different_source_snapshot(repo, config, monkeypatch):
    monkeypatch.setattr(v, "profile", lambda root: config)
    assert v.main(["verify", "--root", str(repo), "--snapshot", "wrong"]) == 2
    assert not (repo / ".git/count").exists()


@pytest.mark.parametrize("kind", ["cycle", "missing", "duplicate"])
def test_invalid_gate_graph_fails_before_execution(repo, config, monkeypatch, kind):
    import yaml

    directory = repo / "engine/profiles"
    directory.mkdir(parents=True)
    monkeypatch.setattr(v, "implementation", lambda: directory.parent)
    if kind == "cycle":
        config["gates"][0]["depends_on"] = ["python"]
    elif kind == "missing":
        config["gates"][0]["depends_on"] = ["missing"]
    else:
        config["gates"].append(config["gates"][0])
    (directory / "rust-python.yml").write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        v.profile(repo)


def test_commit_checks_do_not_claim_native_verification(repo, config, monkeypatch, capsys):
    config["gates"][0]["stage"] = "pre-commit"
    monkeypatch.setattr(v, "profile", lambda root: config)
    assert v.main(["check", "--root", str(repo)]) == 0
    output = capsys.readouterr().out
    assert "Commit checks: PASS" in output
    assert "Native verification: PASS" not in output


def test_wrong_platform_lane_fails_before_execution(repo, config):
    config["platforms"] = {"windows": {"os": "UnsupportedOS", "gates": ["core"]}}
    with pytest.raises(ValueError, match="UNSUPPORTED PLATFORM"):
        v.Runner(repo, config).select(lane="windows")


def test_user_cargo_configuration_invalidates_success(repo, config, monkeypatch):
    home = repo / ".git/cargo-home"
    home.mkdir()
    monkeypatch.setenv("CARGO_HOME", str(home))
    execute(repo, config)
    (home / "config.toml").write_text('[build]\nrustflags = ["--cfg", "different"]\n')
    assert execute(repo, config) == "cpcp"
