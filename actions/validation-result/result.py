"""Fail-closed aggregation for gate test.yml. No checkout of PR code needed."""

from __future__ import annotations

import json
import os
import sys


def check(needs: dict) -> list[str]:
    failures = []
    context = needs.get("context", {})
    outputs = context.get("outputs", {})
    required_native = outputs.get("native")
    if context.get("result") != "success" or outputs.get("validate") != "true":
        failures.append("context must succeed and explicitly require verification")
    if set(needs) != {"context", "platform", "native", "ports"}:
        failures.append("expected exactly context, native, platform and ports jobs")
    # Lanes the plan selected must succeed; a job without lanes must be skipped.
    for job, output in (("platform", "matrix"), ("ports", "ports")):
        wanted = "success" if outputs.get(output) else "skipped"
        if needs.get(job, {}).get("result") != wanted:
            failures.append(f"{job} result must be {wanted}")
    if required_native != "true" and not outputs.get("matrix"):
        failures.append("context selected no Linux verification")
    if required_native not in ("true", "false"):
        failures.append("context did not specify native applicability")
    expected = "success" if required_native == "true" else "skipped"
    if needs.get("native", {}).get("result") != expected:
        failures.append(f"native result must be {expected}")
    return failures


if __name__ == "__main__":
    failures = check(json.loads(os.environ["NEEDS"]))
    for failure in failures:
        print(f"::error::{failure}")
    sys.exit(bool(failures))
