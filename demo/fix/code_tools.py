"""Tools and system prompt of the code agent. Reference fix: one search call covers every file."""
import re

from strands import tool

import sample_repo

MAX_LINES = 40

SYSTEM_PROMPT = """Your tool is search_code. One call searches every source file and returns the matching lines, the most relevant first, each with its file, its line number and the function it is in.
Put every keyword you need into one call. Keywords are identifier fragments written with the naming above, not sentences.
The lines you get back are enough to answer: do not look for callers and do not follow call chains.
Call search_code again only when a part of the question has no matching line."""

_NAME_BEFORE_PAREN = re.compile(r"(\w+)\s*\(")
_DEFINE_NAME = re.compile(r"#\s*define\s+(\w+)")


def _definition_name(text: str) -> str | None:
    """The function name when text is a function definition line (starts in column 0, has "(" and no ";")."""
    if not text or text[0] in " \t#/*}" or "(" not in text or ";" in text:
        return None
    found = _NAME_BEFORE_PAREN.search(text)
    return found.group(1) if found else None


def enclosing_symbol(lines: list[str], index: int) -> str:
    """Name of the nearest function definition above lines[index] (the line itself counts), or "-"."""
    for i in range(index, -1, -1):
        name = _definition_name(lines[i])
        if name:
            return name
    return "-"


def _defines_a_keyword(text: str, wanted: list[str]) -> bool:
    name = _definition_name(text)
    if name is None:
        found = _DEFINE_NAME.match(text)
        name = found.group(1) if found else None
    return name is not None and any(k in name.lower() for k in wanted)


def search_code(keywords: list[str]) -> str:
    """Search every source file of the in-house C codebase for lines that hold any of the keywords.

    Lines that hold more of the keywords come first, then definition lines (a function definition or a #define
    whose name holds a keyword), then file and line order.

    Args:
        keywords: Identifier fragments to look for, case-insensitive. Put all of them into one call.

    Returns:
        One line per match: file:line number: [enclosing function] text.
    """
    wanted = sorted({k.strip().lower() for k in keywords if k.strip()})
    if not wanted:
        return "no match"
    found = []
    for path in sorted(sample_repo.FILES):
        lines = sample_repo.FILES[path].splitlines()
        for i, text in enumerate(lines):
            low = text.lower()
            hits = sum(1 for k in wanted if k in low)
            if hits:
                is_definition = _defines_a_keyword(text, wanted)
                found.append((-hits, not is_definition, path, i,
                              f"{path}:{i + 1}: [{enclosing_symbol(lines, i)}] {text.strip()}"))
    if not found:
        return "no match"
    matches = [entry[-1] for entry in sorted(found)]
    if len(matches) > MAX_LINES:
        extra = len(matches) - (MAX_LINES - 1)
        matches = matches[: MAX_LINES - 1] + [f"... {extra} more matches: use narrower keywords"]
    return "\n".join(matches)


TOOLS = [tool(search_code)]
