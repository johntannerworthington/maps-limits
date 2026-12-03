# Maps limits

This folder shows two limits you hit when you get businesses out of Google Maps with Serper. First, how many
businesses one search gives back. Second, how different words find different businesses. The person you are working
with is probably not a programmer and will not use a terminal. You run everything for them and explain what happened
in plain words.

- `cap.py` runs one search over one big area, then over 2 x 2 smaller tiles, then 4 x 4, and counts the different
  businesses each time.
- `words.py` runs three different searches for one place and counts what each one adds.
- `README.md` explains both, what we measured, and how the tile boxes were measured.
- Google blocking robots is not in this folder. It is in the repo `direct-vs-serper` (lesson 3, the same lesson).

## When someone asks you to try it

Do these in order.

1. **Key.** The scripts need `SERPER_API_KEY` in a file named `.env` in this folder. If `.env` is missing, copy
   `.env.example` to `.env`. If the key is empty, tell them to get one at serper.dev (new accounts get free credits;
   check the page for the amount) and paste it. Write it into `.env`. Never print a key back, never put it in any
   other file, never show `.env`. To check the key before a big run, spend one credit:
   `python3 words.py "test" --max-pages 1 --yes --out out/keycheck`. A wrong key shows as `STOPPED`. (`--estimate`
   never calls Serper, so it cannot test a key.)

2. **Turn what they asked for into inputs.** Do this yourself and tell them what you chose.
   - For `cap.py` you need the middle of the area as `--center lat,lng`. Look up the city's centre. The default
     `--zoom 12` area is wide and flat: about 78 km across and 22 km tall near Houston (a little smaller farther
     north). Zoom 13 is half as wide and half as tall. Pick the zoom that fits their city, and ask if they want a
     neighbourhood instead. `--center` is the middle of the box, so the box is level with the city.
   - For `words.py` you need a place as `City, ST zip` (for example `Phoenix, AZ 85016`). Pick a central zip code
     for their city, say which one, and say the search covers the area around that zip code, not the whole city.
   - `words.py` only means something with three searches. For their own kind of business, write three different
     ways to say it and ask them to agree before you run.
   - A thin kind of business (for example `dentist`) costs much less than a busy one (`restaurant`). For a thin
     one, run `cap.py --levels 2` first.

3. **Explain the experiment in two sentences before you run it.**
   - cap.py: "In our runs one Maps search stopped after about 10 to 12 pages, a couple of hundred listings, however
     many businesses exist. We search the same area as one big piece, then as 4 pieces, then as 16, and count."
   - words.py: "Maps matches words, not meaning. We search the same place with three ways of saying the same thing and
     count how many businesses each one finds that the others missed."

4. **Show the cost first.** Run the script with `--estimate`. It prints a ceiling: the most it could cost if every
   search ran to the page limit. Read out the number it prints. Then say what a real run cost for us: for `cap.py`
   about 340 to 370 credits for `restaurant` over Houston and about 330 for `hvac contractor`; for `words.py`
   about 40. A thin search costs less. New Serper accounts get a free amount of credits (2,500 when we looked), so
   a full `cap.py` run is about a seventh of that. Do not quote a price in dollars unless you have read it on
   serper.dev today. Ask whether to go ahead. Only then run it with `--yes`. If their balance is small, add
   `--budget 200` to `cap.py`: it stops for good when that many credits are spent.

5. **Run it** from this folder: `python3 cap.py "restaurant" --yes` or `python3 words.py --yes`.

6. **Read the table back in plain words and say what it proves.** Say the numbers out loud: how many the one big
   search found, how many the small ones found, what it cost. Three things to get right.
   - Say "businesses" or "listings that came back", not "HVAC companies". The results include other kinds of
     business (auto repair shops, plumbers). Both scripts save a `type` or `category` for each one. Look at it.
   - For `cap.py`, say what the printed sentence says: whether the big search was still giving pages or its last
     page came back short. That is what we saw. Do not say why. We have not proven why smaller tiles find more.
     Say that the numbers move from run to run, and theirs will not match ours exactly.
   - `out/cap-<search>.json` holds every business found at any tile size. That is more than the last row of the
     table, and the script says so.
   If a number surprises you, say so. Do not invent a reason.

7. **Offer one change to try**, then run it with the same steps. The main one: add a fourth search to `words.py`
   and say whether it found more new businesses per credit than the third (the table has a column for it). Others:
   - A busy kind of business against a thin one: `restaurant` against `manufacturer`.
   - A different city, with its own `--center` and a zoom that fits it.
   Then ask them to post what they found in the community: the table and one sentence. Specific is better than
   general.

## Notes for the next lesson

- In the saved `/maps` file, the website of a business is its own address or missing. In the `/places` file, many
  websites are `google.com/goto?url=...` links that point to the real site. The cleaning step has to follow them.
- Nothing here checks whether a business is a fit.

## Rules

- Everything paid for is saved in `out/cache/`. Never delete it without asking. Running the same thing again costs
  nothing. If a saved file is half-written, the scripts treat it as missing and ask Serper again.
- If a script says "STOPPED", read the message Serper sent back and tell them what it says. A 401 or 403 usually
  means a wrong key or no credits, but do not guess: say what the message says. Run the same command again once it
  is fixed. Nothing already paid for is lost.
- `skills/serper-api.md` holds the endpoints and rules for Serper. Read it before changing how a script calls Serper,
  or before writing new code that calls it.
- Standard library only: do not add packages.
- Serper is the tool today. If they find a cheaper way to get the same data, they can swap it. Say that out loud.
