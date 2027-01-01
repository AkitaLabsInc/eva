---
title: "Daily Chef — Recipe ideas from what's on hand, tonight and this week"
sidebar_label: "Daily Chef"
description: "Recipe ideas from what's on hand, tonight and this week"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Daily Chef

Recipe ideas from what's on hand, tonight and this week.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/daily-chef` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Cooking`, `Recipes`, `Meal Planning`, `Kitchen`, `Food` |
| Related skills | [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Daily Chef Skill

Answer the nightly "what's for dinner?" from what is actually on hand: read the fridge/pantry
list the user gives (or the photo), propose two or three real options ranked by effort and
missing-ingredient count, then write the chosen one as a proper recipe with timings, swaps
and safety notes. It plans around the cook's equipment and appetite; it never invents
ingredients that are not there.

## When to Use

- "What's for dinner with this stuff?" (list or fridge photo)
- Weekly meal plan from on-hand stock.
- "Use up these leftovers before they turn."

## Prerequisites

- `vision_analyze` for fridge/pantry photos; `write_file` for a saved weekly plan.
- `web_search` / `web_extract` only when a specific technique or a well-known recipe's
  proportions need a sourced check.

## How to Run

Inventory honestly → 2–3 options ranked → pick → recipe card. Leftovers turn into tomorrow's
lunch plan when sensible.

## Quick Reference

| Piece | Rule |
|---|---|
| Inventory | only what the user/photo shows; unknowns asked once |
| Options | missing-ingredient count stated per option |
| Recipe | servings, timings, swaps, food-safety note |

## Procedure

1. **Inventory.** From the list or photo: proteins, produce (with urgency), staples, dairy,
   freezer items. Anything ambiguous gets one clarifying question, not a confident guess.
2. **Offer options.** Two or three dishes the inventory genuinely supports, ranked by
   effort/time and shortfall (0–2 missing items max for the top pick). Leftovers-expire-first
   dishes lead when relevant.
3. **Pick and card it.** The chosen dish as a recipe: serves, active/passive time, ingredients
   with the on-hand quantities matched, sequenced steps, and the cheap swaps (butter↔oil,
   herb↔spice already in the cupboard).
4. **Safety pass.** Cooking temperatures for meats as sourced general guidance, leftover
   storage windows, raw/cooked separation — brief, factual, no scare-mongering. Allergies the
   user states are hard constraints applied everywhere.
5. **Weekly variant.** On ask: a 5-night plan reusing ingredients across nights (one protein,
   three meals), with a single consolidated short shopping list at the end.
6. **Leftovers line.** Where sensible, tomorrow's lunch from tonight's surplus, named so food
   waste drops measurably.

## Pitfalls

- Invented inventory ("you must have garlic") is how plans fail at 6 pm; unknowns stay unknown.
- Recipe quantities from memory for baking are risky; source or scale carefully and say so.
- Dietary constraints (allergy, halal, vegetarian) are constraints, not preferences to waive.
- Portion honesty: "serves 4" scaled from a photo is an estimate and is labelled one.

## Verification

- Every ingredient in the recipe traces to the inventory or the stated shortfall list, timings
  sum sanely, and allergy constraints are visibly applied.
