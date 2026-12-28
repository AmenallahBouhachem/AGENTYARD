from checking import read

WANTED = ['1 Opening the shop', '1.1 Unlock the door', '1.2 Lights', '1.2.1 Front', '1.2.2 Back', '1.3 Till', '1.3.1 Count the money', '1.3.2 Start the program', '1.3.2.1 Password', '2 Lunch', '3 Closing', '3.1 Till', '3.2 Lights off']
given = [line.rstrip() for line in read("numbered.txt").splitlines() if line.strip()]
for one, right in zip(given, WANTED):
    assert one == right, f"{one!r} should be {right!r}"
assert len(given) == len(WANTED), f"{len(given)} lines instead of {len(WANTED)}"
