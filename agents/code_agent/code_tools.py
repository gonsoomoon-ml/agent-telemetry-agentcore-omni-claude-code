"""Tools and system prompt of the code agent. Starting state: one file per call, no search."""
from strands import tool

import sample_repo

SYSTEM_PROMPT = """You find where things are implemented in an in-house C codebase (the MAC layer of a radio base station).
You can read one source file per call with read_file. You have no search tool.
If the question names a file path, read only that file.
Otherwise start from mac/dl_harq_entity.c and follow its project #include line: the call continues in the .c file
of the same name (or in the header itself when there is no such .c file). Keep following the includes until you have
found everything the question asks for.
Answer in at most 5 short lines, one implementation point per line: `file: symbol - what it does`.
Answer only with what you saw in the files you read."""


def read_file(path: str) -> str:
    """Read one source file of the in-house C codebase. One file per call.

    Args:
        path: Path of the file relative to the codebase root, for example mac/dl_harq_entity.c.
    """
    if path not in sample_repo.FILES:
        return f"ERROR: no such file: {path}"
    return sample_repo.FILES[path]


TOOLS = [tool(read_file)]
