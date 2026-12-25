"""Gate gate graph and local successful-result receipts.

Receipts are a developer optimisation, never a remote attestation. GitHub
always executes its selected gates with cache reuse disabled.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import platform
import random
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import ExitStack
from pathlib import Path

import yaml

from molcrafts_ci.jsonutil import dumps_deterministic
from molcrafts_ci.run import bash_executable
from molcrafts_ci.workspace import clean_git_env

OS_USE = re.compile(r"\bstd::os::(?:unix|windows)\b")


def check_os_cfg(cwd: Path) -> int:
    bad: list[str] = []
    skip = {".git", "target", "node_modules", "dist"}
    for path in cwd.rglob("*.rs"):
        if skip.intersection(path.parts):
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for index, line in enumerate(lines):
            if not OS_USE.search(line) or line.lstrip().startswith("//"):
                continue
            prev = lines[index - 1] if index else ""
            if "#[cfg" in prev or "#[cfg" in line or "os-gated" in prev or "os-gated" in line:
                continue
            bad.append(f"{path.relative_to(cwd)}:{index + 1}: std::os without #[cfg")
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    return 0


def implementation() -> Path:
    source = Path(__file__).resolve().parents[2]
    return source if (source / "profiles").is_dir() else Path(__file__).parent / "assets"


def pins(root: Path) -> dict[str, str]:
    path = root / ".github/partners.env"
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, sep, value = line.partition("=")
            if not sep or key in result:
                raise ValueError(f"{path}: invalid or duplicate pin: {line!r}")
            result[key] = value.strip()
    from molcrafts_ci.partners import CI_VERSION, SHA

    ref = result.get("CI_REF", "")
    if not (CI_VERSION.fullmatch(ref) or SHA.fullmatch(ref)):
        raise ValueError(f"{path}: CI_REF must name a release such as v0.3.0")
    return result


def profile(root: Path) -> dict:
    name = pins(root).get("CI_PROFILE", "")
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError("invalid CI_PROFILE")
    data = yaml.safe_load((implementation() / "profiles" / f"{name}.yml").read_text("utf-8"))
    gates = data["gates"]
    registry = {g["id"]: g for g in gates}
    if len(registry) != len(gates) or not gates:
        raise ValueError("gate IDs must be unique and nonempty")
    ordered, active = [], set()

    def visit(name: str) -> None:
        if name not in registry:
            raise ValueError(f"unknown gate dependency: {name}")
        if name in active:
            raise ValueError(f"circular gate dependency: {name}")
        gate = registry[name]
        if gate in ordered:
            return
        if gate.get("stage") not in ("pre-commit", "pre-push", "measurement") or not gate.get(
            "run"
        ):
            raise ValueError(f"{name}: stage and canonical run command are required")
        active.add(name)
        for dep in gate.get("depends_on", []):
            visit(dep)
        active.remove(name)
        ordered.append(gate)

    for name in registry:
        visit(name)
    data["gates"] = ordered
    return data


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        env=clean_git_env(),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip("\n")


class Lock:
    """An OS lock on a file, released on interruption. Windows has no shared mode:
    there a shared lock is an exclusive one."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = path.open("a+b")
        self.locked = False

    def __enter__(self) -> Lock:
        return self

    def __exit__(self, *_) -> None:
        self.stream.close()

    def exclusive(self) -> None:
        self._take(shared=False)

    def shared(self) -> None:
        self._take(shared=True)

    def try_exclusive(self) -> bool:
        """Take it exclusively if no other run holds it; if one does, let go."""
        if os.name == "nt":
            self.exclusive()
            return True
        import fcntl

        try:
            fcntl.flock(self.stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fcntl.flock(self.stream, fcntl.LOCK_UN)
            return False
        return True

    def _take(self, shared: bool) -> None:
        if os.name != "nt":
            import fcntl

            fcntl.flock(self.stream, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
            return
        import msvcrt

        if self.locked:
            return
        self.stream.write(b"\0")
        self.stream.flush()
        while not self.locked:
            self.stream.seek(0)
            try:
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
                self.locked = True
            except OSError:
                time.sleep(0.1)


def digest(value) -> str:
    return hashlib.sha256(dumps_deterministic(value).encode()).hexdigest()


def execute_command(command: list[str], root: Path, env: dict, stream) -> int:
    """Keep the artifact lock until interrupted child processes have terminated."""
    child = subprocess.Popen(
        command,
        cwd=root,
        env=env,
        stdout=stream,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
    )
    try:
        return child.wait()
    except BaseException:
        if child.poll() is None:
            if os.name == "nt":
                child.terminate()
            else:
                os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    child.kill()
                else:
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        raise


def contents(root: Path) -> dict[str, str]:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    result = {}
    for name in sorted(set(listed.split("\0")) - {""}):
        path = root / name
        if path.is_symlink():
            # Include target bytes as well: a changed symlink target is an input.
            result[name] = digest([os.readlink(path), path.read_bytes().hex()])
        elif path.is_file():
            result[name] = digest([path.stat().st_mode & 0o111, path.read_bytes().hex()])
        elif path.exists():
            raise ValueError(f"unsupported source input {name} (submodule/directory)")
    return result


def push_commit(root: Path, refs: str) -> str:
    """Fail closed for every pushed tip, including annotated tags and multiple refs."""
    head = git(root, "rev-parse", "HEAD")
    rows = [row.split() for row in refs.splitlines() if row.strip()]
    if not rows or any(len(row) != 4 for row in rows):
        raise ValueError(
            "missing Git push refs; run `molci doctor --install-hooks` to capture all refs"
        )
    for local_ref, local_sha, remote_ref, remote_sha in rows:
        if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (local_sha, remote_sha)):
            raise ValueError(f"invalid push SHA for {local_ref}")
        if local_sha == "0" * 40:
            continue
        commit = git(root, "rev-parse", f"{local_sha}^{{commit}}")
        if commit != head:
            raise ValueError(
                f"{local_ref} -> {remote_ref}: pushed commit {commit} differs from HEAD {head}; "
                "push each source snapshot from its own clean worktree"
            )
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("uncommitted source changes: commit/stash them before pushing")
    return head


# Where a run builds, not what it checks: no part of a gate's key.
PLACES = ("CARGO_TARGET_DIR", "UV_PROJECT_ENVIRONMENT")


class Runner:
    def __init__(self, root: Path, config: dict):
        self.root, self.config = root.resolve(), config
        self.gates = {g["id"]: g for g in config["gates"]}
        common = Path(git(root, "rev-parse", "--git-common-dir"))
        self.cache = (root / common).resolve() / "molci"
        self.files = contents(root)
        self.keys: dict[str, str] = {}
        self.repositories: dict[Path, dict[str, str]] = {}
        self.env = clean_git_env()
        self.env.pop("VIRTUAL_ENV", None)
        self.env.update(
            MOLCI_ROOT=self.root.as_posix(),
            MOLCI_PYTHON=Path(sys.executable).as_posix(),
            MOLCI_CHECKS_DIR=(Path(__file__).parent / "checks").as_posix(),
            MOLCRAFTS_PARTNERS_ROOT=str(self.root),
        )
        self.tools: dict[str, str] = {}
        package = Path(__file__).parent
        self.engine = digest(
            {
                str(p.relative_to(package)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__), *sorted((package / "checks").glob("*"))]
                if p.is_file() and p.suffix in (".py", ".sh", ".yml", ".yaml")
            }
        )
        self.platform = f"{platform.system()}-{platform.machine()}"
        # Formatting globs do not establish that a source has native coverage.
        known = config.get("global_inputs", []) + [
            p for g in config["gates"] if g["stage"] == "pre-push" for p in g.get("inputs", [])
        ]
        self.unknown = {
            p: h
            for p, h in self.files.items()
            if not any(fnmatch.fnmatchcase(p, pattern) for pattern in known)
        }

    def select(
        self, stage: str = "pre-push", gate: str | None = None, lane: str | None = None
    ) -> list[dict]:
        if gate and gate not in self.gates:
            raise ValueError(f"unknown gate: {gate}")
        if gate and (
            platform.system() not in self.gates[gate].get("os", [platform.system()])
            or platform.machine() not in self.gates[gate].get("arch", [platform.machine()])
        ):
            raise ValueError(f"UNSUPPORTED PLATFORM {self.platform}: gate {gate}")
        lanes = self.config.get("platforms", {})
        if lane and lane not in lanes:
            raise ValueError(f"unknown platform lane: {lane}")
        if lane and lanes[lane].get("os") not in (None, platform.system()):
            raise ValueError(
                f"UNSUPPORTED PLATFORM: lane {lane} requires {lanes[lane]['os']}, "
                f"running on {platform.system()}"
            )
        wanted = (
            {gate}
            if gate
            else set(lanes[lane]["gates"])
            if lane and not lanes[lane].get("all_native")
            else {
                g["id"]
                for g in self.gates.values()
                if (
                    (stage == "pre-push" and g["stage"] in ("pre-commit", "pre-push"))
                    or g["stage"] == stage
                )
                and platform.system() in g.get("os", [platform.system()])
                and platform.machine() in g.get("arch", [platform.machine()])
            }
        )
        pending = list(wanted)
        while pending:
            for dep in self.gates[pending.pop()].get("depends_on", []):
                if dep not in wanted:
                    wanted.add(dep)
                    pending.append(dep)
        return [g for g in self.gates.values() if g["id"] in wanted]

    def key(self, gate: dict) -> str:
        repositories = {}
        for name in gate.get("repositories", []):
            source = (self.root / self.config["repositories"][name]).resolve()
            if not source.is_dir():
                raise ValueError(f"missing dependency {source}; run `molci run partners`")
            if Path(git(source, "rev-parse", "--show-toplevel")).resolve() != source:
                raise ValueError(f"dependency must be a Git checkout: {source}")
            snapshot = contents(source)
            if self.repositories.setdefault(source, snapshot) != snapshot:
                raise ValueError(f"dependency source changed during validation: {source}")
            repositories[name] = {"path": str(source), "contents": snapshot}
        tools = {}
        for probe in gate.get("tools", []):
            if isinstance(probe, str):
                probe = self.config["tools"][probe]
            if isinstance(probe, dict):
                if platform.system() not in probe.get("os", [platform.system()]):
                    continue
                command = probe["run"]
                if self.env.get(probe.get("environment")):
                    command = shlex.split(self.env[probe["environment"]]) + command[1:]
            else:
                command = probe
            name = command[0]
            if not shutil.which(name):
                raise ValueError(
                    f"MISSING TOOL {name}: install it, then rerun `molci run {gate['id']}`"
                )
            identity = json.dumps(command)
            if identity not in self.tools:
                out = subprocess.run(
                    command, cwd=self.root, env=self.env, check=True, capture_output=True, text=True
                )
                self.tools[identity] = out.stdout + out.stderr
            tools[identity] = self.tools[identity]
        inputs = {
            p: h
            for p, h in self.files.items()
            if any(
                fnmatch.fnmatchcase(p, pattern)
                for pattern in self.config.get("global_inputs", []) + gate.get("inputs", [])
            )
        }
        # Ignored downloaded corpora are not source, but do affect tests.
        for pattern in gate.get("extra_inputs", []):
            for path in sorted(self.root.glob(pattern)):
                if path.is_file():
                    inputs[str(path.relative_to(self.root))] = hashlib.sha256(
                        path.read_bytes()
                    ).hexdigest()
        execution = {
            k: v
            for k, v in self.env.items()
            if k not in PLACES
            and (
                k.startswith(
                    ("CARGO_", "RUST", "UV_", "PYTHON", "CC", "CXX", "CMAKE_", "MOLCRAFTS_", "ATV_")
                )
                or k in self.config.get("environment", [])
            )
        }
        cargo_home = Path(self.env.get("CARGO_HOME", Path.home() / ".cargo"))
        config_paths = [cargo_home / name for name in ("config", "config.toml")]
        for ancestor in (self.root, *self.root.parents):
            config_paths.extend(ancestor / ".cargo" / name for name in ("config", "config.toml"))
        config_paths.extend(
            [
                Path(self.env.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "uv/uv.toml",
                Path(self.env.get("APPDATA", Path.home() / ".config")) / "uv/uv.toml",
                Path("/etc/uv/uv.toml"),
            ]
        )
        if self.env.get("UV_CONFIG_FILE"):
            config_paths.append(Path(self.env["UV_CONFIG_FILE"]))
        external = {
            str(path): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in set(config_paths)
            if path.is_file()
        }
        return digest(
            {
                "gate": gate,
                "profile": self.config,
                "pins": pins(self.root),
                "inputs": inputs,
                "unknown": self.unknown,
                "dependencies": {d: self.keys[d] for d in gate.get("depends_on", [])},
                "platform": [self.platform, platform.platform()],
                "python": sys.version,
                "tools": tools,
                "environment": execution,
                "engine": self.engine,
                "external_configuration": external,
                "repositories": repositories,
            }
        )

    def artifacts(self, key: str, gate: dict) -> dict[str, str]:
        directory = self.cache / "artifacts" / key
        result = {}
        for pattern in gate.get("produces", []):
            files = sorted(directory.glob(pattern))
            if not files:
                raise ValueError(f"{gate['id']}: missing artifact {directory / pattern}")
            for path in files:
                with path.open("rb") as stream:
                    result[str(path)] = hashlib.file_digest(stream, "sha256").hexdigest()
        for pattern in gate.get("workspace_artifacts", []):
            files = sorted(path for path in self.root.glob(pattern) if path.is_file())
            if not files:
                raise ValueError(f"{gate['id']}: missing build artifact {pattern}")
            for path in files:
                with path.open("rb") as stream:
                    result[str(path)] = hashlib.file_digest(stream, "sha256").hexdigest()
        return result

    def cached_receipt(self, key: str, gate: dict) -> dict | None:
        path = self.cache / "success" / f"{key}.json"
        if not path.is_file():
            return None
        try:
            receipt = json.loads(path.read_text("utf-8"))
            if receipt == {"key": key, "artifacts": self.artifacts(key, gate)}:
                return receipt
            return None
        except (OSError, ValueError):
            return None

    def lock(self, kind: str, *of: str | None) -> Lock:
        return Lock(self.cache / "locks" / f"{kind}-{digest(of)}.lock")

    def reuse(self, key: str, gate: dict, lock: Lock) -> dict | None:
        """The receipt of a matching success. With one the lock is shared, so that
        its artifacts stay; without one it is exclusive, to run the gate."""
        while True:
            lock.shared()  # waits for a run of the same key and takes its result
            receipt = self.cached_receipt(key, gate)
            if receipt is not None:
                return receipt
            # Never wait for exclusive use: another run that finds nothing either may
            # get it first, and then keeps the lock shared until its last gate ends.
            if lock.try_exclusive():
                receipt = self.cached_receipt(key, gate)
                if receipt is not None:
                    lock.shared()
                return receipt
            time.sleep(random.uniform(0.01, 0.1))

    def execute(
        self,
        gates: list[dict],
        *,
        full: bool = False,
        explain: bool = False,
        label: str = "Native verification",
    ) -> int:
        commit = git(self.root, "rev-parse", "HEAD")
        print(
            f"MolCrafts CI\nCommit: {commit}\nPlatform: {self.platform}\n"
            f"Profile: {self.config['name']}",
            flush=True,
        )
        with ExitStack() as held:
            # What a run writes besides artifacts: the checkout, the Cargo target
            # directory and the Python environment. Runs that share none of it, such
            # as those of two worktrees, work side by side.
            places = [self.env.get(name) for name in PLACES]
            held.enter_context(self.lock("workspace", str(self.root), *places)).exclusive()
            # Re-read after locking: another process may have changed source/artifacts.
            if contents(self.root) != self.files:
                raise ValueError("source changed while waiting for validation lock; retry")
            for gate in gates:
                name = gate["id"]
                if platform.system() not in gate.get(
                    "os", [platform.system()]
                ) or platform.machine() not in gate.get("arch", [platform.machine()]):
                    raise ValueError(f"UNSUPPORTED PLATFORM {self.platform}: required gate {name}")
                key = self.key(gate)
                self.keys[name] = key
                reusable = not full and not gate.get("always") and bool(gate.get("inputs"))
                record = None
                if explain:
                    if reusable:
                        record = self.cached_receipt(key, gate)
                else:
                    receipt_lock = held.enter_context(self.lock("gate", key))
                    if reusable:
                        record = self.reuse(key, gate, receipt_lock)
                    else:
                        receipt_lock.exclusive()
                hit = record is not None
                if explain:
                    reason = (
                        "matching successful receipt and artifacts"
                        if hit
                        else "native requirement; no matching success"
                    )
                    print(f"{'CACHED' if hit else 'SELECT'}  {name}: {reason}")
                    if hit:
                        self.keys[name] = digest(record)
                    continue
                if record is not None:
                    print(f"CACHED  {name}", flush=True)
                else:
                    receipt = self.cache / "success" / f"{key}.json"
                    receipt.unlink(missing_ok=True)
                    artifact_dir = self.cache / "artifacts" / key
                    artifact_dir.mkdir(parents=True, exist_ok=True)
                    if gate.get("artifact_directory"):
                        self.env[gate["artifact_directory"]] = artifact_dir.as_posix()
                    log = self.cache / "logs" / f"{name}-{key}.log"
                    print(f"RUN     {name} (log: {log})", flush=True)
                    started = time.monotonic()
                    code = self.launch(name, gate["run"], log, self.env | gate.get("env", {}))
                    if code:
                        return code
                    if contents(self.root) != self.files or any(
                        contents(path) != snapshot for path, snapshot in self.repositories.items()
                    ):
                        raise ValueError(
                            f"{name}: source changed during validation; result not cached"
                        )
                    record = {"key": key, "artifacts": self.artifacts(key, gate)}
                    receipt.parent.mkdir(parents=True, exist_ok=True)
                    with tempfile.NamedTemporaryFile(dir=receipt.parent, delete=False) as stream:
                        stream.write(dumps_deterministic(record).encode())
                        temporary = Path(stream.name)
                    temporary.replace(receipt)
                    print(f"PASS    {name} ({time.monotonic() - started:.2f}s)", flush=True)
                    receipt_lock.shared()  # runs that waited for this gate go on
                if gate.get("artifact_environment"):
                    artifacts = [
                        p
                        for p in record["artifacts"]
                        if Path(p).match(gate.get("artifact_export", "*"))
                    ]
                    if len(artifacts) != 1:
                        raise ValueError(f"{name}: expected exactly one exported artifact")
                    self.env[gate["artifact_environment"]] = Path(artifacts[0]).as_posix()
                if hit and gate.get("restore"):
                    # A cached success credits the workspace state the gate left
                    # behind (an installed wheel): a later run of other sources may
                    # have replaced it, so rebuild it from the verified artifacts.
                    log = self.cache / "logs" / f"{name}-restore-{key}.log"
                    print(f"RESTORE {name} (log: {log})", flush=True)
                    code = self.launch(name, gate["restore"], log, self.env | gate.get("env", {}))
                    if code:
                        return code
                    if self.artifacts(key, gate) != record["artifacts"]:
                        raise ValueError(f"{name}: restore modified verified artifacts")
                self.keys[name] = digest(record)
            if contents(self.root) != self.files or any(
                contents(path) != snapshot for path, snapshot in self.repositories.items()
            ):
                raise ValueError("source changed during validation; rerun before pushing")
            if not explain:
                print(f"{label}: PASS", flush=True)
        return 0

    def launch(self, name: str, command: str, log: Path, env: dict) -> int:
        """Run one profile command into its log; report a failure with its class."""
        if command.startswith("molci:"):
            argv = self.internal(command)
        else:
            argv = [bash_executable(), "--noprofile", "--norc", "-euo", "pipefail", "-c", command]
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("w", encoding="utf-8") as stream:
            code = execute_command(argv, self.root, env, stream)
        if not code:
            return 0
        output = log.read_text("utf-8", errors="replace")
        print(output[-8000:], file=sys.stderr)
        kind = "SOURCE/TEST FAILURE"
        if code < 0 or code in (130, 143):
            kind = "CANCELLED"
        elif code == 127:
            kind = "MISSING LOCAL TOOL"
        elif re.search(
            r"Could not resolve host|Connection (?:reset|refused)|timed out", output, re.I
        ):
            kind = "NETWORK/RUNNER FAILURE"
        elif re.search(
            r"failed to (?:resolve|get)|No solution found|lockfile.*needs", output, re.I
        ):
            kind = "DEPENDENCY RESOLUTION FAILURE"
        print(
            f"FAIL    {name}: {kind} (exit {code}); log: {log}\nReproduce: molci run {name}",
            file=sys.stderr,
        )
        return code if code > 0 else 128 - code

    def internal(self, command: str) -> list[str]:
        if command.startswith("molci:atomiverse:"):
            return [
                sys.executable,
                "-m",
                "molcrafts_ci.checks.atomiverse",
                command.removeprefix("molci:atomiverse:"),
            ]
        if command.startswith("molci:rust-python:"):
            return [
                bash_executable(),
                (Path(__file__).parent / "checks/rust_python.sh").as_posix(),
                command.removeprefix("molci:rust-python:"),
            ]
        if command == "molci:workflows":
            return [
                sys.executable,
                str(implementation() / "actions/check-workflows/check_workflows.py"),
                str(self.root),
            ]
        if command == "molci:os-cfg":
            return [
                sys.executable,
                "-c",
                "import sys; from pathlib import Path; "
                "from molcrafts_ci.validation import check_os_cfg; "
                "sys.exit(check_os_cfg(Path(sys.argv[1])))",
                str(self.root),
            ]
        raise ValueError(f"unknown internal gate: {command}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="molci")
    parser.add_argument(
        "command", choices=["doctor", "check", "verify", "run", "explain", "hook", "platform"]
    )
    parser.add_argument("gate", nargs="?")
    parser.add_argument("--root", default=".")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--stage", choices=["pre-commit", "pre-push"], default="pre-push")
    parser.add_argument("--install-hooks", action="store_true")
    parser.add_argument("--snapshot", help=argparse.SUPPRESS)
    parser.add_argument("--completion", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        config = profile(root)
        snapshot = digest(contents(root))
        if args.snapshot and args.snapshot != snapshot:
            raise ValueError(
                "runner source snapshot differs from submitted source; refusing validation"
            )
        if args.snapshot:
            os.environ["MOLCI_ORCHESTRATED"] = "1"
        if args.command == "doctor":
            hook = Path(git(root, "rev-parse", "--git-path", "hooks/pre-push"))
            hook = root / hook
            if args.install_hooks:
                subprocess.run(
                    [
                        "uv",
                        "tool",
                        "run",
                        "--from",
                        "pre-commit==4.5.0",
                        "pre-commit",
                        "install",
                        "--overwrite",
                        "--hook-type",
                        "pre-commit",
                        "--hook-type",
                        "pre-push",
                    ],
                    cwd=root,
                    env=clean_git_env(),
                    check=True,
                )
                original = hook.with_name("pre-push.molci-transport")
                hook.replace(original)
                hook.write_text(
                    "#!/usr/bin/env bash\nset -euo pipefail\n"
                    "# molci: capture all refs before pre-commit consumes stdin.\n"
                    'export MOLCI_PUSH_REFS="$(cat)"\n'
                    'printf "%s\\n" "$MOLCI_PUSH_REFS" | '
                    '"$(dirname "$0")/pre-push.molci-transport" "$@"\n',
                    encoding="utf-8",
                )
                hook.chmod(0o755)
            if not hook.is_file() or "MOLCI_PUSH_REFS" not in hook.read_text("utf-8"):
                raise ValueError(
                    "hooks lack complete push-ref transport; run `molci doctor --install-hooks`"
                )
        if args.command == "hook" and args.stage == "pre-push":
            push_commit(root, os.environ.get("MOLCI_PUSH_REFS", ""))
        runner = Runner(root, config)
        if args.command == "doctor":
            remote = os.environ.get("MOLCRAFTS_HOOK_RUNNER")
            if remote and not shutil.which(remote):
                raise ValueError(f"MISSING RUNNER {remote}: configure MOLCRAFTS_HOOK_RUNNER")
            commit_hook = root / Path(git(root, "rev-parse", "--git-path", "hooks/pre-commit"))
            if not commit_hook.is_file():
                raise ValueError("pre-commit hook is missing; run `molci doctor --install-hooks`")
            for gate in runner.select():
                runner.keys[gate["id"]] = runner.key(gate)
            print(f"Tools: PASS\nHooks: PASS\nPins: {pins(root)}\nCache: {runner.cache}")
            return 0
        stage = "pre-commit" if args.command == "check" else args.stage
        if args.command in ("run", "explain", "platform") and not args.gate:
            raise ValueError(f"{args.command} requires a gate/platform name")
        gates = runner.select(
            stage,
            args.gate if args.command in ("run", "explain") else None,
            args.gate if args.command == "platform" else None,
        )
        remote = os.environ.get("MOLCRAFTS_HOOK_RUNNER")
        if (
            remote
            and not os.environ.get("SLURM_JOB_ID")
            and not args.snapshot
            and args.command not in ("check", "explain")
            and any(g["stage"] == "pre-push" for g in gates)
            and not (args.command == "hook" and args.stage == "pre-commit")
        ):
            if not shutil.which(remote):
                raise ValueError(
                    f"MISSING RUNNER {remote}: install/configure MOLCRAFTS_HOOK_RUNNER"
                )
            completion = runner.cache / "completion" / f"{uuid.uuid4().hex}.json"
            completion.parent.mkdir(parents=True, exist_ok=True)
            code = subprocess.run(
                [
                    remote,
                    "uv",
                    "tool",
                    "run",
                    "--from",
                    f"molcrafts-ci @ git+https://github.com/MolCrafts/molcrafts-ci@{pins(root)['CI_REF']}",
                    "molci",
                    *argv,
                    "--snapshot",
                    snapshot,
                    "--completion",
                    str(completion),
                ],
                cwd=root,
                env=clean_git_env(),
                check=False,
            ).returncode
            if code:
                return code if code > 0 else 128 - code
            if not completion.is_file():
                raise ValueError(
                    "RUNNER FAILURE: submission returned without completed verification; "
                    "runner must wait and preserve exit status/logs"
                )
            completed = json.loads(completion.read_text("utf-8"))
            completion.unlink()
            if completed.get("snapshot") != snapshot or digest(contents(root)) != snapshot:
                raise ValueError("RUNNER FAILURE: source changed or completion snapshot mismatched")
            return 0
        os.environ["MOLCI_ORCHESTRATED"] = "1"
        runner.env["MOLCI_ORCHESTRATED"] = "1"
        previous = signal.getsignal(signal.SIGTERM)

        def cancelled(signum, frame):
            raise KeyboardInterrupt("validation cancelled")

        signal.signal(signal.SIGTERM, cancelled)
        try:
            label = "Native verification"
            if args.command == "check" or (args.command == "hook" and stage == "pre-commit"):
                label = "Commit checks"
            elif args.command in ("run", "platform"):
                label = f"{args.command.title()} verification ({args.gate})"
            code = runner.execute(
                gates,
                full=args.full or bool(os.environ.get("GITHUB_ACTIONS")),
                explain=args.command == "explain",
                label=label,
            )
        finally:
            signal.signal(signal.SIGTERM, previous)
        if code == 0 and args.completion:
            Path(args.completion).write_text(
                dumps_deterministic(
                    {
                        "snapshot": snapshot,
                        "platform": runner.platform,
                    }
                ),
                encoding="utf-8",
            )
        return code
    except KeyboardInterrupt:
        print("MolCrafts CI: CANCELLED; no incomplete gate was cached", file=sys.stderr)
        return 130
    except (ValueError, OSError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        print(f"MolCrafts CI: BLOCKED: {exc}", file=sys.stderr)
        return 2
