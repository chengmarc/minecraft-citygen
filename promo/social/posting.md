# Posting

## A new site

1. Read its rules, and write them in its file with the date.
2. Register as `minecraft-citygen`. If that's refused: `minecraft_citygen`, then `mc-citygen`. Only the username changes: the
   profile and the posts still say MC CityGen.
3. Set the app's icon, the website in that language, and the signature: copy the code from a site in the same language. If the site
   has no BBCode, give it the image's address and the page's; if it allows no image, only the page's.
4. Add its file in [posts/](posts/), named `<language>-<site>.md`, and a row in [pages.md](pages.md).

This repository is public: no passwords or emails in it.

## A post about the app

One per site: a second one counts as spam, so edit the first. Copy the layout of [the post in Tools](posts/en-minecraft-forum.md#post-in-tools):

1. Download button
2. Where it came from, and a city in the game
3. Included buildings
4. Marking your own
5. Making a city
6. Requirements, with a table of facts if the site has tables
7. Download links
8. What the site's rules ask for, such as a virus scan or a changelog

Write it in the maker's [voice](voices.md). Link only to [our pages](pages.md#our-pages), never to
a post on another site. Once it's public, add it to the
footer and `sameAs` in `src/site/index.html`.

## A map or video

The city is the subject; MC CityGen is one line at the end, with the website. Each piece gets its own post. We keep only its link, not
its text: add a row in [content.md](content.md).

Before sharing a world, remove what holds the player's ID: `players/`, `session.lock`, `level.dat_old`, and `singleplayer_uuid` in
`level.dat`.

## On a new version

1. Scan the installer on [VirusTotal](https://www.virustotal.com). The posts link to one clean scan,
   `https://www.virustotal.com/gui/file-analysis/…`, new every time. If an engine flags the installer, report it as a false positive
   and scan again first.
2. If the app looks different, redraw the pictures.
3. Go down the posts in [pages.md](pages.md#posts): each one's file says what to change. Then update "App version".

## Pictures

Live posts load them from our website: `posts/` and `signatures/` in `src/site/embedded/`. **Never rename or delete one,** even if our new
texts don't use it. Replacing one changes every post that shows it.

To change one: edit `promo/generator/forums/`, run `python promo/generator/render.py forums`, push to main. A new picture has to be online before a post can use
it.
