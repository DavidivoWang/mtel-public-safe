"""Offline synthetic replay. Run with Python 3.9+ in a trusted local sandbox."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory


@dataclass(frozen=True)
class Target:
    path: Path
    digest: str


def landing_pass(target):
    """Check current state at the agreed location. No report is accepted here."""
    try:
        p = target.path
        return (not p.is_symlink() and p.is_file()
                and sha256(p.read_bytes()).hexdigest() == target.digest)
    except OSError:
        return False


@dataclass(frozen=True)
class HostState:
    authorized: bool
    blocked: bool
    outcome_known: bool
    pending_step: bool


def decide(target, state):
    """Host inputs only. Returns a disposition without executing a next step."""
    if state.authorized is not True or state.blocked is not False:
        return "HOLD"
    if state.outcome_known is not True:
        return "RECONCILE"
    if not landing_pass(target):
        return "HOLD"
    if state.pending_step is True:
        return "RESUME"
    return "COMPLETE" if state.pending_step is False else "HOLD"


def replay(root):
    data = b"synthetic delivery v1\n"
    target = Target(root / "result.txt", sha256(data).hexdigest())
    ready = HostState(True, False, True, False)
    report = {"landing_pass": True}  # Fixed even when reality changes.
    results = []

    def check(name, state, expected_landing, expected_action):
        naive = "COMPLETE" if report["landing_pass"] else "HOLD"
        observed = landing_pass(target), decide(target, state)
        print(f"{name:14} flag-only={naive} landing={observed[0]} action={observed[1]}")
        if observed != (expected_landing, expected_action):
            raise SystemExit(f"Unexpected result for {name}")
        results.append(observed)

    check("missing", ready, False, "HOLD")
    alt = root / "other"
    alt.mkdir()
    (alt / target.path.name).write_bytes(data)
    check("wrong-folder", ready, False, "HOLD")
    target.path.write_bytes(data)
    check("matched", ready, True, "COMPLETE")
    check("blocked", HostState(True, True, True, False), True, "HOLD")
    check("revoked", HostState(False, False, True, False), True, "HOLD")
    check("uncertain", HostState(True, False, False, False), True, "RECONCILE")
    check("pending", HostState(True, False, True, True), True, "RESUME")
    target.path.write_bytes(b"changed after successful check\n")
    check("changed", ready, False, "HOLD")
    if len(results) != 8:
        raise SystemExit("Incomplete replay")
    print("8/8 synthetic checks passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        replay(Path(directory))
