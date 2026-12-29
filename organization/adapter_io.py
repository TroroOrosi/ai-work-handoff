"""Keep result bytes separate from diagnostic text at subprocess boundaries."""


class ReplyError(ValueError):
    """A result transport error with a safe, user-facing message."""


def read_reply(data):
    if not data:
        raise ReplyError("担当の標準出力が空です。")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReplyError("担当の標準出力をUTF-8で読み取れません。本文を保存していません。") from None


def diagnostic(data):
    if not data:
        return ""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # This conversion is for local error reports only, never for a draft.
        return "[CP932として表示] " + data.decode("cp932", errors="replace")
