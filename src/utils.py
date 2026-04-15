from __future__ import annotations
import os, re, shutil
from dataclasses import dataclass
from typing import Optional, Tuple

ACTION_RE = re.compile(r"^(?P<action>[A-Za-z0-9]+)(?:[_-](?P<tool>[A-Za-z0-9]+))?(?:[_-](?P<hands>(?:1hand|2hands|1h|2h|onehand|twohands)))?(?:[_-].*)?\.(?P<ext>\w+)$")

HANDS_MAP = {
    '1hand': 1, '2hands': 2, '1h': 1, '2h': 2, 'onehand': 1, 'twohands': 2,
}

@dataclass
class ClipMeta:
    path: str
    action: Optional[str] = None
    tool: Optional[str] = None
    hands: Optional[int] = None
    source_meta: str = "filename"  # or "csv"

    def key(self):
        return (self.action or "").lower(), (self.tool or "").lower(), int(self.hands or 0)


def parse_from_filename(filename: str) -> ClipMeta:
    m = ACTION_RE.match(os.path.basename(filename))
    if not m:
        return ClipMeta(path=filename)
    action = (m.group('action') or '').lower()
    tool = (m.group('tool') or '').lower() or None
    hands_raw = (m.group('hands') or '').lower()
    hands = HANDS_MAP.get(hands_raw)
    return ClipMeta(path=filename, action=action, tool=tool, hands=hands, source_meta="filename")


def has_ffmpeg() -> bool:
    ffmpeg_path = os.path.join(os.path.dirname(__file__), "ffmpeg.exe")
    return os.path.isfile(ffmpeg_path)


def parse_size(size_str: str) -> Tuple[int, int]:
    w, h = size_str.lower().split('x')
    return int(w), int(h)
