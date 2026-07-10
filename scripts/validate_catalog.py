#!/usr/bin/env python3
"""Validate Ray Skills Hub catalog, README rows, and skill frontmatter."""

from __future__ import annotations

from datetime import date
import re
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "CATALOG.yaml"
README = ROOT / "README.md"
NAME_RE = re.compile(r"^[a-z0-9-]+$")
HUB_VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
README_ROW_RE = re.compile(r"^\| `[^`]+` \| (?:team|personal|third_party) \|.*$", re.MULTILINE)
SOURCES = {"team", "personal", "third_party"}
MATURITIES = {"stable", "beta", "experimental"}
MOVING_REFS = {"head", "latest", "main", "master", "trunk"}


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def load_yaml(path: Path) -> object:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        fail(f"Cannot read valid YAML from {path}: {exc}")


def parse_iso_date(value: object, field: str) -> None:
    if not isinstance(value, str):
        fail(f"{field} must be a YYYY-MM-DD string")
    try:
        date.fromisoformat(value)
    except ValueError:
        fail(f"{field} must use YYYY-MM-DD: {value!r}")


def read_frontmatter(skill_dir: Path) -> dict:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        fail(f"{skill_dir} is missing SKILL.md")
    match = FRONTMATTER_RE.match(skill_md.read_text(encoding="utf-8"))
    if not match:
        fail(f"{skill_md} is missing YAML frontmatter")
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        fail(f"{skill_md} has invalid frontmatter: {exc}")
    if not isinstance(data, dict):
        fail(f"{skill_md} frontmatter must be a YAML object")
    return data


