from checking import read_json

WANTED = {'server': {'host': '0.0.0.0', 'port': 8080, 'debug': False}, 'database': {'primary': {'url': 'postgres://db:5432/shop?a=b;c=d', 'pool': 20, 'timeout': 2.5}, 'replica': {'url': 'postgres://replica:5432/shop', 'readonly': True}}, 'theme': {'name': 'Dark Blue', 'colour': '#336699', 'version': '007'}, 'mail': {'from': 'shop@example.com', 'subject': 'Your order: "thank you"', 'reply_to': ''}}
given = read_json("shop.json")
assert set(given) == set(WANTED), f"the top level is {sorted(given)}"
for section, values in WANTED.items():
    assert given[section] == values, f"section {section} is {given[section]}"
    for name, value in values.items():
        assert type(given[section][name]) is type(value), f"{section}.{name} has the wrong type"
