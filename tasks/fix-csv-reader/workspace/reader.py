def split_line(line):
    """The fields of one CSV line, without the line break."""
    fields = []
    for field in line.strip().split(","):
        fields.append(field.strip('"'))
    return fields
