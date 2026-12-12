"""Deferred SKILL.md discovery and on-demand loading registry."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.config import SKILLS_DIR


@dataclass
class SkillPack:
    """Parsed metadata and deferred body of an operational SKILL.md pack."""

    name: str
    description: str
    triggers: list[str]
    mutating_tools: list[str]
    path: str
    content: str


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Parse minimal YAML-like frontmatter without external yaml dependencies."""
    if not raw_text.startswith("---"):
        return {}, raw_text

    parts = raw_text.split("---", 2)
    if len(parts) < 3:
        return {}, raw_text

    meta_block = parts[1].strip().splitlines()
    body = parts[2].strip()
    meta: dict[str, Any] = {}
    current_list_key: str | None = None

    for line in meta_block:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- ") and current_list_key:
            meta.setdefault(current_list_key, []).append(stripped[2:].strip())
        elif ":" in stripped:
            key, val = stripped.split(":", 1)
            key = key.strip()
            val = val.strip()
            if val == "":
                meta[key] = []
                current_list_key = key
            else:
                meta[key] = val
                current_list_key = None

    return meta, body


class SkillRegistry:
    """Indexes SKILL.md metadata upfront and defers full body loading until matched."""

    def __init__(self, skills_dir: Path = SKILLS_DIR) -> None:
        self.skills_dir = skills_dir
        self._index: dict[str, SkillPack] = {}
        self.refresh()

    def refresh(self) -> None:
        self._index.clear()
        if not self.skills_dir.exists():
            return
        for skill_md in sorted(self.skills_dir.glob("*/SKILL.md")):
            raw = skill_md.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            name = str(meta.get("name") or skill_md.parent.name)
            self._index[name] = SkillPack(
                name=name,
                description=str(meta.get("description") or ""),
                triggers=[str(t) for t in meta.get("triggers", [])],
                mutating_tools=[str(t) for t in meta.get("mutating_tools", [])],
                path=str(skill_md.relative_to(self.skills_dir.parent)),
                content=body,
            )

    def list_index(self) -> list[dict[str, Any]]:
        """Return lightweight metadata only (context engineering: deferred loading)."""
        return [
            {
                "name": s.name,
                "description": s.description,
                "triggers": s.triggers,
                "mutating_tools": s.mutating_tools,
                "path": s.path,
            }
            for s in self._index.values()
        ]

    def load_matching_skill(self, scenario_key: str) -> SkillPack | None:
        """Load the full SKILL.md instructions only when a trigger matches the incident."""
        for skill in self._index.values():
            if scenario_key in skill.triggers:
                return skill
        return next(iter(self._index.values()), None)
