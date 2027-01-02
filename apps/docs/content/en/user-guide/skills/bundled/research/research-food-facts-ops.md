---
title: "Food Facts Ops — Look up foods by barcode or search Open Food Facts"
sidebar_label: "Food Facts Ops"
description: "Look up foods by barcode or search Open Food Facts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Food Facts Ops

Look up foods by barcode or search Open Food Facts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/food-facts-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `food`, `nutrition`, `open-food-facts`, `barcode`, `allergens`, `research` |
| Related skills | [`daily-chef`](../../bundled/productivity/productivity-daily-chef.md), [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Food Facts Ops

Packaged-food lookup through the `food-facts` plugin (Open Food Facts,
keyless). Use it to resolve a barcode to a product record or to search the
Open Food Facts catalogue by name.

## When to Use

- The user reads or photographs a barcode (EAN-8, UPC-A, EAN-13, GTIN-14) and
  wants the product name, brand, ingredients, allergens, nutrition or
  Nutri-Score / NOVA group.
- The user asks "what is this product?" / "is this Nutella?" / "how much sugar
  is in this?" from a package on hand.
- The user wants to search packaged foods by name ("organic peanut butter",
  "oat milk") and then inspect a hit by barcode.
- Checking a nutrition label claim found in the wild, or comparing a product
  against the Open Food Facts record (dry-run: verify against the package).
- A meal-planning or receipt workflow needs product metadata for a packaged
  item (`daily-chef`, `receipt-runner`).

Not for: restaurant/menu nutrition, recipes, medical or allergy advice, or
products Open Food Facts does not cover. Coverage is crowd-sourced and uneven.

## Tools (`eva food …`)

All three tools live on the `food-facts` toolset. The plugin is keyless, uses
only stdlib `urllib`, and contacts only `world.openfoodfacts.org` and
`search.openfoodfacts.org` over HTTPS.

### `food_status`

Arguments: none. No network.

Returns endpoints, limits, timeout, settings and licence notes:

`{ok, plugin, version, keyless, sources: {product, search, product_page},
limits: {barcode_digits, search_page_size_max, search_page_max,
search_query_max_chars, response_bytes_max}, settings, timeout_seconds,
licence, caveats, notes}`.

### `food_product`

Arguments: `barcode` — an 8–14 digit EAN/UPC/GTIN barcode. Spaces and hyphens
are stripped; leading zeros are preserved. Anything else (letters, wrong
length, punctuation, non-ASCII digits) returns a `ToolError` with
`reason: "invalid_barcode"` — never guess or repair a checksum.

Reads `https://world.openfoodfacts.org/api/v2/product/{barcode}.json` with a
field projection and returns:

```json
{
  "barcode": "3017620422003",
  "name": "Nutella",
  "brand": "Ferrero, Nutella",
  "quantity": "400 g e",
  "categories": ["Desserts", "Cocoa and hazelnuts spreads", "..."],
  "ingredients_text": "sugar, palm oil, HAZELNUTS (13%), ...",
  "allergens": ["milk", "nuts", "soybeans"],
  "traces": [],
  "nutriscore_grade": "e",
  "nutriscore_score": 31,
  "nova_group": 4,
  "nutri_score_data_quality": "complete",
  "nutriments_per_100g": {
    "energy_kj": 2252, "energy_kcal": 539,
    "fat_g": 30.9, "saturated_fat_g": 10.6,
    "carbohydrates_g": 57.5, "sugars_g": 56.3,
    "fiber_g": 0, "proteins_g": 6.3,
    "salt_g": 0.107, "sodium_g": 0.0428
  },
  "labels": ["Vegetarian", "No gluten", "Triman"],
  "countries": ["Belgium", "France", "Germany", "Luxembourg"],
  "serving_size": null,
  "image_url": "https://images.openfoodfacts.org/…",
  "source_url": "https://world.openfoodfacts.org/product/3017620422003"
}
```

- Missing scalars are `null`; missing list fields are `[]`. Missing does not
  mean "none" — it means the volunteers have not entered it.
- `name` and `ingredients_text` fall back through `*_en` and other language
  fields when the main field is empty. Numeric strings, comma decimals and
  whitespace are parsed defensively.
- `nutriscore_grade` is only `a`–`e`; `unknown`/`not-applicable` become `null`.
  `nova_group` is only `1`–`4`.
- `nutri_score_data_quality` is derived by the plugin (not an official Open
  Food Facts field): `"complete"` when the seven core per-100g values (energy,
  fat, saturated fat, carbohydrates, sugars, proteins, salt) are all present,
  `"partial"` when some are, `"missing"` when none are; an explicit upstream
  value wins if present.
- Errors: `ToolError` with `reason: "not_found"` for unknown/invalid codes
  Open Food Facts answers with `status: 0`; `"http"`, `"network"`,
  `"too_large"` or `"bad_upstream_response"` for transport failures.

### `food_search`

Arguments: `query` (required), `page` (1–1000, default 1), `limit`
(1–20; omit to use the plugin's `default_search_limit` setting, default 10).

Queries `https://search.openfoodfacts.org/search?q=&page_size=&page=` and
returns `{ok, query, page, limit, count, page_count, results, attribution}`.
Each result is `{barcode, name, brand, quantity, categories, nutriscore_grade,
image_url}` with missing values `null` / `[]`. The service's `count` is capped
at its result window (observed 10000), so treat it as a lower/upper bound, not
an exact catalogue total. Use a result's `barcode` with `food_product` when full
ingredients/nutrition are needed.

## CLI

```text
eva food status [--json]
eva food product BARCODE [--json]
eva food search QUERY [--page N] [--limit N] [--json]
```

CLI failures exit `1` with `✗ …` on stderr-style text; success exits `0`.
`eva food product` prints a readable summary (or JSON with `--json`).

## Licence and Attribution

- **Open Food Facts data is ODbL 1.0** (Open Database License): when presenting
  product data, attribute "Open Food Facts — https://world.openfoodfacts.org"
  and its contributors; derived databases must be shared alike.
- **Images are CC BY-SA**: attribution and share-alike required if reused.
- **Plugin code is MIT.**
- Do not imply Open Food Facts endorses the user's conclusions.

## Medical and Allergen Caveat

Open Food Facts is crowd-sourced: entries can be incomplete, outdated, wrong or
for a different country/recipe version. **The package label is authoritative.**
Never tell a user a product is safe or unsafe for an allergy, intolerance,
pregnancy, medication interaction or dietary restriction based solely on
`allergens`, `traces`, `ingredients_text` or nutriments from this API — read the
actual package and, for medical decisions, consult a clinician. Missing
`allergens` means "not recorded", not "none present". Nutri-Score and NOVA are
informational and may lag the current formula/edition.

## Coverage and Quirks

- Coverage varies widely by country, store and category; niche/local products
  and new formulations are often absent or stale. A `not_found` does not prove
  the barcode is invalid — it may simply be unregistered or newer than the
  database.
- Leading zeros matter: pass barcodes exactly as printed (e.g. `01234567` is
  8 digits, not `1234567`).
- Search uses **Search-a-licious** (`search.openfoodfacts.org`). The legacy
  `world.openfoodfacts.org/cgi/search.pl` endpoint is deprecated and answered
  HTTP 503 when probed live on 2027-01-02; do not use it.
- Search hits use tags like `en:peanut-butters` and `["xx:nutella"]`; the
  plugin strips language prefixes and joins brand lists, so report the cleaned
  values.
- Product API returns HTTP 200 with `status: 0` for unknown or invalid codes
  (not always HTTP 404), so check the normalized error rather than the status
  code alone.
- No API key, account or telemetry; requests are live and uncached. Keep call
  frequency modest and prefer one product lookup over repeated searches.

## Verify

```bash
eva food status --json                      # endpoints, limits, timeout, licence
eva food product 3017620422003 --json       # known Nutella record
eva food search "peanut butter" --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/food-facts/tests -q
```

Live probe (2027-01-02): product v2 `fields=` projection returned `status: 1`
for 3017620422003, and Search-a-licious returned HTTP 200 JSON for
`q=nutella`; legacy `cgi/search.pl` returned HTTP 503.
