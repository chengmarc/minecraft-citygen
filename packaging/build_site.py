"""Build the website into dist/site/, which citygen.chengmarc.com serves (wrangler.jsonc).

src/site/index.html, the landing page, and tutorial.html beside it are in English. This writes both again for every other language
the app speaks, so each has its own address that search engines can index, with its words already in the HTML:

    dist/site/
        index.html  tutorial/       /: English, and the pages for every other language (x-default)
        zh-CN/  es/  ja/  de/  fr/  pt-BR/  ru/     the same two in each
        robots.txt  sitemap.xml
        app-icon.svg  site/  shared/     the files the pages use: src/site/'s and src/shared/'s
        site/sample-world.zip            the app's sample world, the tutorial's download

The words: every element a visitor reads names its key, in data-i18n (its text), data-i18n-html (its text with markup,
such as <code>) or data-i18n-<attribute> (that attribute; aria is aria-label). The other languages' words are in
src/site/i18n.json, and the tutorial's own in i18n-tutorial.json; a key missing for a language stops the build. The
city's facts under the hero (data-seed and the rest on .facts) are words too: site.js puts the numbers in. The buttons
and areas the tutorial names, such as {extract}, are the app's own words, from its language files.

Each page also gets a head of its own: title and description, canonical, hreflang links to every language, og:locale,
and the language menu's links. Pages below the root find the files there through <base>. The tutorial's links along the
top are the landing page's.

The pages' links are to where the files are here, not in src/. Only the website's files are copied: not the app (src/citygen/), and not the words. Nothing here goes into a release;
dist/ is not kept in git.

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
# What's copied, from src/ to dist/site/.
COPY = {'site': 'site', 'shared': 'shared', 'site/robots.txt': 'robots.txt', 'shared/app-icon.svg': 'app-icon.svg'}
APP_WORDS = SRC / 'citygen' / 'gui' / 'static' / 'i18n'
APP_LANG = {'zh-CN': 'zh', 'pt-BR': 'pt'}   # where its file isn't named as the site's folder
SAMPLE_WORLD = SRC / 'citygen' / 'data' / 'default_world'   # the tutorial's download
# What the folders leave out: the pages, which are written below, their words, and what goes at the root instead.
LEAVE_OUT = {'index.html', 'tutorial.html', 'i18n.json', 'i18n-tutorial.json', 'robots.txt', 'app-icon.svg'}

# The app's languages (src/citygen/gui/static/text.js), with the region its Store listings use.
LANGS = ['en', 'zh-CN', 'es', 'ja', 'de', 'fr', 'pt-BR', 'ru']
OG_LOCALE = {'en': 'en_US', 'zh-CN': 'zh_CN', 'es': 'es_ES', 'ja': 'ja_JP', 'de': 'de_DE',
             'fr': 'fr_FR', 'pt-BR': 'pt_BR', 'ru': 'ru_RU'}
# Each language in its own name, for the language menu.
NAMES = {'en': 'English', 'zh-CN': '简体中文', 'es': 'Español', 'ja': '日本語', 'de': 'Deutsch',
         'fr': 'Français', 'pt-BR': 'Português', 'ru': 'Русский'}


PAGES = {'': 'index.html', 'tutorial/': 'tutorial.html'}   # where each page is, in a language's folder: its file in src/site/


def path(lang: str, at: str = '') -> str:
    """Where a page is from the root, which is where every page's links start (<base>)."""
    return ('' if lang == 'en' else f'{lang}/') + at


def url(lang: str, at: str = '') -> str:
    return f'{ORIGIN}/{path(lang, at)}'


def app_words(lang: str) -> dict:
    """The app's own words for the buttons and areas the tutorial names, from its language files."""
    text = json.loads((APP_WORDS / f'{APP_LANG.get(lang, lang)}.json').read_text(encoding='utf-8'))
    page = text['page']
    return {
        'extract': page['world']['run'], 'browse': page['world']['browse'], 'preview': page['build']['preview'],
        'build': page['build']['run'], 'buildTab': page['steps']['build']['name'], 'city': page['build']['city'],
        'open': page['build']['open'], 'own': page['world']['own'], 'choose': page['areas']['choose'],
        **{area: page['areas'][area]['name'] for area in ('road', 'house', 'landmark')},
        'error': re.split(r'[.。]', text['failures']['no_road_pieces'])[0],
    }


def translate(html: str, table: dict, lang: str) -> str:
    """Fill every data-i18n* in, from `table`; a key it lacks stops the build."""
    def word(key):
        if key not in table:
            raise SystemExit(f'build_site.py: no {lang} words for {key!r} in src/site/i18n.json or i18n-tutorial.json')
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
                raise SystemExit(f'build_site.py: a page names {attr} for {key!r} but has no {attr}=')
        return tag
    return re.sub(r'<[^>]*\sdata-i18n-[\w-]+="[^"]*"[^>]*>', attrs, html)


def language_menu(lang: str, at: str) -> str:
    """What goes in the page's <details class="langs">: this page's language, then a link to this page in every one. Real links, so
    search engines follow them; relative to the root, where every page's links start (<base>)."""
    links = ''.join(
        f'<li><a href="{path(code, at) or "./"}" hreflang="{code}" lang="{code}"'
        + (' aria-current="page"' if code == lang else '') + f'>{NAMES[code]}</a></li>' for code in LANGS)
    return f'<span lang="{lang}">{NAMES[lang]}</span></summary><ul>{links}</ul></details>'


