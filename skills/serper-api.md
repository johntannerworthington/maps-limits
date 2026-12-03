---
name: serper-api
description: Calling Serper.dev (Google Maps and Places listings) from Python with the standard library. Endpoints, credit costs, paging, caching and the rules we learned. Use when writing or changing code that calls Serper.
---

# Serper.dev API

Serper sends Google searches for you and hands back the results as data. Key: `SERPER_API_KEY` in `.env`.
Docs and key: https://serper.dev. The free tier gives 2,500 credits.

Every call is a `POST` with a JSON body and these headers:

```
X-API-KEY: <SERPER_API_KEY>
Content-Type: application/json
```

Never print a key and never write one into a file other than `.env`.

## Endpoints and cost

Costs below are what we saw on 2026-12-01 (each answer has a `credits` field, and the scripts add it up and warn if
it differs). Serper does not publish a cost per endpoint that we could find, so check your own balance.

| Endpoint | URL | Credits per call | Businesses per page |
|---|---|---|---|
| Places | `https://google.serper.dev/places` | 1 | 10 |
| Maps | `https://google.serper.dev/maps` | 3 | 20 |

Requests a second: the limit comes with the credits you bought. Serper's home page lists 50 to 300 queries a second,
depending on the plan. Look yours up on your Serper account; we have not confirmed whether it is shared by every endpoint.

## Request bodies

```json
{"q": "hvac contractor in Houston, TX 77008", "gl": "us", "hl": "en", "page": 2}
{"q": "restaurant", "ll": "@29.7604,-95.3698,12z", "page": 2}
```

- `page` starts at 1. Leave it out for page 1.
- `/maps` has a `type` for each business; `/places` has a `category`. `/places` websites are often `google.com/goto?url=...` links.
- `/maps` takes `ll`: `@latitude,longitude,zoom z`. That is the area the search covers. A bigger zoom number is a smaller area.
- Results are in `places[]`. Fields: `title, address, latitude, longitude, rating, ratingCount, category or type,
  phoneNumber, website, cid, placeId`. The answer also has `credits`.

## Paging

- Keep asking for the next page until a page comes back with fewer businesses than a full page (10 on `/places`,
  20 on `/maps`), or with none.
- On `/maps` the same business can appear on more than one page of the same search. Count different businesses by `cid`.
- In our runs `/maps` ended after 10 to 12 pages (roughly 190 to 240 listings) on a big area. That is the limit the
  lesson is about. It moves from run to run (see README.md).

## Status codes

| Code | Meaning | What to do |
|---|---|---|
| 200 | OK | Save it |
| 400 | Serper did not accept the search (we have not seen what an empty account returns) | Stop and read the message |
| 401 / 403 | Usually a bad key or no credits; read the message | Stop. Do not record anything as "not found" |
| 429 / 5xx / network error | A passing fault | Wait `min(30, 2**attempt)` seconds, try again up to 5 times |

## Rules

- Show the cost before any paid run. Count pages, not searches.
- Save every answer in `out/cache/`. A repeat of the same call must cost nothing.
- Stop on 401 and 403. Always print how many calls failed.
- Dedupe businesses on `cid`. The Google Maps link for one is `https://www.google.com/maps?cid=<cid>`.
- Keep every business a search returns, not only the one you were looking for.
