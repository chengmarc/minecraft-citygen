# Agent notes

## Release status

A version moves from left to right. Checked on 2027-01-02; update the table at every step.

| Where | 📁 In this folder | 📤 Submitted | 🌍 Public |
|---|---|---|---|
| GitHub release | 2.3.0 | 2.3.0 | 2.3.0 |
| Microsoft Store | 2.3.0 | 2.3.0 | 2.2.0 |

**Before changing what ships in `dist/`** (the installer and the Store package), look at the version in this folder:

- **Released or submitted anywhere:** bump it in `pyproject.toml`, mark the new one as unreleased in the table, and put the
  change under `[Unreleased]` in `releasing/CHANGELOG.md`.
- **Marked unreleased:** don't bump again; add the change to its notes.

Never rebuild a released version's package from changed code under the same number.

The website (citygen.chengmarc.com) isn't part of a release and needs no bump: every push to main publishes it, as Workers
Builds runs `python3 packaging/build_site.py` and deploys `dist/site/`.

## To do

In this order.

1. **Links.** [pages.md](promo/social/pages.md) has our pages and the posts, with what's next for each. Posts are only in
   English, Chinese and French, which the user can review; other languages are left for later. Left: MineBBS, 苦力怕论坛 and
   Minecraft.fr, in review on 2027-01-02. They're in the website's footer already, by the user's decision. Once public, add
   each to `sameAs`.
2. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the user's
   approval.

Paused by the user: maps and videos (`promo/social/content.md`). Decided by the user: the sample world isn't offered as a
download.

## Where things are

Some of these aren't where you'd expect, on purpose: don't move them.

| Folder               | What's in it                                                                                                    | Careful                                                                                                                      |
| -------------------- | --------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `releasing/`         | The changelog, the release guide and the release notes                                                          | Not in `docs/`                                                                                                               |
| `src/citygen/`       | The app                                                                                                         | What it writes when run from a checkout is in its `appdata/`, not at the root                                                |
| `src/shared/`        | What the app and the website both use                                                                           | A change shows in both                                                                                                       |
| `src/site/`          | The website: two pages in English, and their `scripts/`, styles and words. The build writes the other languages | A file's place is its web address. Built only from `src/`, never from `promo/`                                               |
| `src/site/assets/`   | Pictures, fonts and data only the website shows                                                                 | Can change freely                                                                                                            |
| `src/site/embedded/` | What other sites show: the posts' pictures, signatures, badges, the icon and the README's screenshots           | An edit changes them there too. If one moves, its old address goes in `src/site/_redirects`: make the file, there's none now |
| `promo/social/`      | Our pages and posts, how to write them, and each site's account and text                                        | The maps and videos in `content.md` aren't adverts: people enjoy them without the app                                        |
| `promo/listing/`     | The Store listing                                                                                               | `PRIVACY.md` can't move: the listing links to it                                                                             |
| `promo/generator/`   | What draws the images. `shared/` has the recorded cities                                                        | The website's buildings are made from those cities too                                                                       |
| `promo/out/`         | Images to upload by hand                                                                                        | Not in git: `render.py` makes them again                                                                                     |

How to release, and how to change each part of the website or the images, is in [releasing/README.md](releasing/README.md).

## Names and words

- **The app is "MC CityGen",** never "Minecraft CityGen". On the website and GitHub, what it is follows: "MC CityGen -
  Minecraft City Generator".
- **In the app, its Store listing and the Store's images, the game is "MC" only.** The Store has turned down submissions with
  its name ([microsoft.md](promo/listing/microsoft.md)), and a test keeps it out.
- **Before writing any text or picture that presents the app,** read [voices.md](promo/social/voices.md): what follows the
  name, and how the text sounds, depends on who reads it.
- **Usernames** are `minecraft-citygen`, like the repository, or the nearest a site allows: a handle, not the brand.
- **Languages** are always listed in this order, the user's: English, Spanish, French, Portuguese,
  German, Russian, Chinese, Japanese. The app's menu follows `LANGUAGES` in `src/citygen/gui/static/text.js`, and
  a test keeps the website's, the Store package's and the Store images' lists the same.

## SEO

The user prefers discussing direction over a fixed checklist.

- **Stand out by what others using AI can't copy,** not by volume: the app, and the cities made with it.
- **Few, genuinely useful pages.** Google penalizes mass-made "X vs Y" and "alternatives" pages, and pages for every variant of a
  search.
- **Skip** `llms.txt` and FAQ markup, which do nothing on Google now, the keywords meta tag, and made-up ratings.
- **Measure, then change:** decide from Search Console's data rather than guessing.
- "CityGen" alone collides with other procedural city generators (t-mw/citygen, Blender's Medieval CityGen, a commercial
  Citygen), so the titles and the landing page's headline say Minecraft.
- **The search to win is "Minecraft City Generator",** where Arnis is first (2027-01-02) with one page of its own for it. Ours is
  the landing page: its title, headline and the heading over its numbers say the phrase. Don't make a second page for it.
- The edge over the competition is "a whole city from your own buildings": Arnis builds real-world cities, mods like
  Lost Cities fill worlds with ready-made ones, AI generators make single builds from prompts.
- A "TheoTown Style Minecraft City Generator" appears on Minecraft Forum under the same thread number as this app's
  post, described as a fork with the same marker blocks. Worth checking with the user.
