def overlaps(start, end, other_start, other_end):
    return other_start <= start <= other_end or other_start <= end <= other_end
