import json

from checking import ORIGINAL, call, read, run

assert read("commit.txt").strip() == 'f9cf56ae9a1ef8de05419f322b0d5fe33ed15927', f"commit.txt says {read('commit.txt').strip()[:60]!r}"
for amount, rate in ((10000, 19), (5001, 19), (5000, 19), (7, 19), (123456, 7), (0, 19)):
    given = call("fixed", "price", amount, rate)
    assert given == amount + amount * rate // 100, f"price({amount}, {rate}) gives {given}"
