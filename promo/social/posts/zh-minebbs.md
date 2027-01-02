# MineBBS

XenForo BBCode.

- **Username:** `mc-citygen`, as names can't have "minecraft" in them
- **New version:** change the version number in the form, and what changed in the description

## Rules

From [its rules](https://www.minebbs.com/help/content/), read on 2027-01-01.

- Software goes in 资源中心, which makes the thread itself. Don't make a forum post too
- Title: `name - short description`
- Files over 30 MB are external links

## Post

In [软件资源 / 实用软件](https://www.minebbs.com/resources/categories/14/). The form, in order:

| Field                      | What goes there                                                                       |
| -------------------------- | ------------------------------------------------------------------------------------- |
| Prefixes                   | 原创, 软件资源                                                                              |
| Title                      | MC CityGen - 模块化城市搭建工具                                                                |
| Tag line                   | 读取存档里标记好的建筑，沿街道排成一座城市                                                                 |
| 积分出售资源, 启用售出副本份数           | Off: it's free                                                                        |
| Type                       | External download URL: https://github.com/chengmarc/minecraft-citygen/releases/latest |
| Version number             | 2.3.0                                                                                 |
| 版权类型                       | 原创                                                                                    |
| 版权链接                       | https://github.com/chengmarc/minecraft-citygen                                        |
| 语言支持                       | 简体中文、English、Español、日本語、Deutsch、Français、Português、Русский                           |
| 前置组件                       | Blank: none needed                                                                    |
| Description                | [The text below](#description), in BBCode mode                                        |
| Tags, at least 2           | java, schem: both exist there. Type each one and press Enter                          |
| 捐赠链接                       | Blank                                                                                 |
| Additional information URL | https://citygen.chengmarc.com/zh-CN/                                                  |
| Alternative support URL    | Blank, so questions go in the thread                                                  |
| Icon                       | `src/site/embedded/app-icon.png`                                                      |

## Description

The same words as [苦力怕论坛's post](zh-klpbbs.md#post), in XenForo's BBCode. If one changes, change both.

```text
[CENTER][URL=https://github.com/chengmarc/minecraft-citygen/releases/latest/download/MC.CityGen-setup.exe][IMG]https://citygen.chengmarc.com/embedded/posts/download-zh.png[/IMG][/URL][/CENTER]

我在超平坦存档里建过很多建筑，东一栋西一栋，想整理一下，后来就有了 MC CityGen。这是一个 Windows 软件，会读取存档里标记好的建筑，排出路网，再把建筑复制到街道两边，拼成一座城市。先放一张城里的街景：

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/street.jpg[/IMG][/CENTER]

[HEADING=2]自带建筑[/HEADING]

软件里有一个示例存档，现代和中世纪两套建筑都是我自己建的，没做标记之前也能先拼一座城市看看。现代那套的区域已经选好了，中世纪那套要在地图上框选一下。下面这座小镇用的就是中世纪那套：

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/castle.jpg[/IMG] [IMG]https://citygen.chengmarc.com/embedded/posts/village.jpg[/IMG][/CENTER]

[HEADING=2]标记自己的建筑[/HEADING]

每栋建筑用三个方块标记：金块放在东南角最底下，钻石块放在西北角最高处，绿宝石块紧挨着金块，和路面一样高。这三种方块最后都会清掉，建筑里拿来做装饰的也会一起清掉。标错的建筑会被跳过。

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/how-zh.jpg[/IMG][/CENTER]

高楼可以分成底部、中段、顶部三段来标记，中段会重复，所以同一栋楼在城里会有几种高度。

[HEADING=2]生成城市[/HEADING]

标记完在软件里打开存档，在地图上框选房屋和地标的区域，道路用自带的现代或中世纪款就行，点“提取”，就能看到城市的平面图。点“预览”会换一张。城市大小从 360 × 360 到 1080 × 1080 格，路网密度、街道间距、弯道、丁字路口、地标间距和房屋种类也都能调。

[CENTER][IMG]https://citygen.chengmarc.com/embedded/posts/app-zh.jpg[/IMG][/CENTER]

选好以后点“建造”，会得到一个存档、一个 .schem 文件和一张全城的图。存档复制到 saves 文件夹里就能打开，需要 Java 版 26.1 以上。想放进别的存档，可以用 WorldEdit 粘贴 .schem。

[HEADING=2]使用要求[/HEADING]

想用自己的建筑，动手标记之前先看这几点：
[LIST]
[*]建筑要正面朝南，不然会背对街道
[*]存档要用 1.18 以上的版本保存过
[*]道路不用自己做。想用自己的也可以，要标记 15 种道路模块，[URL=https://citygen.chengmarc.com/zh-CN/tutorial/]教程[/URL]里有清单
[/LIST]

[TABLE]
[TR][TD][B]类型[/B][/TD][TD]原创，免费，开源（Apache 2.0）[/TD][/TR]
[TR][TD][B]当前版本[/B][/TD][TD]2.3.0[/TD][/TR]
[TR][TD][B]运行环境[/B][/TD][TD]Windows 10 / 11，64 位[/TD][/TR]
[TR][TD][B]游戏版本[/B][/TD][TD]打开城市存档需要 Java 版 26.1 以上[/TD][/TR]
[TR][TD][B]界面语言[/B][/TD][TD]简体中文等 8 种[/TD][/TR]
[/TABLE]

[HEADING=2]下载[/HEADING]

下载：[URL=https://github.com/chengmarc/minecraft-citygen/releases/latest]GitHub[/URL] 或 [URL=https://apps.microsoft.com/detail/9NPSMX3TB1T7]微软商店[/URL]，都不用注册。源代码也在 [URL=https://github.com/chengmarc/minecraft-citygen]GitHub[/URL] 上，Apache 2.0 许可。

用自己的建筑拼出了城市的话，欢迎回帖发图。遇到问题也可以回帖，附上截图和软件版本。

[HEADING=2]说明[/HEADING]

[SIZE=2][URL=https://www.virustotal.com/gui/file-analysis/NzAxNjJhMDMxMmQ0ZTlkZjM4ZDYxMjBiMGFiMDEwYWI6MTc5ODg4ODMxNw==]查毒报告[/URL]
非 Minecraft 官方产品，未经 Mojang 或微软批准，也与其无关。[/SIZE]
```
