"""Hide AWS account numbers in anything the scripts print."""
import re

_ACCOUNT = re.compile(r"(?<!\d)\d{12}(?!\d)|(?<!\d)\d{4}-\d{4}-\d{4}(?!\d)")


def mask(text: object) -> str:
    return _ACCOUNT.sub("<ACCOUNT>", str(text))


def say(text: object) -> None:
    print(mask(text), flush=True)
