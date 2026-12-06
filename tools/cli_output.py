"""Write CLI diagnostics using the current output stream's encoding."""

import sys


def print_cli_message(message: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None)
    if encoding:
        message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(message)
