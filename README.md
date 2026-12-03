# Maps limits

This folder shows you two limits Google Maps puts on you. You test them with your own Serper key. A full run of
`cap.py` costs about 340 credits, and `words.py` costs about 40. New Serper accounts get a free amount of credits
(2,500 when we looked), so both fit inside it. Check serper.dev, because prices change. It goes with the lesson
"Google Maps Scraping: How Maps Limits You".

## The two limits

**Indirect: what a search gives you.** This is how Maps works. It is not a block.

1. **A search gives you a limited number of businesses.** Ask Maps for "restaurant" over a big part of a city. In
   our runs it handed back 10 to 12 pages, about 200 listings, and then stopped. The city has thousands. Nothing
   tells you the rest are missing.
2. **Different words find different businesses.** Maps matches the words you type. "Hvac contractor", "ac repair"
   and "heating and cooling" mean the same thing to you. They give different lists.

**Direct: Google blocks robots.** John's view: send enough searches, or send them fast enough, and Google blocks
you. Google's own help page says it shows a check page when it sees automated traffic. That is not in this folder.
The repo `direct-vs-serper` (same lesson) sends the same searches three ways and shows what Google does. Serper
sends the searches for you, so you do not meet that block yourself. It does not fix the two limits above. That is
on you.

## What each script shows

- **`cap.py`** runs one search over one big area and counts the businesses. Then it cuts the same area into 4 small
  areas, called tiles, then 16. It runs the same search in every tile and counts again. Same area, same words. Only
  the tile size changes. The count goes up a lot.
- **`words.py`** runs three searches for one place. It prints what each one finds that the earlier ones did not.

## Run it

You do not need a terminal. Open this folder in Claude Code and say "run cap.py". `CLAUDE.md` tells it to explain the
test, show you the cost, and ask before it spends anything.

