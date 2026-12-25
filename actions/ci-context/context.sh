#!/usr/bin/env bash
# The rules behind actions/ci-context, readable on their own and runnable
# outside Actions (tests/test_ci_context.py). Reads CI_OWNER, CI_REPOSITORY,
# CI_EVENT, CI_REF, CI_PR_HEAD, CI_PR_HEAD_REF, CI_PR_HEAD_SHA, CI_REMOTE;
# appends key=value lines to $GITHUB_OUTPUT and echoes them.
set -euo pipefail

for var in CI_OWNER CI_REPOSITORY CI_EVENT CI_REF; do
    [ -n "${!var:-}" ] || { echo "::error::ci-context: $var is empty"; exit 1; }
done

# Upstream: the organization's own repository, not a fork.
upstream=false
[ "$CI_OWNER" = MolCrafts ] && upstream=true

# Integration ref: what gets merged into and released from.
case "$CI_REF" in
    refs/heads/dev | refs/heads/master | refs/tags/*) integration=true ;;
    *) integration=false ;;
esac

# The fast tier is only for a feature-branch push to MolCrafts. A fork proves
# the full tier before its pull request; pull requests, dispatches and
# schedules are deliberate runs.
tier=fast
if [ "$upstream" = false ] || [ "$integration" = true ] || [ "$CI_EVENT" != push ]; then
    tier=full
fi

# The local hooks test on Linux; GitHub tests what they cannot. The last
# pre-push hook leaves a record of a commit that passed, refs/molci/<commit>
# (molcrafts_ci/verified.py). A pull request with that record is not tested
# again; one without it (a fork, Dependabot, a clone without hooks) is.
verified=false
if [ "$CI_EVENT" = pull_request ] && [ -n "${CI_PR_HEAD_SHA:-}" ] && [ -n "${CI_REMOTE:-}" ]; then
    found=$(GIT_TERMINAL_PROMPT=0 git ls-remote "$CI_REMOTE" "refs/molci/$CI_PR_HEAD_SHA" | cut -f1) || found=
    [ "$found" = "$CI_PR_HEAD_SHA" ] && verified=true
fi

# Upstream, a push is tested on master only, there on every platform: what is
# pushed to dev or a feature branch comes through a pull request.
quiet_push=false
if [ "$upstream" = true ] && [ "$CI_EVENT" = push ] && [ "${CI_WORKFLOW:-test}" = test ]; then
    case "$CI_REF" in refs/heads/master | refs/tags/*) ;; *) quiet_push=true ;; esac
fi

# skip-pr skips every job but `context` and `result`: such a push, a pull
# request with a record, one inside a fork (its push ran there), and the
# release pull request (dev or master as head: master tests what it merges).
case "${CI_PR_HEAD_REF:-}" in
    dev | master) head_integration=true ;;
    *) head_integration=false ;;
esac
skip_pr=$quiet_push
[ "$verified" = false ] || skip_pr=true
if [ "$CI_EVENT" = pull_request ] && [ "${CI_PR_HEAD:-}" = "$CI_REPOSITORY" ]; then
    if [ "$upstream" = false ] || [ "$head_integration" = true ]; then
        skip_pr=true
    fi
fi

# Publish: upload to a registry, deploy, cut a GitHub Release. Only a `v*`
# tag pushed to MolCrafts: never a fork's tag, never a branch (not even
# master), never a dispatch -- a dispatch of release.yml is the dry run.
publish=false
if [ "$upstream" = true ] && [ "$CI_EVENT" = push ]; then
    case "$CI_REF" in refs/tags/v*) publish=true ;; esac
fi

# A nightly channel is built from dev, never from a separate nightly branch.
# Scheduled workflows execute on the default branch; the shared context
# workflow resolves dev once and returns its commit to every build job.
nightly=false
source_ref=$CI_REF
if [ "$upstream" = true ] && [ "${CI_WORKFLOW:-}" = nightly ]; then
    case "$CI_EVENT:$CI_REF" in
        schedule:refs/heads/master | workflow_dispatch:refs/heads/master | workflow_dispatch:refs/heads/dev)
            nightly=true
            source_ref=refs/heads/dev
            ;;
    esac
fi

# Stable application/docs deployments are distinct from registry releases.
# Manual deployment still has to select the stable branch.
deploy=false
if [ "$upstream" = true ]; then
    case "$CI_EVENT:$CI_REF" in
        push:refs/heads/master | workflow_dispatch:refs/heads/master | repository_dispatch:refs/heads/master)
            deploy=true
            ;;
    esac
fi

# Project execution intent and native verification requirements.
intent=integration
validate=true
native=true
native_profile=false
if [ -n "${CI_PROFILE:-}" ]; then
    policy=$(uv run --no-project --with pyyaml==6.0.3 python - "$(dirname "$0")/../../profiles" "$CI_PROFILE" <<'PY'
import re, sys, yaml
from pathlib import Path
name = sys.argv[2]
assert re.fullmatch(r"[a-z0-9-]+", name), "invalid CI_PROFILE"
profile = yaml.safe_load((Path(sys.argv[1]) / f"{name}.yml").read_text(encoding="utf-8"))
print("true" if profile.get("platforms") else "false", profile.get("repository", "-"), profile.get("trusted_repository", "-"))
PY
    )
    read -r native_profile canonical_repository trusted_repository <<< "$policy"
fi
if [ "$native_profile" = true ]; then
    upstream=false
    [ "$CI_REPOSITORY" = "$canonical_repository" ] && upstream=true
    publish=false
    deploy=false
    skip_pr=false
    tier=full
    native=false
    if [ "$upstream" = false ]; then
        intent=fork-development
        validate=false
        nightly=false
    else
        case "$CI_EVENT:$CI_REF" in
            pull_request:*) intent=pull-request ;;
            push:refs/tags/v*) intent=release; publish=true ;;
            schedule:*) intent=nightly ;;
            workflow_dispatch:*) intent=integration ;;
            push:refs/heads/master) intent=integration ;;
            *) intent=fork-development; validate=false ;;
        esac
        # Untrusted PRs receive independent native validation. The configured
        # maintainer development path still receives every platform lane.
        [ "$CI_EVENT" != pull_request ] || native=true
        [ "$CI_REF" != refs/heads/master ] || native=true
        [ "$CI_EVENT" != workflow_dispatch ] || native=true
        if [ "$CI_EVENT" = pull_request ] &&
           [ "${CI_PR_HEAD:-}" = "$trusted_repository" ] &&
           [ "${CI_PR_HEAD_REF:-}" = dev ] &&
           [ "${CI_PR_BASE_REF:-}" = dev ] &&
           [ "${CI_PR_AUTHOR:-}" = "${trusted_repository%%/*}" ]; then
            native=false
        fi
        [ "$verified" = false ] || validate=false
    fi
fi

{
    echo "tier=$tier"
    echo "upstream=$upstream"
    echo "integration=$integration"
    echo "skip-pr=$skip_pr"
    echo "verified=$verified"
    echo "publish=$publish"
    echo "nightly=$nightly"
    echo "source-ref=$source_ref"
    echo "deploy=$deploy"
    echo "intent=$intent"
    echo "validate=$validate"
    echo "native=$native"
    echo "native-profile=$native_profile"
} | tee -a "${GITHUB_OUTPUT:-/dev/null}"
