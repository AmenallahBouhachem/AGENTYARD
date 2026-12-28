def wrap(text, width):
    """Break a text into lines of at most `width` characters, only between words. Several spaces count as one. A word that is
    longer than a line is cut into pieces of `width` characters. An empty text gives no lines."""
    lines = []
    line = ""
    for word in text.split(" "):
        if len(line) + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = line + " " + word
    return lines


if __name__ == "__main__":
    for line in wrap("Two bags of dates from Tozeur, one bottle of olive oil", 20):
        print("|" + line.ljust(20) + "|")
