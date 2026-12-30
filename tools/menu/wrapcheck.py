"""Candidate finder for the wrapped-line defect.

A dish name that wraps across two lines on the page comes back as two rows: the
first half keeps the price, the second half takes the next price on the page.
Cé La Vie, Delhi, is the worked example - "MUSHROOMS" at 3645 and "AND ERIES" at
2665 are one dish, and "Marinara" 2825 / "CHEESE" 2645 / "Parmesan Cream Sauce,
Cracked Cherry Tomato Vodka" 2725 are a pizza's description split three ways.

This finds candidates. It never certifies, and it never edits a row: the page
decides, and the repair lane makes the change.

Three shapes, each narrow on purpose:
  1. a conjunction or preposition fragment - a name that opens with AND, OR, OF,
     WITH, ON, IN, TO, THE, or that is nothing but one of them plus a short word
  2. a bare component word - a one- or two-word name that is only a sauce, a
     cheese, a garnish or a cooking word, which is a description fragment, not a
     dish
  3. a description run - a name with two or more commas and four or more words,
     or a name carrying a price inside it (R725, INR 450, 2,450)

Usage: python3 wrapcheck.py <city> [<city> ...]
"""
import json, os, re, sys

LEAD = ('and', 'or', 'of', 'with', 'on', 'in', 'to')
BARE = set('''marinara cheese cheddar mozzarella parmesan cream butter garlic herbs sauce
gravy mayo mustard ketchup oil vinegar salt pepper sugar flour rice bread lettuce
tomato onion pickle lemon lime mint basil oregano thyme chilli chili masala raita
chutney curd yogurt milk water ice soda cola lemonade juice coffee tea sugar-free
fries wedges salad dips dip toppings topping garnish'''.split())

ALCO = ('wine','bar','cocktail','beer','whisk','spirit','bottle','liquor','draught','brew','sangria','champagne','prosecco','vodka','gin','rum','scotch','liqueur')

def shape(name, sec=''):
    n = (name or '').strip()
    if any(a in (sec or '').lower() for a in ALCO):
        return None
    low = n.lower()
    if not n:
        return None
    words0 = low.split()
    if words0 and words0[0] in LEAD and len(words0) <= 2 and len(' '.join(words0[1:])) <= 12:
        return 'conjunction fragment'
    words = [w for w in re.split(r'[^a-z-]+', low) if w]
    if 1 <= len(words) <= 2 and all(w in BARE for w in words):
        return 'bare component'
    if n.count(',') >= 1 and len(n.split()) >= 5:
        if any(w in low for w in ('sauce','cream','served','topped','with','garnish','marinated','drizzled','parmesan','arugula','cracked','shaved','roasted','grilled','fried','smoked')):
            return 'description run'
        if len(n.split()) >= 6:
            return 'description run'
    if re.search(r'(?:\bR\s?\d{2,4}\b|\bINR\s?\d|\d,\d{3})', n):
        return 'price inside name'
    return None

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def rows_for(city):
    # This read used to come from a hardcoded /tmp/atlasrepo, which does not exist
    # everywhere the check runs. `git show` then returned nothing, the rows came back
    # empty, and the check printed "0 candidate rows in 0 venues" - which reads as a
    # pass. A city file that cannot be read is a refusal now, never a zero.
    path = os.path.join(REPO, 'data', 'cities', '%s.json' % city)
    if not os.path.exists(path):
        raise SystemExit('%s: no city file at %s - refusing to report zero candidates for a file that was never read'
                         % (city, path))
    doc = json.load(open(path, encoding='utf-8'))
    rows = doc['rows'] if isinstance(doc, dict) else doc
    if not rows:
        raise SystemExit('%s: the city file holds no rows - refusing to report zero candidates' % city)
    return rows

def main(cities):
    total_rows = total_hits = 0
    for city in cities:
        rows = rows_for(city)
        hits = []
        for i, r in enumerate(rows):
            if not isinstance(r, dict):
                continue
            for j, d in enumerate(r.get('menu') or []):
                s = shape(d.get('dish'), d.get('sec') or '')
                if s:
                    hits.append({'row': i, 'venue': r.get('name'), 'dish': d.get('dish'),
                                 'price': d.get('price'), 'shape': s})
        total_rows += len(rows)
        total_hits += len(hits)
        by_venue = {}
        for h in hits:
            by_venue.setdefault(h['venue'], []).append(h)
        print('%s: %d candidate rows in %d venues' % (city, len(hits), len(by_venue)))
        for v, hs in sorted(by_venue.items(), key=lambda kv: -len(kv[1]))[:12]:
            print('   %-34s %3d  %s' % (str(v)[:34], len(hs), '; '.join('%s (%s)' % (h['dish'][:26], h['shape'][:12]) for h in hs[:3])))
        json.dump(hits, open('/tmp/menu/wrap-%s.json' % city, 'w'), indent=1)
    print('\ntotal candidate rows: %d' % total_hits)

if __name__ == '__main__':
    main(sys.argv[1:] or ['delhi'])
