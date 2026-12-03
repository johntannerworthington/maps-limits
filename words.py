#!/usr/bin/env python3
"""
words.py: different words find different businesses. Same place, three searches, count what is new.

usage:
  python3 words.py                                              # the three example searches, Houston
  python3 words.py "hvac contractor" "ac repair" "heating and cooling" --place "Houston, TX 77008"
  python3 words.py --estimate                                   # show the cost and stop

Each search is "<words> in <place>" sent to Serper's /places, one page of 10 at a time, until a page
comes back with fewer than 10. Standard library only. Needs SERPER_API_KEY (in the environment or
in a .env file in this folder). Every answer is saved in out/, so running it again costs nothing.
"""
import argparse, hashlib, json, os, pathlib, sys, threading, time
import urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
URL = 'https://google.serper.dev/places'
PAGE_SIZE = 10
DEFAULTS = ['hvac contractor', 'ac repair', 'heating and cooling']


# load_env and the Serper class below are also in cap.py on purpose, so each script runs on its own.
def load_env():
    f = HERE / '.env'
    if f.exists():
        for line in f.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                k, v = k.strip().removeprefix('export ').strip(), v.strip().strip('"').strip("'")
                if v and not os.environ.get(k):
                    os.environ[k] = v


def read_saved(f):
    """A saved answer, or None if it is missing or half-written (a run that was killed mid-save)."""
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


def business_id(p):
    """The ID to count a business by. cid is Google's own; the fallbacks are rare."""
    return p.get('cid') or p.get('placeId') or (p.get('title'), p.get('address'))


class Serper:
    def __init__(self, out):
        self.dir = pathlib.Path(out) / 'cache'
        self.paid_pages = self.cached_pages = self.reported = 0
        self.lock = threading.Lock()

    def file(self, body):
        return self.dir / ('places-' + hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest() + '.json')

    def left(self, q, max_pages):
        """Pages this search could still cost: 0 if it is all saved already."""
        for n in range(1, max_pages + 1):
            data = read_saved(self.file({'q': q, 'gl': 'us', 'hl': 'en', 'page': n}))
            if data is None:
                return max_pages - n + 1
            if len(data.get('places', [])) < PAGE_SIZE:
                return 0
        return 0

    def page(self, q, n):
        body = {'q': q, 'gl': 'us', 'hl': 'en', 'page': n}
        f = self.file(body)
        data = read_saved(f)
        if data is not None:
            self.cached_pages += 1
            return data
        for attempt in range(5):
            try:
                req = urllib.request.Request(URL, json.dumps(body).encode(), {
                    'X-API-KEY': os.environ.get('SERPER_API_KEY', ''), 'Content-Type': 'application/json',
                    'User-Agent': 'maps-limits/1.0'})
                data = json.loads(urllib.request.urlopen(req, timeout=60).read())
                self.dir.mkdir(parents=True, exist_ok=True)
                tmp = f.with_suffix('.tmp')       # write to a temp name, then rename, so a killed run
                tmp.write_text(json.dumps(data))  # can never leave a half-written answer behind
                os.replace(tmp, f)
                self.paid_pages += 1
                self.reported += data.get('credits', 0) or 0
                return data
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 402, 403):
                    sys.exit(f'STOPPED: Serper answered {e.code}: {e.read()[:200]!r}. That can mean a wrong key, '
                             'no credits left, or a search it does not accept. Run the same command again once it is fixed.')
                print(f'  Serper answered {e.code}; waiting {min(30, 2 ** attempt)} s and trying again.', file=sys.stderr)
            except Exception as e:
                print(f'  {type(e).__name__}; waiting {min(30, 2 ** attempt)} s and trying again.', file=sys.stderr)
            time.sleep(min(30, 2 ** attempt))
        sys.exit('STOPPED: Serper kept failing. Run the same command again; what is paid for is saved.')


def run_search(serper, q, max_pages):
    """-> (businesses by cid in the order found, pages used)"""
    found, pages = {}, 0
    for n in range(1, max_pages + 1):
        places = serper.page(q, n).get('places', [])
        pages += 1
        for p in places:
            found.setdefault(business_id(p), p)
        if len(places) < PAGE_SIZE:
            break
    return found, pages


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('searches', nargs='*', default=DEFAULTS)
    ap.add_argument('--place', default='Houston, TX 77008', help='city, state and zip code. The search covers the area around that zip code (default: Houston, TX 77008)')
    ap.add_argument('--max-pages', type=int, default=30, help='most pages to ask for per search (default 30)')
    ap.add_argument('--out', default='out')
    ap.add_argument('--estimate', action='store_true', help='show the cost and stop')
    ap.add_argument('--yes', action='store_true', help='do not ask before spending credits')
    a = ap.parse_args()
    load_env()
    if len(a.searches) < 2:
        print('Note: this test compares searches, so it needs at least two. With one it only counts that one search.')
    serper = Serper(a.out)
    qs = [f'{s} in {a.place}' for s in a.searches]
    most = sum(serper.left(q, a.max_pages) for q in qs)
    print(f'{len(qs)} searches in {a.place}. Each page of 10 costs 1 credit.')
    print(f'  A search runs until a page comes back with fewer than 10. Most it can cost: {most} credits '
          f'(at most {a.max_pages} pages a search). Pages already saved in {a.out}/ are free.')
    if not most:
        print('  Everything is already saved, so this run costs nothing.')
    if a.estimate:
        return
    if most and not a.yes:
        if not sys.stdin.isatty() or input('Go ahead? [y/N] ').strip().lower() != 'y':
            sys.exit('Not run. Add --yes to go ahead.')
    if most and not os.environ.get('SERPER_API_KEY'):
        sys.exit('No key. Put SERPER_API_KEY=... in a file named .env in this folder.')

    seen, rows = {}, []
    for s, q in zip(a.searches, qs):
        found, pages = run_search(serper, q, a.max_pages)
        new = [c for c in found if c not in seen]
        for c in found:
            seen.setdefault(c, found[c])
        rows.append((s, len(found), len(new), pages))

    print()
    print(f'{"Search":<26}{"Businesses":>12}{"New":>8}{"Credits":>9}{"New per credit":>16}')
    for s, n, new, pages in rows:
        print(f'{s:<26}{n:>12,}{new:>8,}{pages:>9}{new / pages:>16.1f}')
    total = sum(r[3] for r in rows)
    print(f'{"All of them, no repeats":<26}{"":>12}{len(seen):>8,}{total:>9}{len(seen) / total if total else 0:>16.1f}')
    print()
    print('"Businesses" is every different listing that came back (counted by cid). Some are not the kind of business you')
    print('searched for: look at the category in the saved file. "New" counts the ones the searches above it had not found.')
    print(f'  This run: {serper.paid_pages} pages sent ({serper.paid_pages} credits at 1 a page), {serper.cached_pages} pages from out/cache (free).')
    if serper.paid_pages:
        print(f'  Serper says it charged {serper.reported} credits for those pages: '
              + ('the same.' if serper.reported == serper.paid_pages else 'NOT the same, so the cost per page is different on your account.'))
    out = pathlib.Path(a.out)
    out.mkdir(exist_ok=True)
    (out / 'words.json').write_text(json.dumps({'place': a.place, 'rows': rows, 'businesses': list(seen.values())}, indent=1))
    print(f'  The businesses are in {a.out}/words.json')


if __name__ == '__main__':
    main()
