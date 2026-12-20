# Agent notes

## Release status

- **`2.1.1` is unreleased.** `version` in `pyproject.toml` is bumped, but there is no `v2.1.1` tag, GitHub release
  or Microsoft Store submission yet; `v2.1.0` is the version people have. What it will hold is under `[Unreleased]`
  in `docs/CHANGELOG.md`.
- When `2.1.1` is released ([docs/RELEASING.md](docs/RELEASING.md)), date its CHANGELOG section, add
  `docs/release-notes/RELEASE_NOTES_2.1.1.md`, and update or remove this note so the next agent doesn't carry stale
  status forward.
- The landing page (citygen.chengmarc.com) is not part of a release: Workers Builds deploys `src/` on every push to
  main.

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
5. **SEO.** Optimize the site for search.
6. **Outreach.** Find YouTubers and other content creators who might cover the app, and draft a message to each. The
   agent drafts the contact list and the messages; the user reviews and sends them. Nothing goes out without the
   user's approval.
