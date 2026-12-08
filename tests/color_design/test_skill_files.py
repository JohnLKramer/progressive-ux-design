import re
from pathlib import Path

import palette as pl

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "color-design"
RULES = (SKILL_DIR / "color-rules.md").read_text()


def _all_text():
    return {p.name: p.read_text() for p in SKILL_DIR.glob("*.md")}


def test_every_cited_rule_id_exists():
    defined = set(re.findall(r"^\| (C[AX]\d+) \|", RULES, re.M))
    assert {f"CA{i}" for i in range(1, 12)} | {f"CX{i}" for i in range(1, 6)} == defined
    for name, text in _all_text().items():
        for rid in re.findall(r"\b(C[AX]\d+)\b", text):
            assert rid in defined, f"{name} cites {rid}"


def test_router_files_exist():
    skill = (SKILL_DIR / "SKILL.md").read_text()
    for f in re.findall(r"`([\w-]+\.md)`", skill):
        assert (SKILL_DIR / f).is_file(), f


def test_palette_format_lists_every_role():
    fmt = (SKILL_DIR / "palette-format.md").read_text()
    for role in pl.REQUIRED_ROLES + pl.OPTIONAL_ROLES:
        assert f"`{role}`" in fmt, role


def test_facts_named_in_rules_are_produced_by_check():
    produced = {"accent_hue_count", "status_hue_collisions", "vibrating_pairs", "secondary_outshines_primary",
                "same_lightness_hue_clash", "neutral_hue_offset_from_main"}
    for fact in produced:
        assert fact in RULES or fact in (SKILL_DIR / "propose.md").read_text(), fact
    src = (SKILL_DIR / "scripts" / "palette.py").read_text()
    for fact in produced:
        assert f'"{fact}"' in src, fact

