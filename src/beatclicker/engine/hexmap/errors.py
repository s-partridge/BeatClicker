"""
Errors raised while loading hex map files.

Classes:
    HexMapError: Raised when a hex map file is invalid
"""


class HexMapError(Exception):
    """
    Raised when a hex map file is invalid.

    The message names the problem. When the problem concerns a particular line
    of the file, its line number is included in the message and available as
    line.

    Instance Variables
    ==================

    :ivar reason: Description of the problem, without the line number
    :vartype reason: str
    :ivar line: 1-based line number of the problem, or None if it does not
                concern a particular line
    :vartype line: int or None
    """

    def __init__(self, reason: str, line: int | None = None) -> None:
        """
        Initialize the error.

        :param reason: Description of the problem
        :type reason: str
        :param line: 1-based line number of the problem, if it concerns a
                     particular line. Defaults to None.
        :type line: int or None
        """
        message = reason if line is None else f"Line {line}: {reason}"
        super().__init__(message)
        self.reason: str = reason
        self.line: int | None = line
