# 简体中文

## Title

```text
MC CityGen - 模块化 Minecraft 城市生成器
```

## MineBBS's fields

Its rules want software in the resource center (资源中心), which makes the discussion thread itself. Ours goes in
[软件资源 / 实用软件](https://www.minebbs.com/resources/categories/14/). In the form's order, as seen on 2027-01-01:

| Field | What goes there |
|---|---|
| Prefixes | 原创, 软件资源 |
| Title | The title above |
| Tag line | 读取存档内的建筑，自动铺路，城市生成 |
| 积分出售资源, 启用售出副本份数 | Off: it's free |
| Type | External download URL: https://github.com/chengmarc/minecraft-citygen/releases/latest |
| Version number | 2.2.0 |
| 版权类型 | 原创 |
| 版权链接 | https://github.com/chengmarc/minecraft-citygen |
| 语言支持 | 简体中文、English、Español、日本語、Deutsch、Français、Português、Русский |
| 前置组件 | Blank: none needed |
| Description | The post below, in the editor's BBCode mode |
| Tags, at least 2 | java, schem: both exist there. Type each one and press Enter |
| 捐赠链接 | Blank |
| Additional information URL | https://citygen.chengmarc.com/zh-CN/ |
| Alternative support URL | Blank, so questions go in the thread |
| Icon | `src/site/app-icon.png` |

## Post

Blank for now: what was posted on MineBBS goes here.

## 苦力怕论坛

Discuz's BBCode, which has no headings of its own. In 软件资源, as 辅助软件. Fill in the virus scan's link before posting.

### Title

```text
[Java 26.1.2+] MC CityGen (2.2.0) —— 模块化 Minecraft 城市生成器
```

### Post

```text
[align=center][url=https://citygen.chengmarc.com/zh-CN/][img]https://citygen.chengmarc.com/site/posts/top-zh.jpg[/img][/url][/align]

MC CityGen 是一个 Windows 上的城市生成器。它读取存档里已有的建筑，生成路网，再把这些建筑摆到街道两边，输出一座完整的城市。建筑可以是自己建的，也可以用软件自带的。

[table]
[tr][td]类型[/td][td]原创，免费，开源（Apache 2.0）[/td][/tr]
[tr][td]当前版本[/td][td]2.2.0[/td][/tr]
[tr][td]运行环境[/td][td]Windows 10 / 11，64 位[/td][/tr]
[tr][td]游戏版本[/td][td]生成的存档需要 Java 版 26.1.2 以上[/td][/tr]
[tr][td]界面语言[/td][td]简体中文、英语等 8 种[/td][/tr]
[tr][td]联网[/td][td]不需要，也不用注册账号[/td][/tr]
[/table]

[align=center][url=https://github.com/chengmarc/minecraft-citygen/releases/latest/download/MC.CityGen-setup.exe][img]https://citygen.chengmarc.com/site/badges/download.png[/img][/url] [url=https://apps.microsoft.com/detail/9NPSMX3TB1T7][img]https://citygen.chengmarc.com/site/badges/microsoft-store.png[/img][/url][/align]

[size=5][b]工作流程[/b][/size]

[align=center][img]https://citygen.chengmarc.com/site/posts/how-zh.jpg[/img][/align]

[list=1]
[*][b]标记：[/b]在存档里给每栋建筑放上金块、钻石块和绿宝石块，分别表示起点、终点和地面高度
[*][b]提取：[/b]在软件里选择存档，在地图上框出道路、房屋、地标三个区域，软件会把里面的建筑逐个读出来
[*][b]建造：[/b]先看城市的平面预览，满意后开始建造，完成后得到存档、.schem 文件和一张全城渲染图
[/list]

[size=5][b]自带素材[/b][/size]

软件自带一个示例存档，里面有现代和中世纪两套建筑，区域也已经选好。第一次用可以直接点“提取”，再点“建造”，不需要先做标记。下面是中世纪这套生成的城市：

[align=center][img]https://citygen.chengmarc.com/site/posts/castle.jpg[/img]
[img]https://citygen.chengmarc.com/site/posts/village.jpg[/img][/align]

[size=5][b]预览和参数[/b][/size]

每次点“预览”都会换一种布局。可以调整的有城市规模（五档）、路网密度、主干道和街道的间距、弯道和丁字路口的多少，以及各类建筑的比例。

[align=center][img]https://citygen.chengmarc.com/site/posts/app-zh.jpg[/img][/align]

[size=5][b]输出[/b][/size]

生成的存档可以直接进游戏。需要放进已有存档的话，用 WorldEdit 导入 .schem 文件。标记用的方块会自动清除。

[align=center][img]https://citygen.chengmarc.com/site/posts/street.jpg[/img][/align]

[size=5][b]标记自己的建筑[/b][/size]

[list]
[*]建筑正面朝南。在游戏里按 F3 可以看朝向，朝向不对的话，生成后会背对街道
[*]金块放在正面右下角，钻石块放在斜对面的最高处，绿宝石块紧挨金块，高度与路面齐平
[*]位置不符合要求的建筑会被跳过，不会出现在提取结果里
[*]建筑内部不要用金块、钻石块、绿宝石块装饰，它们会和标记一起被清除
[*]高楼可以拆成底部、中段、顶部三段分别标记，中段会重复，同一栋楼就能有不同高度
[/list]

完整的图文教程：[url]https://citygen.chengmarc.com/zh-CN/tutorial/[/url]

[size=5][b]下载[/b][/size]

[align=center][url=https://github.com/chengmarc/minecraft-citygen/releases/latest/download/MC.CityGen-setup.exe][img]https://citygen.chengmarc.com/site/badges/download.png[/img][/url] [url=https://apps.microsoft.com/detail/9NPSMX3TB1T7][img]https://citygen.chengmarc.com/site/badges/microsoft-store.png[/img][/url][/align]

GitHub：[url]https://github.com/chengmarc/minecraft-citygen/releases/latest[/url]
微软商店：[url]https://apps.microsoft.com/detail/9NPSMX3TB1T7[/url]
源代码：[url]https://github.com/chengmarc/minecraft-citygen[/url]
官网：[url]https://citygen.chengmarc.com/zh-CN/[/url]
查毒报告：【VirusTotal 链接】

[size=5][b]说明[/b][/size]

[list]
[*]本软件在开发中使用了 AI 辅助编写代码，本帖文字由 AI 参与撰写
[*]问题和建议可以直接回帖，附上截图和软件版本会更容易定位
[*]非 Minecraft 官方产品，未经 Mojang 或微软批准，也与其无关
[/list]
```
