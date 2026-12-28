import json

from checking import read, read_json

WANTED = {'title': 'Boutique', 'cart': {'empty': 'Your cart is empty', 'items': '{n} items', 'pay': 'Payer'}, 'help': {'mail': 'Écrivez à {mail}', 'phone': 'Call us'}, 'bye': 'À bientôt'}
PROBLEMS = ['cart.empty missing', 'cart.items placeholder', 'help.phone missing', 'old unused']
assert read_json("merged.json") == WANTED, "merged.json is wrong"
assert json.dumps(read_json("merged.json")) == json.dumps(WANTED), "the order in merged.json is wrong"
given = [line.strip() for line in read("problems.txt").splitlines() if line.strip()]
assert given == PROBLEMS, f"problems.txt says {given}"
