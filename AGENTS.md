# Agent notes

## Release status

A version moves from left to right. Checked on 2027-01-02; update the table at every step.

| Where | 📁 In this folder | 📤 Submitted | 🌍 Public |
|---|---|---|---|
| GitHub release | 2.3.0, unreleased | 2.2.0 | 2.2.0 |
| Microsoft Store | 2.3.0, unreleased | 2.2.0 | 2.2.0 |

- 2.3.0 is in progress: see "To do". Its cities open in MC 26.1 and later. Our texts still say 26.1.2,
  which is true of 2.2.0: change the Store listing and its images with the submission, and the website, badge and posts once it's public.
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

## Where this repo differs from the usual layout

On purpose, so don't move them back:

- `releasing/`, not `docs/`: the changelog, the release guide and the release notes.
- `src/citygen/appdata/`, not at the root: what the app writes when run from a checkout.
- `src/site/embedded/`, not `docs/screenshots/`: the README's pictures, which posts elsewhere show too.
- `promo/social/`, beside the usual `generator/`, `listing/` and `out/`: our pages and posts.

## The `promo/` folder

Everything that presents the app outside it:

- **`social/`:** our pages and posts, how to write and post them, and in `posts/`, each site's account and text.
  `content.md` has our maps and videos, which people enjoy without the app: they aren't adverts, so don't write them as such.
- **`listing/`:** the Store listing.
- **`generator/`:** draws the images, with a folder for each place that has more than one. `shared/cities/` has the recorded cities,
  which the adverts and the website's buildings are made from.

`promo/listing/PRIVACY.md` stays where it is, as the Store listing links to it.

## The website's folders

The website is `src/site/`, with what it shares with the app in `src/shared/`. A file's place in `src/site/` is its web
address: `embedded/posts/top-en.jpg` is at `https://citygen.chengmarc.com/embedded/posts/top-en.jpg`.

- **`index.html`, `tutorial.html`:** the two pages, in English. The build writes the other languages.
- **`scripts/`:** their scripts, styles and words.
- **`assets/`:** pictures, fonts and data only the website shows. They can change freely.
- **`embedded/`:** what other sites show: the posts' pictures, signatures, badges, the README's screenshots and the icon. An
  edit changes them there too. If one moves, its old address goes in `src/site/_redirects`: make the file, there's none now.

Everything in `dist/site/` comes from `src/`, never from `promo/`. How to change each part is in
[releasing/README.md](releasing/README.md#update-the-landing-page).

## Order of languages

Wherever they are listed: English, Spanish, French, Portuguese, German, Russian, Chinese, Japanese (the user's order, as
in Home Page OS and Koi Pond). The app's menu follows `LANGUAGES` in
`src/citygen/gui/static/text.js`; a test keeps the website's, the Store package's and the Store images' lists the same.

## The name

The name is "MC CityGen", never "Minecraft CityGen". On the website and GitHub it's followed by what it is: "MC CityGen -
Minecraft City Generator". The app, its Store listing and the Store's images say "MC" only: the Store has turned down
submissions with the game's name (`promo/listing/microsoft.md`), and a test keeps it out.

What follows the name, and how a text sounds, depends on who reads it: [voices.md](promo/social/voices.md) has the two voices, the
product's and the maker's. Read it before writing any text or picture that presents the app.

Account usernames are the exception: `minecraft-citygen`, like the repository, or the nearest a site allows. A username is a handle, not the brand.

## To do

In this order.

1. **Links.** [pages.md](promo/social/pages.md) has our pages and the posts, with what's next for each. Posts are
   only in English, Chinese and French, which the user can review; other languages are left for later. Left:
   - MineBBS, 苦力怕论坛 and Minecraft.fr: in review on 2027-01-02. Once public, add each to the website's footer
     and `sameAs`;
   - the Store listing's website is still GitHub: make it citygen.chengmarc.com with the next submission.
2. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the user's
   approval.
3. **2.3.0, in progress: roads that come with the app.** The app's part is done: Extract uses the sample world's modern or
   medieval roads, or one's own. The sample world is laid out by style, in four. Left:
   - the sample world's buildings changed, so the same seed makes another city: once it's final, redo the recorded
     cities, the website's buildings (`packaging/site_buildings.py`) and the pictures made from them;
   - the tutorial: only buildings, with roads last, as an advanced step. Every push to main updates the website, so it
     waits for 2.3.0 to be public. The sample world isn't offered as a download there, by the user's decision;
   - the Store's screenshots and the listing's text show the three areas and 26.1.2: redo them with the submission.

Maps and videos (`promo/social/content.md`) are paused by the user.

## SEO

The same research and principles as Home Page OS apply (`../home-page-os/AGENTS.md`, "SEO direction"). The user prefers
discussing direction over a fixed checklist.

- "CityGen" alone collides with other procedural city generators (t-mw/citygen, Blender's Medieval CityGen, a commercial
  Citygen), so the titles and the landing page's headline say Minecraft.
- The edge over the competition is "a whole city from your own buildings": Arnis builds real-world cities, mods like
  Lost Cities fill worlds with ready-made ones, AI generators make single builds from prompts.
- A "TheoTown Style Minecraft City Generator" appears on Minecraft Forum under the same thread number as this app's
  post, described as a fork with the same marker blocks. Worth checking with the user.
