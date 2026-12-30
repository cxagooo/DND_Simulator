"""Host-selected performance notes. Never read table-provided paths or hidden world data."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "vesper-voice"
CAST = ROOT / "modules" / "voices"


def cast_source(origin):
    if not isinstance(origin, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", origin):
        return None
    path = CAST / f"{origin}.json"
    return path if path.is_file() and not path.is_symlink() else None


def role_notes(origin, room, here):
    """Only public, speakable knowledge about currently visible cast members."""
    eligible = [obj["id"] for obj in here if obj.get("kind") == "npc"]
    path = cast_source(origin)
    if not eligible or not path:
        return {}
    notes = json.loads(path.read_text(encoding="utf8")).get(room, {})
    return {k: notes[k] for k in eligible if isinstance(notes.get(k), str)}


# Keep experimental prompts out of automatic skill discovery.
VOICES = {
    "default": SKILL/"SKILL.md",
    "continuity": SKILL/"references"/"continuity.md",
    "ensemble": SKILL/"references"/"ensemble.md",
    "intent": SKILL/"references"/"intent.md",
    "classic": None,
}


def style_text(name="default"):
    path = VOICES[name]
    if path is None:
        return ""
    text = path.read_text(encoding="utf8")
    if text.startswith("---\n"):
        _, delimiter, text = text[4:].partition("\n---\n")
        if not delimiter:
            raise ValueError("主持 Skill 缺少完整的文件头")
    if not text.strip():
        raise ValueError("主持 Skill 为空")
    return text.strip()
