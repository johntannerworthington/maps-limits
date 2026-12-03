#!/usr/bin/env python3
"""
cap.py: how many businesses does one Google Maps search give you, and how many do smaller tiles give?

It runs one search over one big area, then runs the same search again with the area cut into
2 x 2 smaller tiles, then 4 x 4, and counts the different businesses each time. Same area, same
words. Only the size of the tile changes. In our runs one big search over Houston stopped after 10 to 12
pages (roughly 190 to 240 listings), and 139 to 166 of those were different businesses. It moves from run to run.

usage:
  python3 cap.py "restaurant" --center 29.7604,-95.3698 --zoom 12 --levels 3
  python3 cap.py "hvac contractor" --estimate        # show the cost and stop
  python3 cap.py "restaurant" --yes                  # do not ask first
  python3 cap.py "restaurant" --budget 200           # stop for good once 200 credits are spent

--center is the middle of the area you want to search.

Standard library only. Needs SERPER_API_KEY (in the environment or in a .env file in this folder).
Every answer is saved in out/, so running the same thing again costs nothing.
"""
import argparse, concurrent.futures as cf, hashlib, json, math, os, pathlib, sys, threading, time
import urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
URL = 'https://google.serper.dev/maps'
CREDITS_PER_PAGE = 3   # what Serper charged a /maps page in our runs on 2026-12-01; the script adds up the
                       # `credits` Serper sends back and prints any difference, so check it on your own account
PAGE_SIZE = 20   # /maps gives 20 listings a page; a page with fewer is the last one

# The area one Maps search covers, measured in pixels at the zoom you ask for (a pixel here is one
# pixel of the 256-pixel-per-tile web map). We measured it on Serper's /maps: the businesses it returns
# fall inside a box that reaches 680 px west, 1660 px east and 340 px north and south of the point you
# send, at every zoom we tried. See "How the tiles are cut" in README.md.
WEST, EAST, HALF_HEIGHT = 680, 1660, 340
WIDTH, HEIGHT = WEST + EAST, 2 * HALF_HEIGHT
SHIFT = (EAST - WEST) / 2   # the box is lopsided: its middle is this many pixels east of the point you send
SLACK = 20       # pixels of give when checking that a business is inside its tile


# ------------------------------------------------------------------------------------------ map maths
def to_px(lat, lng, z):
    s = 256 * 2 ** z
    x = (lng + 180) / 360 * s
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * s
    return x, y


def to_latlng(x, y, z):
    s = 256 * 2 ** z
    lng = x / s * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / s))))
    return lat, lng


def make_tiles(lat, lng, zoom, level):
    """Cut the area whose MIDDLE is (lat, lng) at `zoom` into 2**level x 2**level tiles. Each tile is
    searched one zoom level in per level, which is what makes it half as wide and half as tall."""
    n, z = 2 ** level, zoom + level
    cx, cy = to_px(lat, lng, zoom)
    left, top = cx - WIDTH / 2, cy - HEIGHT / 2
    tiles = []
    for row in range(n):
        for col in range(n):
            # this tile's box in pixels at the big zoom, then at its own zoom (n times bigger)
            bx, by = (left + col * WIDTH / n) * n, (top + row * HEIGHT / n) * n
            tlat, tlng = to_latlng(bx + WEST, by + HALF_HEIGHT, z)
            tiles.append({'lat': round(tlat, 6), 'lng': round(tlng, 6), 'zoom': z})
    return tiles


def inside(place, tile, slack=SLACK):
    """Is this business inside the tile's box (with a little give)?"""
    if 'latitude' not in place or 'longitude' not in place:
        return None
    x, y = to_px(place['latitude'], place['longitude'], tile['zoom'])
    cx, cy = to_px(tile['lat'], tile['lng'], tile['zoom'])
    return (-WEST - slack <= x - cx <= EAST + slack) and (abs(y - cy) <= HALF_HEIGHT + slack)


