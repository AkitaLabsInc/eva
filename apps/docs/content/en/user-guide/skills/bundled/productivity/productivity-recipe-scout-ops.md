---
title: "Recipe Scout Ops — Search meals and cocktails via TheMealDB/TheCocktailDB"
sidebar_label: "Recipe Scout Ops"
description: "Search meals and cocktails via TheMealDB/TheCocktailDB"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Recipe Scout Ops

Search meals and cocktails via TheMealDB/TheCocktailDB.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/recipe-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `recipes`, `cooking`, `cocktails`, `themealdb`, `thecocktaildb`, `food`, `research` |
| Related skills | [`daily-chef`](../../bundled/productivity/productivity-daily-chef.md), [`food-facts-ops`](../../bundled/research/research-food-facts-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Recipe Scout Ops

Recipe and cocktail discovery through the `recipe-scout` plugin: TheMealDB
(meals) and TheCocktailDB (cocktails) public v1 JSON APIs, called with the
shared public test key `1` in the API path.

## When to Use

- The user wants recipe ideas by dish name ("chicken curry", "arrabiata") or by
  an ingredient on hand ("what can I make with chicken breast?").
- A dish or drink needs full ingredients, measures, instructions, category,
  cuisine/glassware or source links — look it up by id with `recipe_detail`.
- The user asks for one random meal or cocktail for inspiration.
- `daily-chef` or a meal-planning workflow needs a real, sourced recipe
  candidate instead of an invented one.
- Building a cocktail menu or checking whether a drink is alcoholic / what glass
  it uses (`alcoholic`, `glass` fields).

Not for: allergen certification, nutrition analysis (use `food-facts-ops`),
medical/dietary advice, or downloading images/video (the plugin only returns
links and never fetches media).

## Tools (toolset `recipe-scout`)

| Tool | Arguments | Returns |
|---|---|---|
| `recipe_status` | none | Sources, bases, public test key + rate-limit notes, limits and timeout; no network |
| `recipe_search` | `query?`, `ingredient?` (at least one), `kind` = `meal`\|`cocktail`\|`all` (default `all`) | `{ok, kind, query?, ingredient?, count, total, truncated, results, note?, attribution}`; each hit `{kind, id, name, category?, area?, alcoholic?, glass?, tags?, image_url?}` |
| `recipe_detail` | `id` (1–12 digits), `kind` = `meal`\|`cocktail` (required) | `{kind, id, name, category?, area?\|alcoholic?, tags?, glass?, instructions, instructions_truncated, ingredients:[{name, measure?}], image_url?, youtube_url?, source_url}` |
| `recipe_random` | `kind` = `meal`\|`cocktail` (default `meal`) | Same detail shape from `random.php` |

- `query` calls `search.php?s=QUERY`; `ingredient` calls `filter.php?i=INGREDIENT`
  (spaces become underscores, e.g. `chicken breast` → `chicken_breast`). With
  `kind=all` both services are queried; meals are listed first.
- Giving both `query` and `ingredient` searches by name and filters client-side to
  records whose ingredient list contains that exact ingredient name
  (case-insensitive, underscores/spaces normalized).
- No matches is not an error: `recipe_search` returns `ok: true`, `count: 0`,
  `results: []` plus a `note`. Unknown ids in `recipe_detail` return a `ToolError`
  with `reason: "not_found"`.
- Failures surface as `ToolError` reasons: `invalid_query`, `invalid_kind`,
  `invalid_id`, `not_found`, `network`, `rate_limited`, `http`, `too_large`,
  `bad_upstream_response`, `invalid_config`.
- Search hits can be summaries. As both providers ask: search/filter to find the
  id, then `recipe_detail(id, kind)` before presenting a full recipe. `kind` is
  required on detail because ids are only unique within each service.

## CLI

```text
eva recipe status [--json]
eva recipe search [QUERY] [--ingredient INGREDIENT] [--kind meal|cocktail|all] [--json]
eva recipe detail ID --kind meal|cocktail [--json]
eva recipe random [--kind meal|cocktail] [--json]
```

Failures exit `1` with `✗ …`; success exits `0`. `--kind` is required for detail.

## Key, Rate Limits and Licence

- **Public test key `1`.** Both providers document the development key `1` in the
  URL path (`.../api/json/v1/1/...`) for development and educational use.
  Publicly released apps, high-volume use and production services should obtain
  the appropriate access from the provider, and the API must not be resold.
  Check https://www.themealdb.com/documentation and
  https://www.thecocktaildb.com/documentation for current terms.
- **No published SLA or numeric rate limit** (checked 2027-01-02): treat the demo
  key as best-effort access. Keep request volume low, do not batch-scrape, and
  back off on HTTP 429 (reported as `rate_limited`). No automatic retry loop is
  built in.
- **Code licence MIT.** Recipe records, instructions and imagery belong to
  TheMealDB / TheCocktailDB and their contributors. When publishing or
  displaying results, credit both sources — e.g. "Recipe data and imagery:
  TheMealDB (https://www.themealdb.com/) and TheCocktailDB
  (https://www.thecocktaildb.com/)."
- **Disclosure.** The plugin uses stdlib `urllib` only over HTTPS to the
  configured bases (default `www.themealdb.com` and `www.thecocktaildb.com`),
  with a timeout (15 s default), a 4 MiB cap and no API-key header, cookies,
  telemetry, subprocesses, local files or media downloads. Configured base URLs
  must be `https://` and include the key segment.

## Kitchen Safety and Allergen Caveats

- **Informational only.** Recipes and ingredient lists are contributor-supplied
  and not food-safety, nutrition, medical or allergen advice. They can be
  incomplete, ambiguous, outdated or wrong. The provider page is authoritative.
- **Allergens:** do not tell a user a dish is safe for an allergy from these
  fields. Records do not certify allergens, cross-contamination, or "may
  contain" status; check every ingredient label and the provider page.
- **Dietary/religious claims:** never infer vegetarian, vegan, halal, gluten-free
  etc. from a name, category, area or `tags`; tags are contributor-supplied and
  not certified.
- **Preserve what the recipe says.** Do not invent missing quantities, silently
  substitute ingredients, or claim a filter hit means the cook has everything —
  read the full recipe first.
- **Cooking and storage:** the APIs provide no cooking temperatures, doneness or
  storage limits. Apply ordinary food-safety practice (and say so when unsure).
- **Alcohol:** cocktail records may be alcoholic. Label them clearly, do not
  encourage excessive or underage drinking, and offer non-alcoholic alternatives
  when useful.
- **Media links:** `image_url` and `youtube_url` are validated `https://` links
  only; they are never fetched or embedded.

## Quirks Worth Knowing

- TheMealDB `strTags` and TheCocktailDB `strTags` are comma-separated strings;
  the plugin splits, trims and de-duplicates them into a list (omitted if empty).
- `filter.php?i=` responses are summaries: cocktail filters return only id, name
  and thumb; meal filters return those plus `strArea` (often null) and
  `strCountry` (not surfaced). Categories/glass/tags appear on name search and
  lookup records.
- Unknown searches/lookups return null lists; an unknown cocktail filter returns
  the string `"no data found"` — both are handled as empty / `not_found`.
- Instructions are bounded at 4000 characters (`instructions_truncated: true`
  with a trailing `…`); open `source_url` for the full text. Search output is
  capped at 200 summaries (`total`/`truncated` report the full count).
- `source_url` links to the provider page:
  `https://www.themealdb.com/meal/{id}` or
  `https://www.thecocktaildb.com/drink/{id}`.

## Verify

```bash
eva recipe status --json
eva recipe search "arrabiata" --kind all --json
eva recipe search --ingredient "chicken breast" --kind meal --json
eva recipe detail 52772 --kind meal --json
eva recipe detail 11007 --kind cocktail --json
eva recipe random --kind meal --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/recipe-scout/tests -q
```

Live probe (2027-01-02): both v1 endpoints returned HTTP 200 JSON —
TheMealDB `search.php?s=Arrabiata` → `{"meals": [...]}` full record;
`lookup.php?i=52772` → Teriyaki Chicken Casserole with 9 ingredient/measure
pairs; `filter.php?i=chicken_breast` → 17 summary rows; `random.php` → one meal.
TheCocktailDB `search.php?s=Margarita` → `{"drinks": [...]}` (6 hits);
`lookup.php?i=11007` → Margarita with 4 ingredient rows (Salt has no measure);
`filter.php?i=Vodka` → `{"drinks": [{"idDrink": "15346", ...}]}`. Stable pages
`https://www.themealdb.com/meal/52772` and
`https://www.thecocktaildb.com/drink/11007` both answered HTTP 200.
