# 苦力怕论坛

Discuz BBCode: it has no headings, so use `[size=5][b]`.

- **Username:** `mc-citygen`
- **Set:** 代表作, as MC CityGen
- **To do:** 个人签名. The editor has no image button, so it may have to be a text link
- **Waiting for:** 团队认证. Keep its code, `KLP-4D10FB5B`, in the GitHub repository's description until it's through
- **New version:** change the version in the title and the table, and the [virus scan](../posting.md#on-a-new-version) link

## Rules

From the [site](https://klpbbs.com/thread-65605-1-1.html) and [软件资源](https://klpbbs.com/thread-92493-1-1.html), read on 2027-01-01.

- Title: `[MC version] name (version) —— what it does`
- Say it's original, and what AI helped with
- A virus scan, as the installer isn't built by CI, and a download with no sign-up

Cities go in [JE地图](https://klpbbs.com/forum-139-1.html). Its rules need signing in; approval took 9 days for one map.

## Signature

```text
[url=https://citygen.chengmarc.com/zh-CN/][img]https://citygen.chengmarc.com/embedded/signatures/signature-zh.png[/img][/url]
```

## Post

In 软件资源, as 辅助软件.

```text
[Java 26.1.2+] MC CityGen (2.2.0) —— 模块化城市搭建工具
```

```text
[align=center][url=https://github.com/chengmarc/minecraft-citygen/releases/latest/download/MC.CityGen-setup.exe][img]https://citygen.chengmarc.com/embedded/posts/download-zh.png[/img][/url][/align]

我在超平坦存档里建过很多建筑，东一栋西一栋，想整理一下，后来就有了 MC CityGen。这是一个 Windows 软件，会读取存档里标记好的建筑，排出路网，再把建筑复制到街道两边，拼成一座城市。先放一张城里的街景：

[align=center][img]https://citygen.chengmarc.com/embedded/posts/street.jpg[/img][/align]

[size=5][b]自带建筑[/b][/size]

软件里有一个示例存档，现代和中世纪两套建筑都是我自己建的，没做标记之前也能先拼一座城市看看。现代那套的区域已经选好了，中世纪那套要在地图上框选一下。下面这座小镇用的就是中世纪那套：

[align=center][img]https://citygen.chengmarc.com/embedded/posts/castle.jpg[/img] [img]https://citygen.chengmarc.com/embedded/posts/village.jpg[/img][/align]

[size=5][b]标记自己的建筑[/b][/size]

每栋建筑用三个方块标记：金块放在东南角最底下，钻石块放在西北角最高处，绿宝石块紧挨着金块，和路面一样高。这三种方块最后都会清掉，建筑里拿来做装饰的也会一起清掉。标错的建筑会被跳过。

[align=center][img]https://citygen.chengmarc.com/embedded/posts/how-zh.jpg[/img][/align]

高楼可以分成底部、中段、顶部三段来标记，中段会重复，所以同一栋楼在城里会有几种高度。

[size=5][b]生成城市[/b][/size]

标记完在软件里打开存档，在地图上框选道路、房屋和地标的区域，点“提取”，就能看到城市的平面图。点“预览”会换一张。城市大小从 360 × 360 到 1080 × 1080 格，路网密度、街道间距、弯道、丁字路口、地标间距和房屋种类也都能调。

[align=center][img]https://citygen.chengmarc.com/embedded/posts/app-zh.jpg[/img][/align]

选好以后点“建造”，会得到一个存档、一个 .schem 文件和一张全城的图。存档复制到 saves 文件夹里就能打开，需要 Java 版 26.1.2 以上。想放进别的存档，可以用 WorldEdit 粘贴 .schem。

[size=5][b]使用要求[/b][/size]

想用自己的建筑，动手标记之前先看这几点：
[list]
[*]建筑要正面朝南，不然会背对街道
[*]除了建筑，还要标记 15 种道路模块。示例存档里有全套，[url=https://citygen.chengmarc.com/zh-CN/tutorial/]教程[/url]里也有清单
[*]存档要用 1.18 以上的版本保存过
[/list]

[table]
[tr][td][b]类型[/b][/td][td]原创，免费，开源（Apache 2.0）[/td][/tr]
[tr][td][b]当前版本[/b][/td][td]2.2.0[/td][/tr]
[tr][td][b]运行环境[/b][/td][td]Windows 10 / 11，64 位[/td][/tr]
[tr][td][b]游戏版本[/b][/td][td]打开城市存档需要 Java 版 26.1.2 以上[/td][/tr]
[tr][td][b]界面语言[/b][/td][td]简体中文等 8 种[/td][/tr]
[/table]

[size=5][b]下载[/b][/size]

下载：[url=https://github.com/chengmarc/minecraft-citygen/releases/latest]GitHub[/url] 或 [url=https://apps.microsoft.com/detail/9NPSMX3TB1T7]微软商店[/url]，都不用注册。源代码也在 [url=https://github.com/chengmarc/minecraft-citygen]GitHub[/url] 上，Apache 2.0 许可。

用自己的建筑拼出了城市的话，欢迎回帖发图。遇到问题也可以回帖，附上截图和软件版本。

[size=5][b]说明[/b][/size]

[size=2][url=https://www.virustotal.com/gui/file/c66e8f90dc9065057de393f128dee2db1b72b5e52b709db6e56b8fc0f61d135c]查毒报告[/url]
代码和本帖文字都有 AI 参与编写。
非 Minecraft 官方产品，未经 Mojang 或微软批准，也与其无关。[/size]
```