# ------------------------------------------------------------------------------------------ serper
# load_env and the Serper class below are copied into words.py on purpose, so each script runs on its own.
def load_env():
    f = HERE / '.env'
    if f.exists():
        for line in f.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                k, v = k.strip().removeprefix('export ').strip(), v.strip().strip('"').strip("'")
                if v and not os.environ.get(k):
                    os.environ[k] = v


class StopRun(Exception):
    """Raised to end the whole run: a bad key, no credits, a refused search, or the budget."""


def read_saved(f):
    """A saved answer, or None if it is missing or half-written (a run that was killed mid-save)."""
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


class Serper:
    def __init__(self, cache_dir, budget=None):
        self.dir = pathlib.Path(cache_dir) / 'cache'
        self.budget = budget         # most credits this run may spend (None = no limit)
        self.paid_pages = 0          # pages that were really sent (and cost credits)
        self.cached_pages = 0        # pages answered from out/cache for free
        self.reported = 0            # credits Serper says it charged, added up from its answers
        self.stop = None             # the reason the run was stopped, once something has gone wrong
        self.lock = threading.Lock()

    def file(self, search, tile, page):
        body = {'q': search, 'll': f"@{tile['lat']},{tile['lng']},{tile['zoom']}z", 'page': page}
        return self.dir / (hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest() + '.json'), body

    def left(self, search, tile, max_pages):
        """Pages this search could still cost: 0 if it is all saved already."""
        for n in range(1, max_pages + 1):
            f, _ = self.file(search, tile, n)
            data = read_saved(f)
            if data is None:
                return max_pages - n + 1
            if len(data.get('places', [])) < PAGE_SIZE:
                return 0
        return 0

    def fail(self, message):
        with self.lock:
            self.stop = self.stop or message
        raise StopRun(self.stop)

    def page(self, search, tile, page):
        """One page of one search over one tile -> the answer from Serper (a dict)."""
        f, body = self.file(search, tile, page)
        data = read_saved(f)
        if data is not None:
            with self.lock:
                self.cached_pages += 1
            return data
        key = os.environ.get('SERPER_API_KEY', '')
        for attempt in range(5):
            with self.lock:   # every worker checks before it sends, so one failure stops all of them
                if self.stop:
                    raise StopRun(self.stop)
                if self.budget is not None and self.paid_pages * CREDITS_PER_PAGE >= self.budget:
                    self.stop = f'the budget of {self.budget} credits is spent'
                    raise StopRun(self.stop)
            try:
                req = urllib.request.Request(URL, json.dumps(body).encode(), {
                    'X-API-KEY': key, 'Content-Type': 'application/json', 'User-Agent': 'maps-limits/1.0'})
                data = json.loads(urllib.request.urlopen(req, timeout=60).read())
                self.dir.mkdir(parents=True, exist_ok=True)
                tmp = f.with_suffix('.tmp')       # write to a temp name, then rename, so a killed run
                tmp.write_text(json.dumps(data))  # can never leave a half-written answer behind
                os.replace(tmp, f)
                with self.lock:
                    self.paid_pages += 1
                    self.reported += data.get('credits', 0) or 0
                return data
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 402, 403):
                    self.fail(f'Serper answered {e.code}: {e.read()[:200]!r}. '
                              'That can mean a wrong key, no credits left, or a search it does not accept.')
                print(f'  Serper answered {e.code}; waiting {min(30, 2 ** attempt)} s and trying again.', file=sys.stderr)
            except StopRun:
                raise
            except Exception as e:
                print(f'  {type(e).__name__}; waiting {min(30, 2 ** attempt)} s and trying again.', file=sys.stderr)
            time.sleep(min(30, 2 ** attempt))
        self.fail('Serper kept failing')


def business_id(p):
    """The ID to count a business by. cid is Google's own; the fallbacks are rare."""
    return p.get('cid') or p.get('placeId') or (p.get('title'), p.get('address'))


def search_tile(serper, search, tile, max_pages):
    """Page through one search until a page comes back short or empty.
    -> (businesses by cid, pages used, listings returned). Pages repeat some businesses, so the
    listings are always more than the different businesses: that is why we count by cid."""
    found, pages, listings = {}, 0, 0
    for n in range(1, max_pages + 1):
        places = serper.page(search, tile, n).get('places', [])
        pages += 1
        listings += len(places)
        for p in places:
            found.setdefault(business_id(p), p)
        if len(places) < PAGE_SIZE:
            break
    return found, pages, listings


