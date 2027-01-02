# Microsoft Store

In Partner Center's order. Pricing and availability, Age ratings and Packages are filled in there directly.

The app and its listing call the game "MC": Mojang's usage guidelines don't allow its name in a product's name, and the Store has turned down submissions that used it. The name is only in the disclaimer that ends the description and in the trademark credit. The app's own name is the one reserved in Partner Center (`MSIX_DISPLAY_NAME` in `packaging/build_windows_release.py`).

## Properties

### Category

Multimedia design

### Subcategory

Kids + family

### Privacy policy

[PRIVACY.md](PRIVACY.md), the whole of it, as it is: it's plain text, written for the box.

### Website

https://citygen.chengmarc.com

### Support contact info

https://github.com/chengmarc/minecraft-citygen/issues

### System requirements

Mouse, under Minimum hardware: areas are chosen on a map. Every other row stays unchecked and empty.

### Product declarations

None. "This product has been tested to meet accessibility guidelines" stays unchecked unless it has been.

## Store listings

One for each language in the package. All of them are filled in at once, texts and images:

1. Export listing. An earlier export works too, unless a language was added or something the script doesn't fill in was edited in Partner Center.
2. `python promo/listing/fill_import.py "<the exported .csv>"`
3. Import listings: choose the folder `promo/out/store-import/`. If anything in it is wrong, nothing is saved.
4. Look through each language before submitting. An image that should go, rather than be replaced, is removed there by hand.

The rest of this section is what the script fills in, and where it goes by hand.

Each language has a page with its text, and a folder with its images, in `promo/out/store/`, which `python promo/generator/render.py` makes. Each image's name ends with its language, `<code>` below, such as `screenshot-1-fr.png`:

| Language | Text | Images |
|---|---|---|
| English | [en.md](localization/en.md) | `en/` |
| Español | [es.md](localization/es.md) | `es/` |
| Français | [fr.md](localization/fr.md) | `fr/` |
| Português | [pt.md](localization/pt.md) | `pt/` |
| Deutsch | [de.md](localization/de.md) | `de/` |
| Русский | [ru.md](localization/ru.md) | `ru/` |
| 简体中文 | [zh.md](localization/zh.md) | `zh/` |
| 日本語 | [ja.md](localization/ja.md) | `ja/` |

### Description

On the language's page. It ends with the disclaimer in English, the only place in it for the game's name.

### What's new in this version

On the language's page: at most 1500 characters, rewritten for each submission.

### Product features

On the language's page, one per line; "Add more" for each. At most 20, 200 characters each. Each finishes "With this app, you can …".

### Screenshots

In this order; the first is shown first.

```text
screenshot-1-<code>.png
screenshot-2-<code>.png
screenshot-3-<code>.png
screenshot-4-<code>.png
```

### 9:16 Poster art (1440x2160)

The main logo on Windows 10 and 11.

```text
poster-art-1440x2160-<code>.png
```

### 1:1 Box art (2160x2160)

```text
box-art-2160-<code>.png
```

### 1:1 App tile icon (300x300)

```text
store-logo-300-<code>.png
```

The 150x150 and 71x71 icons stay empty: the Store takes them from the package. So do the trailers and the Xbox images.

### Short description

On the language's page: at most 270 characters. It's under Supplemental fields, where the short title and the voice title stay empty.

### Keywords

On the language's page: at most 7, 40 characters each, 21 words in all. They're under Additional information.

### Additional system requirements

On the language's page: at most 200 characters. It's under Additional information, Minimum hardware.

### Copyright and trademark info

```text
© 2026 chengmarc. Minecraft is a trademark of Mojang Synergies AB.
```

### Additional license terms

```text
Apache License 2.0: https://github.com/chengmarc/minecraft-citygen/blob/main/LICENSE
```

### Developed by

```text
chengmarc
```

## Submission options

### Publishing hold options

Publish as soon as it passes certification, unless a release is being timed for a weekend or a game update, when MC players are most active.

### Restricted capabilities: runFullTrust

```text
MC CityGen is a desktop app built with Python and a WebView2 window (PyInstaller), packaged with the Desktop Bridge. runFullTrust is required for any packaged Win32 desktop app to launch its executable (EntryPoint="Windows.FullTrustApplication"). It is used only to run the app itself. The app does not access the internet: its window shows a page served by the app itself on 127.0.0.1. It reads the MC world folder the user chooses and writes its outputs to its own app data folder.
```

### Notes for certification

```text
No account, sign-in, internet connection or MC install is needed. The app opens with a sample world already selected, with its roads, and its house and landmark areas, chosen. On the Extract tab, click Extract and wait for it to finish. Then open the Build tab: it shows the plan of a city, and Preview shows another. Click Build: the city goes up as it is built, and ends as a rendered picture of the finished city. The same button, now Open world, opens the folder with the exported world.
```
