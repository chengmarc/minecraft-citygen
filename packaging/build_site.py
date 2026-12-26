"""Build the landing page into dist/site/, which citygen.chengmarc.com serves (wrangler.jsonc).

src/index.html stays the one page, in English. This writes it again for every other language the app speaks, so
each has its own address that search engines can index, with its words already in the HTML:

    dist/site/
        index.html          /: English, and the page for every other language (x-default)
        zh-CN/  es/  ja/  de/  fr/  pt-BR/  ru/
        robots.txt  sitemap.xml
        app-icon.svg  site/  shared/     the files the pages use, as in src/

The words: every element of src/index.html a visitor reads names its key, in data-i18n (its text), data-i18n-html
(its text with markup, such as <code>) or data-i18n-<attribute> (that attribute; aria is aria-label). The other
languages' words are in src/site/i18n.json; a key missing for a language stops the build. The city's facts under
the hero (data-seed and the rest on .facts) are words too: site.js puts the numbers in.

Each page also gets a head of its own: <title> and description (meta.title and meta.description), canonical,
hreflang links to every language, og:locale, and the language menu's links. The language pages find the files at the root through <base href="../">.

Only the landing page's files are copied: not the app (src/citygen/), and not i18n.json. Nothing here goes into a
release; dist/ is not kept in git.

Workers Builds runs this before each deploy (build command `python3 packaging/build_site.py`).
Run from anywhere:  python packaging/build_site.py
"""
import json
import re
import shutil
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
SITE = ROOT / 'dist' / 'site'
ORIGIN = 'https://citygen.chengmarc.com'
COPY = ['app-icon.svg', 'robots.txt', 'site', 'shared']
LEAVE_OUT = {'i18n.json'}   # the words, already in the pages

# The app's languages (src/citygen/gui/static/text.js), with the region its Store listings use.
LANGS = ['en', 'zh-CN', 'es', 'ja', 'de', 'fr', 'pt-BR', 'ru']
OG_LOCALE = {'en': 'en_US', 'zh-CN': 'zh_CN', 'es': 'es_ES', 'ja': 'ja_JP', 'de': 'de_DE',
             'fr': 'fr_FR', 'pt-BR': 'pt_BR', 'ru': 'ru_RU'}
# Each language in its own name, for the language menu.
NAMES = {'en': 'English', 'zh-CN': '简体中文', 'es': 'Español', 'ja': '日本語', 'de': 'Deutsch',
         'fr': 'Français', 'pt-BR': 'Português', 'ru': 'Русский'}


def url(lang: str) -> str:
    return ORIGIN + '/' if lang == 'en' else f'{ORIGIN}/{lang}/'


def translate(html: str, table: dict, lang: str) -> str:
    """Fill every data-i18n* in, from `table`; a key it lacks stops the build."""
    def word(key):
        if key not in table:
            raise SystemExit(f'build_site.py: no {lang} words for {key!r} in src/site/i18n.json')
        return table[key]

    html = re.sub(r'(<(\w+)\b[^>]*?\sdata-i18n="([^"]+)"[^>]*>)[^<]*(</\2>)',
                  lambda m: m.group(1) + escape(word(m.group(3)), quote=False) + m.group(4), html)
    html = re.sub(r'(<(\w+)\b[^>]*?\sdata-i18n-html="([^"]+)"[^>]*>).*?(</\2>)',
                  lambda m: m.group(1) + word(m.group(3)) + m.group(4), html, flags=re.S)

    def attrs(m):
        tag = m.group(0)
        for data, key in re.findall(r'\sdata-i18n-([\w-]+)="([^"]+)"', tag):
            if data == 'html':
                continue
            attr = 'aria-label' if data == 'aria' else data
            value = escape(word(key), quote=True)
            tag, n = re.subn(rf'(\s{attr}=")[^"]*(")', lambda a: a.group(1) + value + a.group(2), tag, count=1)
            if not n:
                raise SystemExit(f'build_site.py: src/index.html names {attr} for {key!r} but has no {attr}=')
        return tag
    return re.sub(r'<[^>]*\sdata-i18n-[\w-]+="[^"]*"[^>]*>', attrs, html)


