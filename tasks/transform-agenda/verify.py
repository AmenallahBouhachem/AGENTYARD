from checking import read

WANTED = [('20270104T090000', '20270104T103000', 'Budget meeting', 'Room 2'), ('20270104T140000', '20270104T143000', 'Call the bank', None), ('20270105', '20270106', 'Inventory', None), ('20270105T181500', '20270105T190000', 'Yoga; bring a mat, water', 'Studio, Rue 7'), ('20270107T233000', '20270108T003000', 'Server update', None)]
lines = [line.rstrip("\r") for line in read("agenda.ics").replace("\r\n ", "").replace("\n ", "").split("\n")]
lines = [line for line in lines if line]
assert lines[0] == "BEGIN:VCALENDAR" and lines[-1] == "END:VCALENDAR", "the file does not start or end as it should"
assert "VERSION:2.0" in lines and any(line.startswith("PRODID:") for line in lines), "VERSION or PRODID is missing"
events, event = [], None
for line in lines:
    if line == "BEGIN:VEVENT":
        event = {}
    elif line == "END:VEVENT":
        events.append(event)
        event = None
    elif event is not None:
        name, _, value = line.partition(":")
        event[name] = value
assert len(events) == len(WANTED), f"{len(events)} events instead of {len(WANTED)}"
assert len({event.get("UID") for event in events}) == len(events) and all(event.get("UID") for event in events), "the UIDs are not different"
for event, (start, end, summary, place) in zip(events, WANTED):
    kind = ";VALUE=DATE" if len(start) == 8 else ""
    assert event.get("DTSTART" + kind) == start and event.get("DTEND" + kind) == end, f"{summary}: the times are wrong: {event}"
    escaped = [text and text.replace(";", "\\;").replace(",", "\\,") for text in (summary, place)]
    assert event.get("SUMMARY") == escaped[0], f"SUMMARY is {event.get('SUMMARY')!r}"
    assert event.get("LOCATION") == escaped[1], f"{summary}: LOCATION is {event.get('LOCATION')!r}"
    assert event.get("DTSTAMP"), f"{summary}: DTSTAMP is missing"
