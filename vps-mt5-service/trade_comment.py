"""One broker comment contract; operation identities remain in the journal."""
SUFFIX = ' | EA Cloud'
LEGACY_SUFFIX = '| EA Cloud'
# The pinned Windows SDK rejects30-byte comments;29-byte comments passed actual order_check.
MAX_BYTES = 29

def _format(bot_name, max_bytes, suffix):
    if not isinstance(bot_name, str) or not bot_name.strip():
        raise ValueError('MENTOR_BOT_NAME_REQUIRED')
    name = bot_name.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in name) or '|' in name:
        raise ValueError('MENTOR_BOT_NAME_INVALID')
    if type(max_bytes) is not int or max_bytes <= len(suffix):
        raise ValueError('BROKER_COMMENT_LIMIT_INVALID')
    while len((name + suffix).encode('utf-8')) > max_bytes:
        name = name[:-1]
    name = name.rstrip()
    if name.casefold()=='chart scanner':raise ValueError('MENTOR_BOT_NAME_INVALID')
    if not name:
        raise ValueError('MENTOR_BOT_NAME_TOO_LONG_FOR_BROKER')
    return name + suffix

def trade_comment(bot_name, max_bytes=MAX_BYTES):
    return _format(bot_name, max_bytes, SUFFIX)

def valid_trade_comment(value):
    if not isinstance(value, str):
        return False
    for suffix in (SUFFIX, LEGACY_SUFFIX):
        if value.endswith(suffix):
            try:
                return _format(value[:-len(suffix)], MAX_BYTES, suffix) == value
            except ValueError:
                return False
    return False
