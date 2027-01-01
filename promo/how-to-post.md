# How to post

Registering, posting and updating. What's particular to one site is in its file in [sites/](sites/).

## Registering

1. **Username:** `minecraft-citygen`, like the repository. Where a hyphen isn't allowed, `minecraft_citygen`. Where the name can't
   have "minecraft" in it, `mc-citygen`. The brand in the profile and the posts is still MC CityGen.
2. **Password manager:** save the site, username, email and password as "MC CityGen - *site*". This repository is public, so the
   last two never go in it.
3. **Profile:** the app's icon, the website's address in that language, and the [signature](#signatures).
4. **Here:** a file in `sites/`, named `<language>-<site>.md`, with the same sections as the others, and a row in
   [pages-and-posts.md](pages-and-posts.md) or [maps-and-videos.md](../content/maps-and-videos.md) for what's posted.

## Posting about the tool

- **Read the site's rules first**, and write them down in its file.
- **One post per site**, edited for each version.
- **Look:** [苦力怕论坛's](sites/zh-klpbbs.md) is the model: a header, a table of facts, plain headings, a diagram and real
  screenshots.
- **Tone:** release notes. What it is, how it's used, its limits. No slogans, and a "city builder" rather than a "generator".
- **Links:** only to [our three pages](pages-and-posts.md#our-pages), never from one community to another.
- **Once it's public:** add it to the footer and `sameAs` in `src/site/index.html`.

## Posting content

- **The city is the subject.** MC CityGen is one line at the end, with the website's address.
- **A new post for each piece.** Only its link is kept here, not its text.
- **A world to download** goes without `players/`, `session.lock`, `level.dat_old`, and `singleplayer_uuid` in `level.dat`: they
  hold the player's ID.

## On a new version

1. Upload the released installer to [VirusTotal](https://www.virustotal.com). The scan's address is
   `https://www.virustotal.com/gui/file/` and the installer's SHA-256, so it changes every time.
2. If the app looks different, draw the [pictures](#pictures) again.
3. Go down the table in [pages-and-posts.md](pages-and-posts.md), do what each site's file says under "On a new version", and update
   "Shows".

## Pictures

Posts show them from the website, in `src/site/embedded/posts/` and `src/site/embedded/signatures/`. **Never rename or delete one:** live posts load
it from that address. Replacing one changes every post that shows it.

To change one, edit `post.html` or `signature.html` in `promo/generator/forums/`, run `python promo/generator/render.py forums`, and push
to main.

## Signatures

One image, linked to the website. Pasted once per site and never edited again. Where a site has no BBCode, give it the two
addresses; where it allows no image, the page's only.

**English**

```
[url=https://citygen.chengmarc.com/][img]https://citygen.chengmarc.com/embedded/signatures/signature-en.png[/img][/url]
```

**简体中文**

```
[url=https://citygen.chengmarc.com/zh-CN/][img]https://citygen.chengmarc.com/embedded/signatures/signature-zh.png[/img][/url]
```

**Français**

```
[url=https://citygen.chengmarc.com/fr/][img]https://citygen.chengmarc.com/embedded/signatures/signature-fr.png[/img][/url]
```

There are images for de, es, ja, pt and ru too, not in use.

## Places not in use

Looked up around 2027-01-01.

- **For maps:** [拾木空间](https://www.mcimg.com/), for .litematic, .schematic and worlds;
  [Minecraft Francophone](https://discord.com/invite/mcfr), on Discord; [Minecraft-France](https://www.minecraft-france.fr/), a news
  site to write to. Too quiet: fr-minecraft.net and MCBBS纪念版.
- **Other languages**, left for later, as the user reviews only English, Chinese and French:
  [クラフターズコロニー](https://minecraft-mcworld.com/), [Minecraft-Forum.de](https://www.minecraft-forum.de/),
  [RuBukkit](https://rubukkit.org/), and on Discord
  [Minecraft Brasil](https://discord.com/servers/minecraft-brasil-870126035553902742) and
  [Minecraft RU](https://discord.com/servers/minecraft-ru-855114187751424021). Nothing good was found in Spanish.
