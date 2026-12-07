"""The synthetic C codebase the code agent searches: its files, its call chain and the expected answer."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "sample_repo"
FILES: dict[str, str] = {
    p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in sorted(ROOT.rglob("*")) if p.is_file()
}
ENTRY = "mac/dl_harq_entity.c"
EXPECTED_POINTS: list[tuple[str, str]] = [
    ("mac/retx_queue.c", "harq_rtx_timer_start"),  # timer start
    ("mac/ack_tracker.c", "harq_rtx_timer_stop"),  # timer stop
    ("mac/rtx_expiry.c", "on_harq_rtx_timer_expiry"),  # expiry handler
    ("config/harq_params.h", "HARQ_RTX_TIMER_SLOTS"),  # duration setting
]

_PROJECT_INCLUDE = re.compile(r'#include "([^"]+)"')


def next_file(path: str) -> str | None:
    """The one project file this file's call continues in: the .c of its include, else the header itself."""
    found = _PROJECT_INCLUDE.findall(FILES[path])
    if not found:
        return None
    header = found[0]
    source = header.removesuffix(".h") + ".c"
    if source in FILES:
        return source
    return header if header in FILES else None


def chain() -> list[str]:
    """ENTRY, next_file(ENTRY), ... until None."""
    files = [ENTRY]
    while (nxt := next_file(files[-1])) is not None and nxt not in files:
        files.append(nxt)
    return files