def page(html: str, table: dict, lang: str, at: str) -> str:
    """One of PAGES in one language. `at` is where it is in the language's folder: '' for the landing page."""
    source = PAGES[at]
    if lang != 'en':
        html = translate(html, table, lang)

    def sub(pattern, repl):
        nonlocal html
        html, n = re.subn(pattern, lambda m: repl, html, count=1, flags=re.I)
        if n != 1:
            raise SystemExit(f'build_site.py: src/site/{source} has no {pattern!r}')

    canonical, here, home = url(lang, at), path(lang, at), path(lang) or './'
    sub(r'<html lang="[^"]*">', f'<html lang="{lang}">')
    if here:
        sub(r'<meta charset="utf-8">', f'<meta charset="utf-8">\n<base href="{"../" * here.count("/")}">')
        html = html.replace('<a href="#', f'<a href="{here}#')   # this page's own sections, and its top, not <base>'s
        html = html.replace('<a class="brand" href="#">', f'<a class="brand" href="{here}#">')
    html = html.replace('href="./"', f'href="{home}"').replace('href="tutorial/"', f'href="{path(lang, "tutorial/")}"')
    if lang != 'en':
        title = table['meta.title'] if not at else f"{table['t.h1']} | MC CityGen"
        shown = escape(title if not at else table['t.h1'], quote=True)
        description = escape(table['t.desc' if at else 'meta.description'], quote=True)
        sub(r'<title>.*?</title>', f'<title>{escape(title, quote=True)}</title>')
        sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{description}">')
        sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{shown}">')
        sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{description}">')
        sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{canonical}">')
        html = re.sub(r'"inLanguage": "[^"]*"', f'"inLanguage": "{lang}"', html)
    alternates = ''.join(f'\n<link rel="alternate" hreflang="{code}" href="{url(code, at)}">' for code in LANGS)
    alternates += f'\n<link rel="alternate" hreflang="x-default" href="{url("en", at)}">'
    sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{canonical}">' + alternates)
    locales = f'<meta property="og:locale" content="{OG_LOCALE[lang]}">\n' + ''.join(
        f'<meta property="og:locale:alternate" content="{OG_LOCALE[code]}">\n' for code in LANGS if code != lang)
    sub(r'(?=<meta property="og:site_name")', locales)
    sub(r'<!-- languages --></summary></details>', language_menu(lang, at))
    return html


def sitemap() -> str:
    today, urls = date.today().isoformat(), ''
    for at in PAGES:
        links = ''.join(f'\n\t\t<xhtml:link rel="alternate" hreflang="{code}" href="{url(code, at)}"/>' for code in LANGS)
        links += f'\n\t\t<xhtml:link rel="alternate" hreflang="x-default" href="{url("en", at)}"/>'
        urls += ''.join(f'\n\t<url>\n\t\t<loc>{url(code, at)}</loc>\n\t\t<lastmod>{today}</lastmod>{links}\n\t</url>' for code in LANGS)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
            f'{urls}\n</urlset>\n')


def main() -> None:
    words = {}
    for name in ('i18n.json', 'i18n-tutorial.json'):
        table = json.loads((SRC / 'site' / name).read_text(encoding='utf-8'))
        missing = [code for code in LANGS if code != 'en' and code not in table]
        if missing:
            raise SystemExit(f'build_site.py: src/site/{name} has no words for {missing}')
        for code in LANGS[1:]:
            named = app_words(code)
            words.setdefault(code, {}).update(
                {key: re.sub(r'\{(\w+)\}', lambda m: named.get(m[1], m[0]), text) for key, text in table[code].items()})
    html = {at: (SRC / 'site' / name).read_text(encoding='utf-8') for at, name in PAGES.items()}
    # The landing page's links along the top are the tutorial's too, with the tutorial marked as the page they're on.
    nav = re.search(r'<nav .*?</nav>', html['']).group(0).replace(' aria-current="page"', '')
    nav = nav.replace('<a href="tutorial/"', '<a href="tutorial/" aria-current="page"')
    html['tutorial/'] = re.sub(r'<!-- nav: .*?-->', lambda m: nav, html['tutorial/'], count=1)

    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir(parents=True, exist_ok=True)
    for name, target in COPY.items():
        source = SRC / name
        if source.is_dir():
            shutil.copytree(source, SITE / target, ignore=lambda folder, names: LEAVE_OUT & set(names))
        else:
            shutil.copy2(source, SITE / target)
    for at in PAGES:
        for lang in LANGS:
            out = SITE / path(lang, at) / 'index.html'
            out.parent.mkdir(exist_ok=True)
            out.write_text(page(html[at], words.get(lang, {}), lang, at), encoding='utf-8')
            print(f'dist/site/{path(lang, at)}index.html  {lang}')
    shutil.make_archive(str(SITE / 'site' / 'sample-world'), 'zip', SAMPLE_WORLD.parent, SAMPLE_WORLD.name)
    print('dist/site/site/sample-world.zip')
    (SITE / 'sitemap.xml').write_text(sitemap(), encoding='utf-8')
    print(f'dist/site/sitemap.xml  {len(LANGS) * len(PAGES)} addresses')


if __name__ == '__main__':
    main()
