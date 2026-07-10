# Ray Skills Hub Agent Guide

## Purpose

Maintain this repository as a small, reviewable registry of Ray's collected skills for Claude Code and Codex. `CATALOG.yaml` is the canonical registry; `README.md` mirrors it for people, and the Astro site reads it at build time.

## Repository Rules

- Store hub-owned skills under `skills/team/<name>` or `skills/personal/<name>`.
- Keep third-party imports isolated under `third_party/<publisher>/<folder>` with a pinned upstream ref and known license.
- Keep only the latest accepted skill version in the tree. Use Git history for older versions.
- Require `SKILL.md`; keep optional resource folders only when they contain files used by the skill.
- For team and personal skills, keep the folder name, catalog id, and frontmatter `name` identical.
- Update only the target catalog entry and README row in a normal skill PR. Do not change hub-level `version` or `updated` outside a release or repository-maintenance PR.
- Do not edit imported third-party files unless the catalog and provenance record clearly mark the forked changes.
- Do not commit generated site output, dependency folders, temporary assets, or draft skill copies.

## Pull Requests and Conflicts

- Use a branch and PR; do not push normal maintenance directly to `main`.
- Inspect mergeability, checks, changed files, provenance, and `maintainerCanModify` before changing a PR branch.
- When several PRs touch shared metadata, choose a landing order and finish one before refreshing the next.
- Resolve conflicts semantically: preserve current-base changes outside the PR's target skill, preserve the PR's intended skill changes, and discard stale hub-level metadata from ordinary skill PRs.
- Merge the base into the PR head by default. Do not rebase, force-push, merge, or push remotely without the user's authorization.
- For fork PRs, push only when maintainers may modify the branch; otherwise ask the author to update it or create a maintainer-owned replacement.

## Validation

Run these checks for catalog or skill changes:

```bash
python3 scripts/validate_catalog.py
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" <changed-skill-dir>
npm run build
```

Also search for unresolved conflict markers before completion:

```bash
rg -n '^<{7} |^={7}$|^>{7} ' . -g '!package-lock.json'
```

Do not claim completion if a required check could not run; report the missing dependency or failure.
