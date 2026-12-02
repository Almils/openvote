"""OpenVote: nonpartisan archive and integrity checks for Nigerian election result sheets."""

__version__ = "0.1.0"


class IntegrityError(Exception):
    """Raised when stored data does not match its recorded hash or chain."""
