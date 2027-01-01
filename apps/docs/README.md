# Eva documentation app

The documentation app uses [Fumadocs](https://fumadocs.dev/) with the Next.js
App Router. English content lives in `content/en`, and Simplified Chinese
translations live in `content/zh-Hans`. Public URLs remain under `/docs/` and
`/docs/zh-Hans/`.

This app has its own npm lockfile and is deliberately excluded from the root
product workspaces. Installing Eva does not install the docs toolchain.

For user documentation, start with [installation](content/en/getting-started/installation.md),
the [quickstart](content/en/getting-started/quickstart.mdx) or the
[Simplified Chinese guide](content/zh-Hans/index.mdx).

## Local development

The local site uses `http://localhost:3000/docs`. For a deployment, set
`NEXT_PUBLIC_SITE_URL` to its public origin before building. Omit the
`/docs` path. Eva uses this origin for canonical links and search metadata.

Use Node.js 26 and npm 11.17 or later. Set `NEXT_PUBLIC_ALGOLIA_APP_ID` and
`NEXT_PUBLIC_ALGOLIA_SEARCH_KEY` in your environment or `apps/docs/.env.local`
before starting the server or building. Use a search-only key. Both values
are public in the browser and at `/docs/search-config.json`.

From the repository root, run:

```sh
cd apps/docs
npm ci
npm run dev -- --hostname 127.0.0.1 --port 3031
```

Open <http://127.0.0.1:3031/docs>. To test the production server, stop the
preview, run `npm run build`, then `npm start -- --port 3031`.

The server renders Markdown, `/docs/llms.txt`, `/docs/llms-full.txt` and the
`/docs/mcp` endpoint from the same Fumadocs source as the articles. The
standalone server does not publish the catalog feeds. Use the joined preview
to check Automation Blueprints and other features that read `/docs/api/`.

## Authoring

- Link between documents using relative `.md` or `.mdx` filenames, including
  fragments: `[Profiles](../user-guide/profiles.md)`. This keeps file links
  navigable on GitHub; the compiler resolves them to site routes. Legacy
  extensionless links also resolve relative to the source document, including
  directory index pages. The source link check rejects missing documents.
- Set `description` for an authored summary; otherwise the first prose paragraph
  supplies the page description. Use `seo_title` for an exact browser/social title
  without renaming the visible heading or sidebar. Do not add raw `<head>` blocks.
- Code-fence `title="filename"` captions and localized default callout labels
  are preserved by the compiler; explicit callout titles remain authored.
- Keep stable heading IDs with `## Heading [#stable-id]`, including in translated
  pages. Titled callouts use `:::tip[Title]` followed by their body and `:::`.
- Use ordinary Markdown unless a document needs JSX. Native HTML disclosures
  are supported without converting every file to MDX.
- The dynamic MDX compiler compiles bodies on demand. Register interactive
  components in `src/mdx-components.tsx` rather than importing them inside a
  document.
- Edit `meta.json` in the English content folders to change sidebar order.
  `scripts/generate-skill-docs.py` owns the generated skill folders.
  Translate section names in `src/lib/navigation-data.ts`.
- Untranslated documents fall back to English within the Chinese namespace.
  Section links use verified equivalents in `src/lib/fragment-translations.json`;
  `null` retains the exact English section when the translation omits it. Do not
  invent translated anchors or remove fragments. Check both language versions after changing a heading.
- Use `localizedHref` for Next links and `publicHref` for public assets.
  `src/lib/urls.ts` supplies the `/docs` prefix. Next has no `basePath`.

To refresh generated skill pages and catalogs, run `just docs-generate` at
the repository root. It extracts skill metadata before rebuilding the pages.
The generated install commands use `AkitaLabsInc/eva/skills/<path>` for
built-in skills and `official/<path>` for optional skills. Curated artwork
comes from [the catalog images](public/img/catalog/) on Eva’s `main` branch.

## Python plugin SDK reference

From the repository root, regenerate the reference after changing a public
SDK declaration, a provider contract, or its docstring:

```sh
uv run --no-project --with griffelib==2.4.1 python -IB apps/docs/scripts/generate-sdk-docs.py
uv run --no-project --with griffelib==2.4.1 python -IB apps/docs/scripts/generate-sdk-docs.py --check
```

Add `--offline` after `uv run` to use a cached copy of Griffe. The generator
reads Python source without importing Eva. It uses the modules listed in
`hermes_cli/data/plugin_api.json` and each module's `__all__` or public declarations.

The generator owns `content/en/developer-guide/plugins/sdk/`. Keep the tutorial
in `plugins/sdk-guide.md`. Run `--check` before regeneration to find missing,
stale, or obsolete files without writing anything. Review and remove obsolete
pages by hand.

## Checks

From `apps/docs`, check the source links, translations and production build.
For local checks without live search, use the same public placeholder values
as [Docs Site Checks](../../.github/workflows/docs-site-checks.yml).

```sh
export NEXT_PUBLIC_ALGOLIA_APP_ID=TESTAPP NEXT_PUBLIC_ALGOLIA_SEARCH_KEY=fixture
python3 scripts/check_doc_links.py
node scripts/check-source-links.mjs
npm run typecheck
npm test
npm run build
node --import tsx scripts/check-fragments.mjs
npm run search:sync -- --dry-run
```

From the repository root, use the [test environment](../../CONTRIBUTING.md)
to check the catalog feeds, document syntax and CLI and configuration coverage.

```sh
scripts/run_tests.sh tests/docs_site tests/ci/test_docs_drift.py
```

CI also lints diagrams with `ascii-guard`. Use Mermaid fences or plain lists and
tables instead of ASCII box diagrams.

## Search verification

The search page, dialog and MCP `search` tool query `hermes-docs-fumadocs-v1`
with a locale filter. MCP includes the page title before the section heading.
Run `npm run search:sync -- --dry-run` to build the index without contacting
Algolia. Pull requests run this check. The pinned Pages site keeps its own DocSearch setup.

When a push to `main` changes `apps/docs/content/`, the **Deploy Site** workflow
runs `npm run search:sync -- --publish` in `publish-search`. It replaces the
index for both languages using the latest `main`, even on a rerun. Set the
GitHub Actions variable `NEXT_PUBLIC_ALGOLIA_APP_ID` to the app ID used by the
site. Store `ALGOLIA_WRITE_KEY` as an Actions secret, separate from the public
search key. The job fails if either value is missing. Allow the writer to update
the index and its temporary copies (`hermes-docs-fumadocs-v1_tmp_*`).
After publication, search for a phrase from the changed article and open the result.

Run `node scripts/check-live-search.mjs` to check the deployed index, both
search interfaces and section links in English and Simplified Chinese.
When the public URL serves the pinned Pages build, the monitor checks that
site's search page and DocSearch dialog instead. Set
`PLAYWRIGHT_DIR` to the directory with Playwright and Chromium. To check a
preview, set `DOCS_URL` to its `/docs` URL. Use `--no-browser` for API checks only.

## Publishing and compatibility

The Vercel project builds `apps/docs` with `npm run build:vercel`. The marketing
project owns `microfrontends.json`. For local routing tests, point
`VC_MICROFRONTENDS_CONFIG` to that file before building and starting the server.
The Vercel SDK sets the child asset prefix. Do not copy the parent configuration
into this repository.

The Pages workflow builds the rollback site from a pinned revision. It uses the
current checkout to generate and validate the feeds in `.cache/catalogs`.
Both copies in the Pages export must match those files before publication.
Keep the existing catalog and OAuth URLs available for released clients.

To check a snapshot, copy `skills-index.json` and `plugin-stars.json` from
the [scheduled `skills-index` artifact](../../.github/workflows/skills-index.yml)
into `apps/docs/.cache/catalog-inputs/`. Eva uses the supplied star counts
and has no default hosted copy. An empty star map or a missing timestamp
fails validation. From `apps/docs`, with the checkout’s Python environment
active, run

```sh
node scripts/prepare-catalogs.mjs --input-dir .cache/catalog-inputs
```

It writes `.cache/catalogs` only when all nine feeds pass `scripts/validate-feeds.mjs`.
The index builder, deploy gate, feed check and freshness watchdog share
`scripts/ci/skills-index-policy.json`. Eva refuses skills.sh and ClawHub completely, so the
index builder does not crawl them, and publication removes their rows from a reused snapshot
before generating any feeds, including the `skills-index.json` mirrored for clients.

`public/api` also contains machine-consumed catalogs. The repository retains
`website/static/api/model-catalog.json` for released clients whose fallback URL
uses that raw GitHub path. `scripts/build_model_catalog.py` writes both copies;
keep them byte-identical. The remaining `website/` path is a compatibility
artifact, not a second documentation app.
