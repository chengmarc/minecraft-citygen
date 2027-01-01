# Social presence

Every account, post and link of MC CityGen, in one place. Start here, and update the row whenever an account is registered
or something is posted.

| To find                                                        | Look in                                 |
| -------------------------------------------------------------- | --------------------------------------- |
| Our website, code and Store listing, and where each is managed | [Our own pages](#our-own-pages)         |
| Where we post, with which account, and what's left to do       | [Communities](#communities)             |
| The text of a post                                             | [posts/](posts/), one file per place: `<language>-<forum>.md`|
| The signature for a forum                                      | [signatures.md](signatures.md)          |
| Passwords and login emails                                     | The password manager, never here        |

## Our own pages

What every post and profile links to.

| Where | Address | Managed in | To do |
|---|---|---|---|
| Website | https://citygen.chengmarc.com | [Cloudflare](https://dash.cloudflare.com/) | |
| GitHub | https://github.com/chengmarc/minecraft-citygen | GitHub, as [chengmarc](https://github.com/chengmarc) | Social preview image |
| Microsoft Store | https://apps.microsoft.com/detail/9NPSMX3TB1T7 | [Partner Center](https://partner.microsoft.com/dashboard) | |

## Communities

One row per place we post: the account, the post and what's left to do. Only in English, 简体中文 and
Français, which the user speaks and can review.

- **Where** links to the site, and to the post itself once it's posted.
- **Account** is the username, linked to its profile. A "?" is for the user to fill in.
- **Status** goes Choose (the site isn't decided), To register, Waiting (for an email, an exam or a moderator), To post, Posted;
  or Skipped.
- **Shows** is the version the post describes.

| Language  | Where                                                                                                                                                                 | Account                                                                        | Status      | Shows          | Text                                                             | To do                                                                                                                                                          |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ----------- | -------------- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| English   | [Minecraft Forum](https://www.minecraftforum.net/forums/mapping-and-modding-java-edition/minecraft-tools/3231254-minecraft-citygen-modular-city-generator)            | minecraft_citygen                                                              | Posted      | 2.2.0          | [en-minecraft-forum-tools.md](posts/en-minecraft-forum-tools.md) |                                                                                                                                                                |
| English   | [Minecraft Forum, in Mods](https://www.minecraftforum.net/forums/mapping-and-modding-java-edition/minecraft-mods/3232595-minecraft-citygen-procedural-city-generator) | minecraft_citygen                                                              | Posted      | 2.2.0          | [en-minecraft-forum-mods.md](posts/en-minecraft-forum-mods.md)   |                                                                                                                                                                |
| English   | [Planet Minecraft](https://www.planetminecraft.com/member/minecraft-citygen/)                                                                                         | [minecraft-citygen](https://www.planetminecraft.com/member/minecraft-citygen/) | Posted      | Always current | [Signature](signatures.md), on the profile                       |                                                                                                                                                                |
| 简体中文      | [MineBBS](https://www.minebbs.com/resources/mc-citygen-minecraft.19632/)                                                                                              | mc-citygen                                                                     | Waiting     | 2.2.0          | [zh-minebbs.md](posts/zh-minebbs.md)                             | In review since 2027-01-01. Once public: copy the text as posted into its file                                                                                 |
| 简体中文      | [苦力怕论坛](https://klpbbs.com/thread-176757-1-1.html)                                                                                                                    | mc-citygen                                                                     | Waiting     | 2.2.0          | [zh-klpbbs.md](posts/zh-klpbbs.md)                               | Posted 2027-01-01, not public yet. Once it is, check the table and pictures, and take the verification code out of the GitHub description if the 认证 is through |
| Français  | [Minecraft.fr](https://minecraft.fr/forum/threads/278296/)                                                                                                            | minecraft-citygen                                                              | Waiting     | 2.2.0          | [fr-minecraft-fr.md](posts/fr-minecraft-fr.md)                   | Posted 2027-01-01, not in the public list yet. Every release: new scan link and changelog entry                                                                |

### Where each field is

What each site lets us fill in, and what's there now. Recorded as each account is set up.

**Minecraft Forum**, 2027-01-01

| Field | What's there |
|---|---|
| Username | `minecraft_citygen` |
| Avatar | The app's icon |
| Contact methods: website URL | https://citygen.chengmarc.com |
| Signature | To do: the English [signature](signatures.md) |

**苦力怕论坛**, 2027-01-01

| Field | What goes there |
|---|---|
| 用户名 | `mc-citygen` |
| 代表作 | MC CityGen |
| 个人签名 | The Chinese [signature](signatures.md), or a text link: its editor has buttons for bold, color and links, none for images |
| 时区 | The user's own |

**Planet Minecraft**, 2027-01-01

| Field | What's there |
|---|---|
| Username | `minecraft-citygen` |
| User photo | The app's icon |
| User banner | The default screenshot |
| Custom status | MC CityGen Showcase account |
| Links and social media | citygen.chengmarc.com; the other fields are blank |
| About page | The English [signature](signatures.md) |
| Post signature | The same. It isn't synced with the About page: if the line itself changes, change both |

### Registering an account

1. **Username:** `minecraft-citygen`, like the repository. Where a hyphen isn't allowed, `minecraft_citygen`. Where
   the name can't have "minecraft" in it, as on MineBBS, `mc-citygen`. The brand in the profile and the posts is still MC CityGen.
2. **Password manager:** save the site, username, email and password as "MC CityGen - *site*". This repository is public, so
   none of the last two go in it.
3. **Profile:** the website's address in that language, and the [signature](signatures.md) if the site has them.
4. **Here:** fill in the account and the status.
5. **Website:** once the post is up, add it to the footer and `sameAs` in `src/site/index.html`, the only place that lists
   them all.

### Posting

- **Read the site's rules first**, on promoting your own project.
- **One post per site.** Minecraft Forum and Planet Minecraft count repeated posts as spam. For a new version, edit the post and
  reply to it.
- **Look:** [zh-klpbbs.md](posts/zh-klpbbs.md) is the model: a header, a table of facts, plain headings, a diagram and real
  screenshots, in the plain tone of release notes. No slogans. The English posts have the pictures but still need its tone.
- **Pictures:** from `src/site/posts/`, made by `promo/generator/render.py --no-store`. Replacing one changes every post that
  shows it; never rename or delete one.
- **Text:** `posts/<language>-<forum>.md`, a file of its own for each place, in the markup it takes.
- **Links:** only to our own three pages: the website, the Store and GitHub. Never from one community to another.
- **Signature:** the one image, linked to the website: [signatures.md](signatures.md). Pasted once, never edited again.

### What's known about them, 2026-12-27

- **简体中文:** both are busy, with posts from the same day, and have a software section. MineBBS had 297,446 members and has
  an entry exam; 苦力怕论坛 had 2.37 million.
  MineBBS's [rules](https://www.minebbs.com/help/content/), read on 2027-01-01: software goes in the resource center, not in a
  forum post; the title is "name - short description"; files over 30 MB should be external links.
  苦力怕论坛's rules ([site](https://klpbbs.com/thread-65605-1-1.html), [section](https://klpbbs.com/thread-92493-1-1.html)), read on
  2027-01-01: say what AI made or helped with; a virus scan link, as the installer isn't built by CI; a download with no sign-up;
  a title like "[MC version] name (version) —— what it does"; say it's original.
- **Français:** Minecraft.fr's forum is at minecraft.fr/forum, was forum.minecraft.fr, and was active on 2027-01-01. Its section for
  tools, Outils et Logiciels, had 70 threads, the last from 2026-12-22. Its threads, the rules included, block automated
  reading.

Places to share a city as a map, like Planet Minecraft, looked up on 2027-01-01. Nothing is posted there yet:

| Language | Where | What's known |
|---|---|---|
| 简体中文 | [苦力怕论坛, JE地图](https://klpbbs.com/forum-139-1.html) | Replies the same day. Has city maps, one generated from OpenStreetMap |
| 简体中文 | [MineBBS, Java地图](https://www.minebbs.com/resources/categories/68/) | 514 maps, mostly to play |
| 简体中文 | [拾木空间](https://www.mcimg.com/), was 投影工坊 | For .litematic, .schematic and worlds. Needs JavaScript, so its activity and .schem support aren't checked |
| Français | [Minecraft.fr, Maps](https://minecraft.fr/forum/forums/maps.8/) | Its description names cities. Slow: about one new map a month. Has pinned rules |
| Français | [Minecraft Francophone](https://discord.com/invite/mcfr), on Discord | Has channels for builds, by its listing |
| Français | [Minecraft-France](https://www.minecraft-france.fr/) | A news site with Maps and Tools pages: to write to, not to post on |

Skipped: fr-minecraft.net, whose last map is from 2022, and MCBBS纪念版, which is quiet.

The other languages, left for later:

- **日本語:** [クラフターズコロニー](https://minecraft-mcworld.com/), active the same day, but it has no section for tools: things are shared by uploading them to a category.
- **Português, Русский:** [Minecraft Brasil](https://discord.com/servers/minecraft-brasil-870126035553902742) and
  [Minecraft RU](https://discord.com/servers/minecraft-ru-855114187751424021) on Discord, about 137,000 and 123,000 members by their own listing. No forum in Portuguese was found. [RuBukkit](https://rubukkit.org/)
  blocks automated reading, so open it to see if it's active.
- **Deutsch:** [Minecraft-Forum.de](https://www.minecraft-forum.de/) blocks automated reading too.
- **Español:** nothing good found: mcers.es announced it's closing, and 3DJuegos' forums are gone.
