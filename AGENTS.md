# Agent notes

## Release status

A version moves from left to right. Checked on 2026-12-27; update the table at every step.

| Where | 📁 In this folder | 📤 Submitted | 🌍 Public |
|---|---|---|---|
| GitHub release | 2.2.0 | 2.2.0 | 2.2.0 |
| Microsoft Store | 2.2.0 | 2.2.0 | 2.1.0 |

- 2.2.0 was submitted to the Store on 2026-12-27 and is in certification.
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

## Advertising and content

Kept apart, in two folders:

- **`promo/` is advertising:** anything that gets people to use the app. Our pages and posts, each site's account and text, the
  Store listing, and `generator/`, which draws the images, with a folder for each place they go.
- **`content/` is what people enjoy as it is**, without the app: maps and videos, and `cities/`, the recorded cities. The
  adverts and the website take their pictures from those.

The posts' pictures, signatures and badges are in `src/site/embedded/`: other sites show them, so an edit changes them there
too. If one moves, its old address goes in `src/site/_redirects`.
`promo/listing/PRIVACY.md` stays where it is, as the Store listing links to it.

## The name

The name is "MC CityGen", never "Minecraft CityGen". On the website and GitHub it's followed by what it is: "MC CityGen -
Minecraft City Generator". The app, its Store listing and the Store's images say "MC" only: the Store has turned down
submissions with the game's name (`promo/listing/microsoft.md`), and a test keeps it out.

Account usernames are the exception: `minecraft-citygen`, like the repository, or the nearest a site allows. A username is a handle, not the brand.

## To do

In this order.

1. **Links.** Update the Minecraft Forum and Planet Minecraft pages, with the name above, and make citygen.chengmarc.com
   the website (home page) on the Microsoft Store listing and everywhere else that links to the app.
   [pages-and-posts.md](promo/pages-and-posts.md) has our pages and the posts. Posts are only in English, Chinese and
   French, which the user can review; other languages are left for later.
2. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the user's
   approval.

## SEO

The same research and principles as Home Page OS apply (`../home-page-os/AGENTS.md`, "SEO direction"). The user prefers
discussing direction over a fixed checklist.

- "CityGen" alone collides with other procedural city generators (t-mw/citygen, Blender's Medieval CityGen, a commercial
  Citygen), so the titles and the landing page's headline say Minecraft.
- The edge over the competition is "a whole city from your own buildings": Arnis builds real-world cities, mods like
  Lost Cities fill worlds with ready-made ones, AI generators make single builds from prompts.
- A "TheoTown Style Minecraft City Generator" appears on Minecraft Forum under the same thread number as this app's
  post, described as a fork with the same marker blocks. Worth checking with the user.
