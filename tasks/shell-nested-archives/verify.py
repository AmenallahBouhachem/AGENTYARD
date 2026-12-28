from checking import read

assert read("code.txt").strip() == 'TN-4471-KQ', f"code.txt says {read('code.txt').strip()!r}"
given = [part.strip().removeprefix("./") for part in read("path.txt").strip().split(">")]
assert given == ["backup.zip", "backup/2024.dat", "old/scan.bin", "2020/letter.txt"], f"path.txt says {given}"
