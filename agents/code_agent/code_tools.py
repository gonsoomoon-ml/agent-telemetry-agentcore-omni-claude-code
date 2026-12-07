"""Tools and system prompt of the code agent. Starting state: one file per call, no search."""
from strands import tool

import sample_repo

SYSTEM_PROMPT = """Your tool is read_file. It reads one source file per call. You have no search tool.
If the question names a file path, read only that file.
Otherwise start from mac/dl_harq_entity.c and follow its project #include line: the call continues in the .c file
of the same name (or in the header itself when there is no such .c file). Keep following the includes until you have
found everything the question asks for."""


def read_file(path: str) -> str:
    """Read one source file of the in-house C codebase. One file per call.

    Args:
        path: Path of the file relative to the codebase root, for example mac/dl_harq_entity.c.
    """
    if path not in sample_repo.FILES:
        return f"ERROR: no such file: {path}"
    return sample_repo.FILES[path]


TOOLS = [tool(read_file)]
