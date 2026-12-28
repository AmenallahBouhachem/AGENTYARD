def wrap(text, width):
    """Break a text into lines of at most `width` characters, only between words. Several spaces count as one. A word that is
    longer than a line is cut into pieces of `width` characters. An empty text gives no lines."""
    lines = []
    line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) <= width:
            line += " " + word
            continue
        if line:
            lines.append(line)
        while len(word) > width:
            lines.append(word[:width])
            word = word[width:]
        line = word
    return lines + [line] if line else lines