def language_menu(lang: str) -> str:
    """What goes in the page's <details class="langs">: this page's language, then a link to every one. Real links, so
    search engines follow them; relative to the root, where every page's links start (<base>)."""
    links = ''.join(
        f'<li><a href="{"./" if code == "en" else code + "/"}" hreflang="{code}" lang="{code}"'
        + (' aria-current="page"' if code == lang else '') + f'>{NAMES[code]}</a></li>' for code in LANGS)
    return f'<span lang="{lang}">{NAMES[lang]}</span></summary><ul>{links}</ul></details>'


def page(src_html: str, table: dict, lang: str) -> str:
    html = src_html if lang == 'en' else translate(src_html, table, lang)

    def sub(pattern, repl):
        nonlocal html
        html, n = re.subn(pattern, lambda m: repl, html, count=1, flags=re.I)
        if n != 1:
            raise SystemExit(f'build_site.py: src/index.html has no {pattern!r}')

    canonical = url(lang)
    sub(r'<html lang="[^"]*">', f'<html lang="{lang}">')
    if lang != 'en':
        title = escape(table['meta.title'], quote=True)
        description = escape(table['meta.description'], quote=True)
        sub(r'<meta charset="utf-8">', '<meta charset="utf-8">\n<base href="../">')
        sub(r'<title>.*?</title>', f'<title>{title}</title>')
        sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{description}">')
        sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{title}">')
        sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{description}">')
        sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{canonical}">')
        sub(r'"inLanguage": "[^"]*"', f'"inLanguage": "{lang}"')
        sub(r'<a class="brand" href="#">', f'<a class="brand" href="{lang}/#">')   # the top of this page, not of <base>'s
    alternates = ''.join(f'\n<link rel="alternate" hreflang="{code}" href="{url(code)}">' for code in LANGS)
    alternates += f'\n<link rel="alternate" hreflang="x-default" href="{url("en")}">'
    sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{canonical}">' + alternates)
    locales = f'\n<meta property="og:locale" content="{OG_LOCALE[lang]}">' + ''.join(
        f'\n<meta property="og:locale:alternate" content="{OG_LOCALE[code]}">' for code in LANGS if code != lang)
    sub(r'<meta property="og:type" content="website">', '<meta property="og:type" content="website">' + locales)
    sub(r'<!-- languages --></summary></details>', language_menu(lang))
    return html


def sitemap() -> str:
    today = date.today().isoformat()
    links = ''.join(f'\n\t\t<xhtml:link rel="alternate" hreflang="{code}" href="{url(code)}"/>' for code in LANGS)
    links += f'\n\t\t<xhtml:link rel="alternate" hreflang="x-default" href="{url("en")}"/>'
    urls = ''.join(f'\n\t<url>\n\t\t<loc>{url(code)}</loc>\n\t\t<lastmod>{today}</lastmod>{links}\n\t</url>' for code in LANGS)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
            f'{urls}\n</urlset>\n')


def main() -> None:
    words = json.loads((SRC / 'site' / 'i18n.json').read_text(encoding='utf-8'))
    missing = [code for code in LANGS if code != 'en' and code not in words]
    if missing:
        raise SystemExit(f'build_site.py: src/site/i18n.json has no words for {missing}')
    src_html = (SRC / 'index.html').read_text(encoding='utf-8')

    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir(parents=True, exist_ok=True)
    for name in COPY:
        path = SRC / name
        if path.is_dir():
            shutil.copytree(path, SITE / name, ignore=lambda folder, names: LEAVE_OUT & set(names))
        else:
            shutil.copy2(path, SITE / name)
    for lang in LANGS:
        out = SITE / ('' if lang == 'en' else lang) / 'index.html'
        out.parent.mkdir(exist_ok=True)
        out.write_text(page(src_html, words.get(lang, {}), lang), encoding='utf-8')
        print(f'dist/site/{"" if lang == "en" else lang + "/"}index.html  {lang}')
    (SITE / 'sitemap.xml').write_text(sitemap(), encoding='utf-8')
    print(f'dist/site/sitemap.xml  {len(LANGS)} addresses')


if __name__ == '__main__':
    main()
