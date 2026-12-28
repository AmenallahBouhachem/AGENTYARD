import re


def slug(title, limit=30):
    """Lower case words joined by single dashes, never longer than `limit`, never cut inside a word."""
    result = ""
    for word in re.findall(r"\w+", title.lower()):
        longer = f"{result}-{word}" if result else word
        if len(longer) > limit:
            break
        result = longer
    return result
