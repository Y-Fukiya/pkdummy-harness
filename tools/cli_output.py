"""Write CLI diagnostics without losing path characters on the current stream."""

import sys
from typing import TextIO


def print_cli_message(message: str, *, file: TextIO | None = None) -> None:
    stream = sys.stdout if file is None else file
    encoding = getattr(stream, "encoding", None)
    if encoding and message.encode(encoding, "backslashreplace").decode(encoding) != message:
        # Some codecs can encode a character but decode its bytes as a different
        # character (e.g. U+301C in CP932). Escape those characters as well.
        message = "".join(
            char if char.encode(encoding, "backslashreplace").decode(encoding) == char
            else ascii(char)[1:-1]
            for char in message
        )
    print(message, file=stream)
