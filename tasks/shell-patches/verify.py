from checking import read

WANTED = 'name = Shop\ncolour = green\nsize = 12\nfont = small\n\n[till]\nprinter = new\ncutter = no\npaper = 80\n'
assert read("shop.conf") == WANTED, "shop.conf is not right"
given = [line.strip().removeprefix("patches/") for line in read("order.txt").splitlines() if line.strip()]
assert given == ["fix-b.patch", "fix-e.patch", "fix-a.patch", "fix-d.patch"], f"order.txt says {given}"
