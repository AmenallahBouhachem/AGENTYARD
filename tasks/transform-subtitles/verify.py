import re

from checking import ORIGINAL, read


def cues(text):
    blocks = [block.split("\n", 2) for block in re.split(r"\n\s*\n", text.replace("\r", "").strip()) if block.strip()]
    return [(number.strip(), *[re.sub(r"\s", "", t) for t in times.split("-->")], words.strip()) for number, times, words in blocks]


def ms(time):
    hours, minutes, rest = time.split(":")
    seconds, thousandths = rest.split(",")
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(thousandths)


wanted = []
for _, start, end, words in cues((ORIGINAL / "film.srt").read_text()):
    if ms(end) > 7250:
        wanted.append((str(len(wanted) + 1), max(0, ms(start) - 7250), ms(end) - 7250, words))
given = [(number, ms(start), ms(end), words) for number, start, end, words in cues(read("fixed.srt"))]
assert len(given) == len(wanted), f"{len(given)} subtitles instead of {len(wanted)}"
for one, right in zip(given, wanted):
    assert one == right, f"{one} should be {right}"
