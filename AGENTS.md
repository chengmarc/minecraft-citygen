# Agent notes

## Release status

- **`2.1.1` is unreleased.** `version` in `pyproject.toml` is bumped, but there is no `v2.1.1` tag, GitHub release
  or Microsoft Store submission yet; `v2.1.0` is the version people have. What it will hold is under `[Unreleased]`
  in `docs/CHANGELOG.md`.
- When `2.1.1` is released ([docs/RELEASING.md](docs/RELEASING.md)), date its CHANGELOG section, add
  `docs/release-notes/RELEASE_NOTES_2.1.1.md`, and update or remove this note so the next agent doesn't carry stale
  status forward.
- The landing page (citygen.chengmarc.com) is not part of a release: on every push to main, Workers Builds runs
  `python3 packaging/build_site.py` and deploys `dist/site/`.

## To do

In this order; the first two are the big ones.

1. **The layering animation in the app.** Apply the landing page's layering animation (index.html, `src/site/`) to
   the app's window (`src/citygen/gui/static/`).
2. **A visual revamp.** The site currently looks like AI slop. Use real, non-AI images as backgrounds, such as
   in-game screenshots.
3. **Links.** Update the Minecraft Forum and Planet Minecraft pages, and make citygen.chengmarc.com the website
   (home page) on the Microsoft Store listing and everywhere else that links to the app.
4. **Repositioning.** No "Minecraft" in the product name, but the word must be in the short description and the
   site's headers.
5. **SEO.** The basics are done (2026-12-21, below); what depends on the name waits for the repositioning (4).
6. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the
   user's approval.

## SEO

The same research and principles as Home Page OS apply (`../home-page-os/AGENTS.md`, "SEO direction"). The user
prefers discussing direction over a fixed checklist.

### Done on 2026-12-21

- **Language pages.** `packaging/build_site.py` builds `dist/site/` (not in git): the landing page in the app's eight
  languages (`/`, `/zh-CN/`, `/es/`, `/ja/`, `/de/`, `/fr/`, `/pt-BR/`, `/ru/`), each with its words, title,
  description, canonical and `hreflang` in the HTML, plus `sitemap.xml`, and only the landing page's files (this
  replaced `src/.assetsignore`). English is `src/index.html`'s own; the rest is in `src/site/i18n.json`, by the keys
  the page names; a missing key stops the build. The facts under the hero city are words too (`data-*` on
  `.facts`, filled by `site.js` in the page's language). Words were matched to the Store listings in
  `promo/listing/localization/`. On `/ja/`, `word-break: auto-phrase`; Russian uses Модерн / Средневек. because the
  full words don't fit the dropdown.
- `robots.txt` with a `Sitemap:` line, `og:site_name`, a self-hosted link preview (`src/site/og.jpg`, from
  `docs/screenshots/screenshot-1-promo.png`), and structured data: `WebSite`, `SoftwareApplication` (free, Apache-2.0,
  download and Store links, author) and the author's `Person`.

### Waiting for the repositioning (to-do 4)

The product name is the strongest search signal, so title, `h1`, description, `og:site_name` and the structured data's
`name` are left on "MC CityGen" until the new name is chosen. Things to weigh then:

- "CityGen" alone collides with other procedural city generators (t-mw/citygen, Blender's Medieval CityGen, a
  commercial Citygen); people search "Minecraft city generator", so that phrase must be in the description and the
  headers, as to-do 4 says.
- The edge over the competition is "a whole city from your own buildings": Arnis builds real-world cities, mods like
  Lost Cities fill worlds with ready-made ones, AI generators make single builds from prompts.
- A "TheoTown Style Minecraft City Generator" appears on Minecraft Forum under the same thread number as this app's
  post, described as a fork with the same marker blocks. Worth checking with the user.
