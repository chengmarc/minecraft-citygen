# Agent notes

## Release status

A version moves from left to right. Checked on 2026-12-27; update the table at every step.

| Where | 📁 In this folder | 📤 Submitted | 🌍 Public |
|---|---|---|---|
| GitHub release | 2.2.0, unreleased | 2.1.0 | 2.1.0 |
| Microsoft Store | 2.2.0, unreleased | 2.1.0 | 2.1.0 |

- What 2.2.0 holds is under `[Unreleased]` in `releasing/CHANGELOG.md`. No 2.2.0 package is built in `dist/` yet.
- To release it, follow [releasing/README.md](releasing/README.md): date its CHANGELOG section and add
  `releasing/release-notes/2.2.0.md`.
- The landing page (citygen.chengmarc.com) is not part of a release: on every push to main, Workers Builds runs `python3
  packaging/build_site.py` and deploys `dist/site/`.

## When the release package changes

If a change alters what ships in `dist/` (the installer and the Store package) and the current version has already been
released or submitted to a store:

1. Bump the version, in `pyproject.toml`.
2. Mark the new version as unreleased, in the table above, with the change under `[Unreleased]` in
   `releasing/CHANGELOG.md`.

If the current version is already marked unreleased, don't bump again; add the change to its notes. `dist/site/` is the
website, not a release: a change only there needs no bump. Never rebuild a released version's package from changed code
under the same number.

## To do

In this order; the first two are the big ones.

1. **The layering animation in the app.** Done on 2026-12-26: the city goes up on the Build tab as it's built.
2. **A visual revamp.** Done on 2026-12-27: the pages stand on full-size pictures taken in the
   game (`src/site/photos/`), and the drawn sky, dirt and stone are gone.
   The first screen is the city going up in front of a slide show; the second, one building becoming a city; the
   third, two pictures of a medieval city, for another style.
3. **Links.** Update the Minecraft Forum and Planet Minecraft pages, and make citygen.chengmarc.com the website (home
   page) on the Microsoft Store listing and everywhere else that links to the app.
4. **Repositioning.** No "Minecraft" in the product name, but the word must be in the short description and the site's
   headers.
5. **SEO.** The basics are done (2026-12-21, below); what depends on the name waits for the repositioning (4).
6. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the user's
   approval.

## SEO

The same research and principles as Home Page OS apply (`../home-page-os/AGENTS.md`, "SEO direction"). The user prefers
discussing direction over a fixed checklist.

### Done on 2026-12-21

- **Language pages.** `packaging/build_site.py` builds `dist/site/` (not in git): the landing page in the app's eight
  languages (`/`, `/zh-CN/`, `/es/`, `/ja/`, `/de/`, `/fr/`, `/pt-BR/`, `/ru/`), each with its words, title,
  description, canonical and `hreflang` in the HTML, plus `sitemap.xml`, and only the landing page's files (this
  replaced `src/.assetsignore`). English is `src/site/index.html`'s own; the rest is in `src/site/i18n.json`, by the
  keys the page names; a missing key stops the build. The facts under the hero city are words too (`data-*` on `.facts`,
  filled by `site.js` in the page's language). Words were matched to the Store listings in
  `promo/listing/localization/`. On `/ja/`, `word-break: auto-phrase`; Russian uses Модерн / Средневек. because the full
  words don't fit the dropdown.
- `robots.txt` with a `Sitemap:` line, `og:site_name`, a self-hosted link preview (the first of
  `src/site/screenshots/`), and structured data: `WebSite`, `SoftwareApplication` (free, Apache-2.0, download and Store
  links, author) and the author's `Person`.

### Waiting for the repositioning (to-do 4)

The product name is the strongest search signal, so title, `h1`, description, `og:site_name` and the structured data's
`name` are left on "MC CityGen" until the new name is chosen. Things to weigh then:

- "CityGen" alone collides with other procedural city generators (t-mw/citygen, Blender's Medieval CityGen, a commercial
  Citygen); people search "Minecraft city generator", so that phrase must be in the description and the headers, as
  to-do 4 says.
- The edge over the competition is "a whole city from your own buildings": Arnis builds real-world cities, mods like
  Lost Cities fill worlds with ready-made ones, AI generators make single builds from prompts.
- A "TheoTown Style Minecraft City Generator" appears on Minecraft Forum under the same thread number as this app's
  post, described as a fork with the same marker blocks. Worth checking with the user.
