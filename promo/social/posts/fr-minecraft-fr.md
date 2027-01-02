# Minecraft.fr

XenForo BBCode. Threads block automated reading: ask the user what one says.

- **Username:** `minecraft-citygen`
- **To do:** the signature. The spam filter refused it on the new account; try again once the post is public
- **New version:** change the version in the table and the [virus scan](../posting.md#on-a-new-version) link, and add to the changelog

## Rules

From [Outils et Logiciels](https://minecraft.fr/forum/threads/85296/), read on 2027-01-01. A post that misses one is deleted.

- Title: `[Type] Subject - Name (Platform)`. Type: Web, Logiciel, WIP or Portable
- Screenshots, a download link, every feature in detail, a virus scan
- A changelog at the bottom
- No poll

Cities go in [Maps](https://minecraft.fr/forum/forums/maps.8/). Nobody has read its pinned rules yet: do that
first. It gets about one map a month.

## Signature

```text
[url=https://citygen.chengmarc.com/fr/][img]https://citygen.chengmarc.com/embedded/signatures/signature-fr.png[/img][/url]
```

## Post

```text
[Logiciel] Map - MC CityGen, créateur de villes modulaire (Windows)
```

```text
[CENTER][URL=https://github.com/chengmarc/minecraft-citygen/releases/latest/download/MC.CityGen-setup.exe][IMG]https://citygen.chengmarc.com/embedded/posts/download-fr.png[/IMG][/URL][/CENTER]

Au départ, j’avais beaucoup de constructions éparpillées dans un monde superplat, et je voulais les organiser. C’est devenu MC CityGen, un logiciel Windows qui lit les bâtiments marqués dans un monde et en place des copies le long d’un réseau de rues. Voici une des villes, à hauteur de rue :

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/street.jpg[/IMG][/CENTER]

[HEADING=2]Bâtiments fournis[/HEADING]

Un monde d’exemple est fourni, avec un set moderne et un set médiéval que j’ai construits. Vous pouvez donc faire une ville avant de marquer quoi que ce soit : les zones du set moderne sont déjà choisies, celles du set médiéval se délimitent sur la carte. Cette ville-ci est faite avec le set médiéval :

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/castle.jpg[/IMG] [IMG]https://citygen.chengmarc.com/embedded/posts/village.jpg[/IMG][/CENTER]

[HEADING=2]Marquer vos bâtiments[/HEADING]

Chaque bâtiment se marque avec trois blocs : l’or en bas, au coin sud-est, le diamant en haut, au coin nord-ouest, et l’émeraude à côté de l’or, au niveau de la rue. Ces blocs sont retirés de la ville, y compris ceux qui servent de décoration dans le bâtiment. Un bâtiment mal marqué est laissé de côté.

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/how-fr.jpg[/IMG][/CENTER]

Une tour peut être marquée en trois parties. Celle du milieu se répète, et la même tour apparaît ainsi à plusieurs hauteurs.

[HEADING=2]Faire une ville[/HEADING]

Ensuite, vous ouvrez le monde dans le logiciel et vous délimitez sur la carte les zones des maisons et des monuments. Les routes sont fournies, modernes ou médiévales. « Extraire » relève les bâtiments, puis le plan d’une ville s’affiche. « Aperçu » en dessine un autre. Vous pouvez régler la taille, de 360 × 360 à 1080 × 1080 blocs, la densité des rues, l’espacement des avenues, des rues et des monuments, les virages, les carrefours en T et la variété des maisons.

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/app-fr.jpg[/IMG][/CENTER]

« Construire » donne un monde à copier dans vos sauvegardes, un fichier .schem à coller avec WorldEdit et une image de la ville. Les villes s’ouvrent dans Java Edition 26.1 ou plus récent.

[HEADING=2]Configuration et limites[/HEADING]

Pour utiliser vos propres bâtiments, il y a deux choses à savoir avant de commencer. La façade doit être orientée au sud, sinon le bâtiment tourne le dos à la rue. Et le monde doit avoir été enregistré en 1.18 ou plus récent. Vous pouvez aussi utiliser vos propres routes, mais il en faut 15 morceaux marqués : le [URL=https://citygen.chengmarc.com/fr/tutorial/]tutoriel[/URL] en donne la liste.

[TABLE]
[TR][TD][B]Type[/B][/TD][TD]Logiciel gratuit, open source (Apache 2.0)[/TD][/TR]
[TR][TD][B]Version[/B][/TD][TD]2.3.0[/TD][/TR]
[TR][TD][B]Système[/B][/TD][TD]Windows 10 ou 11, 64 bits[/TD][/TR]
[TR][TD][B]Minecraft[/B][/TD][TD]Java Edition 26.1 ou plus récent pour ouvrir les villes[/TD][/TR]
[TR][TD][B]Langues[/B][/TD][TD]Français et sept autres[/TD][/TR]
[/TABLE]

[HEADING=2]Téléchargement[/HEADING]

Téléchargement : [URL=https://github.com/chengmarc/minecraft-citygen/releases/latest]GitHub[/URL] ou [URL=https://apps.microsoft.com/detail/9NPSMX3TB1T7]Microsoft Store[/URL]. Le [URL=https://github.com/chengmarc/minecraft-citygen]code source[/URL] est sur GitHub, sous licence Apache 2.0.

Si vous faites une ville avec vos propres bâtiments, postez une capture d’écran ici. Pour un bug, indiquez aussi la version du logiciel.

[HEADING=2]Informations[/HEADING]

[B]Analyse antivirus :[/B] [URL=https://www.virustotal.com/gui/file/f680aa2f590bacab479e64f03043b28e23b0442a5f30c71b8543c255d9344b3f]VirusTotal[/URL]

[HEADING=2]Historique des versions[/HEADING]

[B]2.3.0[/B] (janvier 2027)
[LIST]
[*]Routes fournies, modernes ou médiévales : il ne reste que les bâtiments à marquer
[*]Plusieurs zones possibles sur la carte, et des maisons ou des monuments suffisent
[*]Monde d’exemple réorganisé par style
[*]Les villes s’ouvrent à partir de Minecraft 26.1
[/LIST]
[B]2.2.0[/B] (27 décembre 2026)
[LIST]
[*]Deux étapes au lieu de trois : Extraire, puis Construire
[*]Le plan de la ville s’affiche avant la construction, et on la voit s’élever pendant celle-ci
[*]Les mondes présents sur le PC sont trouvés automatiquement
[*]Carte du monde environ 40 fois plus rapide, pour les mondes créés depuis Minecraft 1.2
[*]Prise en charge de Minecraft 26.3, 26.4 et 26.4.1
[/LIST]
[B]2.1.0[/B] (31 octobre 2026)
[LIST]
[*]Interface en huit langues, dont le français
[/LIST]
[B]2.0.0[/B] (25 octobre 2026)
[LIST]
[*]Nouvelle interface
[/LIST]

[SIZE=2]Ce logiciel n’est pas un produit Minecraft officiel. Il n’est ni approuvé par Mojang ou Microsoft, ni associé à eux.[/SIZE]
```
