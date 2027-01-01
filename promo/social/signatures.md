# Signatures

One image per language, linked to the website in that language. Everything the signature says is in the image, so it's pasted
once per site and never edited again: a change is made here, and every forum shows it.

**To change one:**

1. Edit its words or its look in `promo/generator/signature.html`.
2. Run `python promo/generator/render.py --no-store`. It draws them all into `promo/out/signatures/` and copies them to
   `src/site/signatures/`.
3. Push to main, which puts them on the website.

**Never rename or delete one in `src/site/signatures/`:** every forum shows it from that address.

Where a site has no BBCode, give it the two addresses: the image's, and the page it links to. Where it allows no image, give it
the page's only.

## English

```
[url=https://citygen.chengmarc.com/][img]https://citygen.chengmarc.com/site/signatures/signature-en.png[/img][/url]
```

## 简体中文

```
[url=https://citygen.chengmarc.com/zh-CN/][img]https://citygen.chengmarc.com/site/signatures/signature-zh.png[/img][/url]
```

## Español

```
[url=https://citygen.chengmarc.com/es/][img]https://citygen.chengmarc.com/site/signatures/signature-es.png[/img][/url]
```

## 日本語

```
[url=https://citygen.chengmarc.com/ja/][img]https://citygen.chengmarc.com/site/signatures/signature-ja.png[/img][/url]
```

## Deutsch

```
[url=https://citygen.chengmarc.com/de/][img]https://citygen.chengmarc.com/site/signatures/signature-de.png[/img][/url]
```

## Français

```
[url=https://citygen.chengmarc.com/fr/][img]https://citygen.chengmarc.com/site/signatures/signature-fr.png[/img][/url]
```

## Português

```
[url=https://citygen.chengmarc.com/pt-BR/][img]https://citygen.chengmarc.com/site/signatures/signature-pt.png[/img][/url]
```

## Русский

```
[url=https://citygen.chengmarc.com/ru/][img]https://citygen.chengmarc.com/site/signatures/signature-ru.png[/img][/url]
```
