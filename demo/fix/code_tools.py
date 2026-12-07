"""Tools and system prompt of the code agent. Reference fix: one search call covers every file."""
import re

from strands import tool

import sample_repo

MAX_LINES = 40

SYSTEM_PROMPT = """You find where things are implemented in an in-house C codebase (the MAC layer of a radio base station).
You can search every source file at once with search_code. Call it once and put all the keywords you need into that one call:
the subject of the question written as it would appear in a C identifier (with underscores), and a stem of each verb or noun
the question asks about (for example "expir" finds expire, expires and expiry). A matching comment line above a function
tells what that function does. Keep keywords specific: a result cut at 40 lines is a sign to narrow them.
Do not follow call chains. The matching lines, with the function name in [ ], are enough to answer.
Call search_code again only when the first result has nothing for a part of the question.
Answer in at most 5 short lines, one implementation point per line: `file: symbol - what it does`.
Use the name inside the [ ] of a search result as the symbol. Write plain text without markdown.
Answer only with what you saw in the search results."""

_NAME_BEFORE_PAREN = re.compile(r"(\w+)\s*\(")


def enclosing_symbol(lines: list[str], index: int) -> str:
    """Name of the nearest function definition above lines[index] (the line itself counts), or "-"."""
    for i in range(index, -1, -1):
        text = lines[i]
        if not text or text[0] in " \t#/*}" or "(" not in text or ";" in text:
            continue
        found = _NAME_BEFORE_PAREN.search(text)
        if found:
            return found.group(1)
    return "-"


def search_code(keywords: list[str]) -> str:
    """Search every source file of the in-house C codebase for lines that hold any of the keywords.

    Args:
        keywords: Words or identifiers to look for, case-insensitive. Put all of them into one call.

    Returns:
        One line per match: file:line number: [enclosing function] text.
    """
    wanted = [k.strip().lower() for k in keywords if k.strip()]
    if not wanted:
        return "no match"
    matches = []
    for path in sorted(sample_repo.FILES):
        lines = sample_repo.FILES[path].splitlines()
        for i, text in enumerate(lines):
            if any(k in text.lower() for k in wanted):
                matches.append(f"{path}:{i + 1}: [{enclosing_symbol(lines, i)}] {text.strip()}")
    if not matches:
        return "no match"
    if len(matches) > MAX_LINES:
        extra = len(matches) - (MAX_LINES - 1)
        matches = matches[: MAX_LINES - 1] + [f"... {extra} more matches: use narrower keywords"]
    return "\n".join(matches)


TOOLS = [tool(search_code)]