By hand: Python 3.8 or newer and no packages. Copy `.env.example` to `.env` and put your Serper key after the `=`
(get one at [serper.dev](https://serper.dev)).

```bash
python3 cap.py "restaurant" --center 29.7604,-95.3698 --zoom 12 --levels 3
python3 words.py "hvac contractor" "ac repair" "heating and cooling" --place "Houston, TX 77008"
```

Both run with no arguments too. Add `--estimate` to see the cost and stop. Add `--yes` to skip the question. Add
`--budget 200` to `cap.py` to stop for good after 200 credits.

- `--center` is the middle of the area you want. `--zoom 12` covers about 78 km by 22 km near Houston. Each zoom
  step up halves the width and the height.
- `words.py` searches "`<words>` in `<city, state, zip>`". The zip code is the place. It covers the area around that
  zip code, not the whole city.

**Cost.** On 2026-12-01, Serper charged 3 credits for a page on `/maps` (20 businesses a page) and 1 credit for a
page on `/places` (10 a page). Each answer from Serper says how many credits it cost, and the scripts add that up
and tell you if it is not what they expected. Check your own balance too. A search keeps asking for pages until one
comes back short. Every answer is saved in `out/cache/`, so running the same thing again costs nothing. Before they
spend, the scripts print a ceiling: the most the run could cost. Real runs cost much less.

## Our numbers

Run on 2026-12-01 over central Houston (middle at 29.7604, -95.3698, zoom 12, about 78 km wide and 22 km tall).
**Your numbers will not match ours exactly.** Results move from run to run. Earlier the same day the one big
search for "hvac contractor" gave 143 businesses over 10 pages. The later run gave 166 over 12 pages. The third
search in `words.py` ("heating and cooling") gave 174, 127, 86 and 71 businesses in four runs. Look for the
pattern, not the exact number.

**`cap.py`, same area, three tile sizes**

| Search | Searches | Pages | Credits | Businesses | Biggest single search |
| --- | --- | --- | --- | --- | --- |
| restaurant | 1 big area | 10 | 30 | 139 | 139 |
| restaurant | 4 tiles | 31 | 93 | 425 | 133 |
| restaurant | 16 tiles | 82 | 246 | 1,217 | 122 |
| hvac contractor | 1 big area | 12 | 36 | 166 | 166 |
| hvac contractor | 4 tiles | 28 | 84 | 400 | 124 |
| hvac contractor | 16 tiles | 71 | 213 | 1,047 | 115 |

- **One search gives you a limited number.** The one big search for "restaurant" sent back 197 listings over 10
  pages. Only 139 were different businesses, because pages repeat some. The last page came back short, so Maps
  stopped giving us more. "Hvac contractor" sent back 220 listings over 12 pages, 166 different. That run was
  still getting full pages when it reached our limit of 12, so it may have had more. This is why the script counts
  by `cid`, the ID Google gives each business, and not by rows.
- **Small tiles find a lot more.** 16 tiles found 8.8 times as many restaurants as the one big search, for 8.2 times
  the credits. For "hvac contractor" it was 5.9 times as many for 5.9 times the credits. So the credits per
  business stayed about the same. You get more businesses, and you pay for them.
- **We do not know why.** The longest tile search for "restaurant" used 9 pages, so no tile hit a long page run.
  One idea is that Maps shows only the best matches for the area it looks at. We have not tested that. The first
  "Try next" idea below tests part of it.
- **Small tiles also miss some.** The file `cap.py` saves holds every business found at any size: 1,340 for
  "restaurant" and 1,109 for "hvac contractor". That is 123 and 62 more than the 16-tile row. The bigger searches
  found some businesses the small tiles did not.
- **Searches with few matches can return businesses from far away.** For "hvac contractor", 1,047 businesses came
  back but 950 had a map position inside the area. Maps seems to fill the page from farther away when a tile has
  few matches. Restaurants did not do this (1,217 of 1,217 inside).

**`words.py`, one place (around zip code 77008, Houston), three searches**

| Search | Businesses | New | Credits | New per credit |
| --- | --- | --- | --- | --- |
| hvac contractor | 173 | 173 | 21 | 8.2 |
| ac repair | 73 | 25 | 8 | 3.1 |
| heating and cooling | 71 | 18 | 8 | 2.2 |
| All of them, no repeats | | 216 | 37 | 5.8 |

The second search found 73 businesses and 25 were new. The third found 71 and 18 were new. Each search added fewer
new businesses for the credits. Three searches found 216, which is 1.2 times what the first one found alone, for 1.8
times the credits. In an earlier run the third search added a lot more (89 new), so it is worth running your own.

These counts are every listing that came back. Some are not the kind of business you searched for. In the HVAC
file there are auto repair shops, plumbers and roofers. Look at the `category` in `out/words.json`.

Second run of each: 0 credits.

## How the tiles are cut (for the curious)

`@29.7604,-95.3698,12z` means "middle here, zoom 12". Serper does not say what area one `/maps` search covers. We
measured it. We ran "restaurant" at zooms 15, 16 and 17 from two points in Houston and read every page. We marked
where the businesses landed on the map, in pixels (one pixel of the standard 256-pixel web map). In all six runs the
farthest businesses were about the same distance from the point at every zoom: **680 pixels west, 1,660 pixels
east, and 340 pixels north and south**. So the area is wide and flat, and the point you send is not in the middle
of it. It sits west of the middle by 490 pixels.

`cap.py` fixes that for you. It treats `--center` as the middle of the area and moves the search point for you, so
the tiles are level with your city. At each zoom the area covers twice the ground of the area one zoom in, so one big
area splits into 4 tiles one zoom in, and 16 tiles two zooms in. The script works out each tile's centre so the
tiles touch edge to edge.

What we checked: in the restaurant run above, 96.8% of the businesses were inside the tile that found them (99.5%
with a 20-pixel margin). A business found by two tiles that touch is counted once, because the script counts by `cid`.

What is approximate: the edges come from the farthest businesses we saw, so the real edges may be a bit farther out.
We do not know why Serper's area has this shape, or whether it will change. If it does, `WEST`, `EAST` and
`HALF_HEIGHT` at the top of `cap.py` are the three numbers to change.

## What it does not show

- **The direct limit.** Google blocking you is in the repo `direct-vs-serper`.
- **Every business.** The tiles find what Maps shows for those words. A business that does not match the words, or
  has no listing, is not here.
- **Whether a business is a fit.** A count is not a list. Turning it into one comes in a later lesson.

## Try next

1. **Add a fourth search to `words.py`.** Did it find more new businesses per credit than the third? Post your table
   and one sentence.
2. Run `cap.py` for `manufacturer` instead of `restaurant`. A thin kind of business may run out of matches before it
   reaches the usual 10 pages. See where more tiles stop being worth the credits.
3. Move `--center` to your own city and set `--zoom` so the first area covers the places you sell to.
4. Serper is the tool today. If you find a cheaper way to get the same data, swap it and tell us in the community.

Next: the repo `maps-list-builder` (lesson 4, Building the List) does the same job for a whole country, with zip
codes instead of tiles.
