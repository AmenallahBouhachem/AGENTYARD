def split_line(line):
    """The fields of one CSV line, without the line break."""
    fields, field, quoted, at = [], "", False, 0
    line = line.rstrip("\r\n")
    while at < len(line):
        char = line[at]
        if quoted and line[at : at + 2] == '""':
            field += '"'
            at += 1
        elif char == '"':
            quoted = not quoted
        elif char == "," and not quoted:
            fields.append(field)
            field = ""
        else:
            field += char
        at += 1
    return [*fields, field]