def require_text(entry: dict, field: str, skill_id: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        fail(f"{skill_id} has invalid {field}")
    return value


def validate_hub(catalog: dict) -> None:
    hub = catalog.get("hub")
    if not isinstance(hub, dict):
        fail("CATALOG.yaml must contain hub metadata")
    if hub.get("name") != "ray-skills-hub":
        fail("hub.name must be ray-skills-hub")
    version = hub.get("version")
    if not isinstance(version, str) or not HUB_VERSION_RE.fullmatch(version):
        fail(f"Invalid hub.version: {version!r}")
    parse_iso_date(hub.get("updated"), "hub.updated")


def validate_source_path(skill_id: str, source: object, path: str) -> None:
    if source not in SOURCES:
        fail(f"{skill_id} has invalid source: {source!r}")
    if source in {"team", "personal"}:
        expected = f"skills/{source}/{skill_id}"
        if path != expected:
            fail(f"{skill_id} path must be {expected}, got {path}")
    elif not path.startswith("third_party/"):
        fail(f"{skill_id} third-party path must be under third_party/")


def validate_upstream(entry: dict, skill_id: str, source: str) -> None:
    upstream = entry.get("upstream")
    if upstream is None:
        if source == "third_party":
            fail(f"{skill_id} third-party entry requires pinned upstream metadata")
        return
    if not isinstance(upstream, dict):
        fail(f"{skill_id} upstream must be null or an object")
    repo = upstream.get("repo")
    ref = upstream.get("ref")
    if not isinstance(repo, str) or not repo.startswith("https://"):
        fail(f"{skill_id} upstream.repo must be an HTTPS URL")
    if not isinstance(ref, str) or not ref.strip():
        fail(f"{skill_id} upstream.ref must be pinned")
    if ref.lower() in MOVING_REFS:
        fail(f"{skill_id} upstream.ref cannot be a moving branch: {ref}")


def validate_entry_metadata(entry: dict, skill_id: str) -> None:
    require_text(entry, "owner", skill_id)
    require_text(entry, "version", skill_id)
    license_name = require_text(entry, "license", skill_id)
    maturity = entry.get("maturity")
    if maturity not in MATURITIES:
        fail(f"{skill_id} has invalid maturity: {maturity!r}")
    if not isinstance(entry.get("recommended"), bool):
        fail(f"{skill_id} recommended must be true or false")
    tags = entry.get("tags")
    if not isinstance(tags, list) or not tags or not all(isinstance(tag, str) and tag for tag in tags):
        fail(f"{skill_id} tags must be a non-empty string list")
    if len(tags) != len(set(tags)):
        fail(f"{skill_id} has duplicate tags")
    parse_iso_date(entry.get("last_reviewed"), f"{skill_id}.last_reviewed")
    if entry.get("source") == "third_party" and license_name in {"private", "unknown"}:
        fail(f"{skill_id} third-party entry requires a known license")


def expected_readme_row(entry: dict) -> str:
    recommended = "yes" if entry["recommended"] else "no"
    return (
        f"| `{entry['id']}` | {entry['source']} | `{entry['version']}` | "
        f"{entry['maturity']} | {recommended} | `{entry['path']}` |"
    )


def validate_readme_rows(skills: list[dict], readme: str) -> None:
    expected = {expected_readme_row(entry) for entry in skills}
    actual = set(README_ROW_RE.findall(readme))
    if expected != actual:
        missing = sorted(expected - actual)
        stale = sorted(actual - expected)
        fail(f"README skill rows mismatch; missing={missing}, stale={stale}")


def validate_entry(entry: object, readme: str, seen_ids: set[str], seen_paths: set[str]) -> str:
    if not isinstance(entry, dict):
        fail("Each catalog skill entry must be a YAML object")
    skill_id = entry.get("id")
    if not isinstance(skill_id, str) or not NAME_RE.fullmatch(skill_id):
        fail(f"Invalid skill id: {skill_id!r}")
    path = require_text(entry, "path", skill_id)
    path_parts = Path(path)
    if path_parts.is_absolute() or ".." in path_parts.parts:
        fail(f"{skill_id} has unsafe path: {path}")
    if skill_id in seen_ids or path in seen_paths:
        fail(f"Duplicate catalog id or path: {skill_id} / {path}")
    seen_ids.add(skill_id)
    seen_paths.add(path)
    source = entry.get("source")
    validate_source_path(skill_id, source, path)
    validate_entry_metadata(entry, skill_id)
    validate_upstream(entry, skill_id, source)
    frontmatter = read_frontmatter(ROOT / path)
    if frontmatter.get("name") != skill_id:
        fail(f"{skill_id} name mismatch with SKILL.md")
    if source in {"team", "personal"} and set(frontmatter) != {"name", "description"}:
        fail(f"{skill_id} hub-owned frontmatter may contain only name and description")
    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        fail(f"{skill_id} has an invalid frontmatter description")
    if expected_readme_row(entry) not in readme:
        fail(f"{skill_id} README table row is missing or stale")
    return path


def discover_skill_paths() -> set[str]:
    files = list((ROOT / "skills" / "team").glob("*/SKILL.md"))
    files += list((ROOT / "skills" / "personal").glob("*/SKILL.md"))
    files += list((ROOT / "third_party").rglob("SKILL.md"))
    return {skill_md.parent.relative_to(ROOT).as_posix() for skill_md in files}


def main() -> int:
    catalog = load_yaml(CATALOG)
    if not isinstance(catalog, dict):
        fail("CATALOG.yaml must be a YAML object")
    validate_hub(catalog)
    skills = catalog.get("skills")
    if not isinstance(skills, list) or not skills:
        fail("CATALOG.yaml must contain a non-empty skills list")
    readme = README.read_text(encoding="utf-8")
    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    catalog_paths = {validate_entry(entry, readme, seen_ids, seen_paths) for entry in skills}
    validate_readme_rows(skills, readme)
    discovered = discover_skill_paths()
    if catalog_paths != discovered:
        missing = sorted(discovered - catalog_paths)
        stale = sorted(catalog_paths - discovered)
        fail(f"Catalog coverage mismatch; unlisted={missing}, missing={stale}")
    print(f"Validated {len(skills)} cataloged skills and README rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
