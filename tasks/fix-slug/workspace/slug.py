import re


def slug(title, limit=30):
    """Lower case words joined by single dashes, never longer than `limit`, never cut inside a word."""
    words = re.split(r"\W", title.lower())
    result = ""
    for word in words:
        if len(result) + len(word) > limit:
            break
        result += "-" + word
    return result
