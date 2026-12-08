import unicodedata


class MessageValidationError(ValueError):
    def __init__(self, code: str) -> None:
        if code not in {"EMPTY_MESSAGE", "MESSAGE_TOO_LONG", "INVALID_CHARACTERS"}:
            raise ValueError("Unsupported message validation code.")
        self.code = code
        super().__init__(code)


def validate_message(raw: str, max_length: int) -> str:
    normalized = unicodedata.normalize("NFKC", raw).strip()
    if not normalized:
        raise MessageValidationError("EMPTY_MESSAGE")
    if len(normalized) > max_length:
        raise MessageValidationError("MESSAGE_TOO_LONG")
    if any(
        (unicodedata.category(char) == "Cc" and char not in "\n\t")
        or unicodedata.category(char) == "Cf"
        for char in normalized
    ):
        raise MessageValidationError("INVALID_CHARACTERS")
    return normalized