# ------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('search', nargs='?', default='restaurant')
    ap.add_argument('--center', default='29.7604,-95.3698', help='latitude,longitude of the MIDDLE of the area (default: central Houston)')
    ap.add_argument('--zoom', type=int, default=12, help='zoom of the big area (default 12; it covers about 78 km by 22 km)')
    ap.add_argument('--levels', type=int, default=3, choices=range(1, 6), metavar='1-5',
                    help='tile sizes to try: 1 = the big area, 2 adds 2x2, 3 adds 4x4')
    ap.add_argument('--max-pages', type=int, default=12, help='most pages to ask for per search (default 12)')
    ap.add_argument('--budget', type=int, default=None, help='stop for good once this many credits are spent')
    ap.add_argument('--workers', type=int, default=8, help='tiles searched at the same time')
    ap.add_argument('--out', default='out', help='folder for saved answers and the results file')
    ap.add_argument('--estimate', action='store_true', help='show the cost and stop')
    ap.add_argument('--yes', action='store_true', help='do not ask before spending credits')
    a = ap.parse_args()
    load_env()
    try:
        lat, lng = (float(v) for v in a.center.split(','))
    except ValueError:
        sys.exit('--center must look like 29.7604,-95.3698 (latitude, then longitude).')
    levels = [make_tiles(lat, lng, a.zoom, k) for k in range(a.levels)]
    serper = Serper(a.out, a.budget)

    searches = sum(len(t) for t in levels)
    # the most it can cost is every page not already saved, up to --max-pages
    most = sum(serper.left(a.search, x, a.max_pages) for t in levels for x in t)
    print(f'Search: "{a.search}"   area: middle at {lat},{lng}, zoom {a.zoom}   sizes: {a.levels}')
    print(f'  {searches} searches in all ({" + ".join(str(len(t)) for t in levels)} tiles).')
    print(f'  Each page costs {CREDITS_PER_PAGE} credits. A search runs until a page comes back short.')
    print(f'  Most it can cost: {most * CREDITS_PER_PAGE} credits ({most} pages x {CREDITS_PER_PAGE}; '
          f'at most {a.max_pages} pages a search). That is a ceiling. Real runs cost much less, and a search with few')
    print(f'  matches costs least. Pages already saved in {a.out}/ are free.')
    if most == 0:
        print('  Everything is already saved, so this run costs nothing.')
    if a.estimate:
        return
    if most and not a.yes:
        if not sys.stdin.isatty() or input('Go ahead? [y/N] ').strip().lower() != 'y':
            sys.exit('Not run. Add --yes to go ahead.')
    if not os.environ.get('SERPER_API_KEY') and most:
        sys.exit('No key. Put SERPER_API_KEY=... in a file named .env in this folder.')

    rows, all_ids, t0 = [], {}, time.time()
    try:
        for k, tiles in enumerate(levels):
            with cf.ThreadPoolExecutor(a.workers) as ex:
                results = list(ex.map(lambda t: search_tile(serper, a.search, t, a.max_pages), tiles))
            ids, pages, listings, ins, tot, biggest, strict, longest = {}, 0, 0, 0, 0, 0, 0, 0
            for tile, (found, n, lst) in zip(tiles, results):
                pages += n
                listings += lst
                longest = max(longest, n)
                biggest = max(biggest, len(found))
                for cid, p in found.items():
                    ids.setdefault(cid, p)
                    v = inside(p, tile)
                    if v is not None:
                        tot += 1
                        ins += v
                        strict += inside(p, tile, 0)
            in_area = sum(1 for p in ids.values() if inside(p, levels[0][0]))
            rows.append({'tiles': len(tiles), 'zoom': a.zoom + k, 'pages': pages, 'credits': pages * CREDITS_PER_PAGE,
                         'listings': listings, 'unique': len(ids), 'in_area': in_area, 'biggest': biggest,
                         'longest_pages': longest,
                         'inside': ins / tot if tot else 0, 'strict': strict / tot if tot else 0})
            all_ids.update(ids)
    except StopRun as e:
        sys.exit(f'STOPPED: {str(e).rstrip(".")}. Nothing already paid for is lost: run the same command again once it is fixed.')

    show_area = any(r['in_area'] != r['unique'] for r in rows)
    print()
    print(f'{"Searches":<14}{"Pages":>7}{"Credits":>9}{"Businesses":>12}' + (f'{"In the area":>13}' if show_area else '') + f'{"Biggest search":>16}')
    for r in rows:
        label = '1 big area' if r['tiles'] == 1 else f'{r["tiles"]} tiles'
        print(f'{label:<14}{r["pages"]:>7}{r["credits"]:>9}{r["unique"]:>12,}'
              + (f'{r["in_area"]:>13,}' if show_area else '') + f'{r["biggest"]:>16}')
    print()
    print(f'Same area, same search, "{a.search}". Only the size of the tile changed. "Businesses" counts different')
    print('businesses (by cid, Google\'s ID for a place), not rows. "Biggest search" is the most different')
    print('businesses any one search gave.')
    first, last = rows[0], rows[-1]
    if first['pages'] >= a.max_pages:
        print(f'The one big search sent back {first["listings"]} listings over {first["pages"]} pages, {first["unique"]} of them different businesses, '
              f'and was still giving pages when it hit --max-pages ({a.max_pages}), so it may have had more. Raise --max-pages to see.')
    elif first['pages'] >= 9:
        print(f'The one big search sent back {first["listings"]} listings over {first["pages"]} pages, '
              f'{first["unique"]} of them different businesses. Its last page came back short, so Maps stopped giving us more.')
    else:
        print(f'The one big search sent back {first["listings"]} listings over {first["pages"]} pages, {first["unique"]} of them '
              'different businesses. It ran out of matches before it reached the usual limit of about 10 pages.')
    if len(rows) > 1:
        print(f'  The longest search among the {last["tiles"]} tiles used {last["longest_pages"]} pages.')
    if first['in_area']:
        print(f'{last["tiles"]} small searches found {last["in_area"]:,} inside the same area, {last["in_area"] / first["in_area"]:.1f} times as many, '
              f'for {last["credits"] / first["credits"]:.1f} times the credits.')
    if show_area:
        print('  "In the area" counts only businesses whose map position is inside the big area. A search with few matches')
        print('  can also return businesses from farther away, and those are left out of that column.')
    print(f'  Check on the tile boxes, over every tile size: {min(r["strict"] for r in rows):.1%} (lowest) of businesses were inside the')
    print(f'  tile that found them ({min(r["inside"] for r in rows):.1%} with {SLACK} pixels of give). Lower than 100% is normal when a search')
    print('  has few matches: Maps fills the page from farther away.')
    print(f'  This run: {serper.paid_pages} pages sent ({serper.paid_pages * CREDITS_PER_PAGE} credits at {CREDITS_PER_PAGE} a page), '
          f'{serper.cached_pages} pages from out/cache (free), {time.time() - t0:.0f} s.')
    if serper.paid_pages:
        note = 'the same' if serper.reported == serper.paid_pages * CREDITS_PER_PAGE else 'NOT the same, so the cost per page is different on your account'
        print(f'  Serper says it charged {serper.reported} credits for those pages: {note}.')

    out = pathlib.Path(a.out)
    out.mkdir(exist_ok=True)
    name = ''.join(c if c.isalnum() else '-' for c in a.search.lower()).strip('-')
    (out / f'cap-{name}.json').write_text(json.dumps(
        {'search': a.search, 'center': [lat, lng], 'zoom': a.zoom, 'rows': rows, 'businesses': list(all_ids.values())}, indent=1))
    print(f'  The file {a.out}/cap-{name}.json holds {len(all_ids):,} businesses: every one found at any tile size.')
    if len(all_ids) > last['unique']:
        print(f'  That is {len(all_ids) - last["unique"]:,} more than the last row, because the bigger searches found some the small tiles did not.')


if __name__ == '__main__':
    main()
