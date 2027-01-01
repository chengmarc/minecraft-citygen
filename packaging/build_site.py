"""Build the website into dist/site/, which citygen.chengmarc.com serves (wrangler.jsonc).

The landing page, index.html in src/site/, and the tutorial, tutorial.html, are in English. This writes both again for every
other language the app speaks, so each has its own address that search engines can index, with its words already in the
HTML:

    dist/site/
        index.html  tutorial/       /: English, and the pages for every other language (x-default)
        es/  fr/  pt-BR/  de/  ru/  zh-CN/  ja/     the same two in each
        robots.txt  sitemap.xml  _redirects
        scripts/  assets/  embedded/     as in src/site/: where a file is there is its address
        shared/  app-icon.svg            src/shared/, and the icon
        sample-world.zip                 the app's sample world, the tutorial's download

The words: every element a visitor reads names its key, in data-i18n (what's in it, markup such as <code> included) or
data-i18n-<attribute> (that attribute; aria is aria-label). The other languages' words are in
home-page-words.json and tutorial-words.json in scripts/, those both share in the first; a key missing for a language stops the build. The facts under the hero city
(data-seed and the rest on .facts) are words too: home-page.js puts the numbers in. The buttons and areas the tutorial names,
such as {extract}, are the app's own words, from its language files.

Each page also gets a head of its own: title and description, canonical, hreflang links to every language, og:locale,
and the language menu's links. Pages below the root find the files there through <base>. The tutorial's top row is the
landing page's.

The pages' links are to where the files are here, not in src/. Only the website's files are copied: not the app
(src/citygen/), and not the words. Nothing here goes into a release; dist/ is not kept in git.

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
# What's copied, from src/ to dist/site/. Other sites show what's in site/embedded/: if one moves, its old address goes in
# site/_redirects.
COPY = {'site': '.', 'shared': 'shared', 'shared/app-icon.svg': 'app-icon.svg'}
APP_WORDS = SRC / 'citygen' / 'gui' / 'static' / 'i18n'
SAMPLE_WORLD = SRC / 'citygen' / 'data' / 'default_world'   # the tutorial's download
# What the folders leave out: the pages, which are written below, their words, and what goes at the root instead.
LEAVE_OUT = {'index.html', 'tutorial.html', 'home-page-words.json', 'tutorial-words.json', 'app-icon.svg'}

# The app's languages (src/citygen/gui/static/text.js), English first, by their folder on the site: each one's own name,
# for the language menu; its locale, with the region its Store listings use; and its file in APP_WORDS.
LANGS = {
    'en': ('English', 'en_US', 'en'),
    'es': ('Español', 'es_ES', 'es'),
    'fr': ('Français', 'fr_FR', 'fr'),
    'pt-BR': ('Português', 'pt_BR', 'pt'),
    'de': ('Deutsch', 'de_DE', 'de'),
    'ru': ('Русский', 'ru_RU', 'ru'),
    'zh-CN': ('简体中文', 'zh_CN', 'zh'),
    'ja': ('日本語', 'ja_JP', 'ja'),
}
PAGES = {'': 'index.html', 'tutorial/': 'tutorial.html'}   # where each page is, in a language's folder: its file in src/site/


def stop(why: str):
    raise SystemExit(f'build_site.py: {why}')


def path(lang: str, at: str = '') -> str:
    """Where a page is from the root, which is where every page's links start (<base>)."""
    return ('' if lang == 'en' else f'{lang}/') + at


def url(lang: str, at: str = '') -> str:
    return f'{ORIGIN}/{path(lang, at)}'


def alternates(at: str, link: str) -> str:
    """A `link` to a page in each language, and to the English one for any other: {code} and {url} are filled in."""
    pages = [*((code, url(code, at)) for code in LANGS), ('x-default', url('en', at))]
    return ''.join(link.format(code=code, url=address) for code, address in pages)


def app_words(lang: str) -> dict:
    """The app's own words for the buttons and areas the tutorial names, from its language files."""
    text = json.loads((APP_WORDS / f'{LANGS[lang][2]}.json').read_text(encoding='utf-8'))
    page = text['page']
    return {
        'extract': page['world']['run'], 'browse': page['world']['browse'], 'preview': page['build']['preview'],
        'build': page['build']['run'], 'buildTab': page['steps']['build']['name'], 'city': page['build']['city'],
        'open': page['build']['open'], 'choose': page['areas']['choose'],
        **{area: page['areas'][area]['name'] for area in ('road', 'house', 'landmark')},
        'error': re.split(r'[.。]', text['failures']['no_road_pieces'])[0],
    }


def load_words() -> dict:
    """Each language's words but English's, by key, the app's own filled in."""
    words = {}
    tables = [json.loads((SRC / 'site' / name).read_text(encoding='utf-8')) for name in ('scripts/home-page-words.json', 'scripts/tutorial-words.json')]
    for lang in LANGS:
        if lang == 'en':
            continue
        named = app_words(lang)
        texts = {key: text for table in tables for key, text in table.get(lang, {}).items()}
        words[lang] = {key: re.sub(r'\{(\w+)\}', lambda m: named.get(m[1], m[0]), text) for key, text in texts.items()}
    return words


def translate(html: str, table: dict, lang: str) -> str:
    """Fill every data-i18n* in, from `table`; a key it lacks stops the build."""
    def word(key):
        return table[key] if key in table else stop(f'no {lang} words for {key!r} in src/site/scripts/home-page-words.json or tutorial-words.json')

    def attributes(tag):
        filled = tag[0]
        for name, key in re.findall(r'\sdata-i18n-([\w-]+)="([^"]+)"', filled):
            attribute = 'aria-label' if name == 'aria' else name
            value = escape(word(key), quote=True)
            filled, n = re.subn(rf'(\s{attribute}=")[^"]*', lambda m: m[1] + value, filled, count=1)
            if not n:
                stop(f'a page names {attribute} for {key!r} but has no {attribute}=')
        return filled

    html = re.sub(r'(<(\w+)\b[^>]*?\sdata-i18n="([^"]+)"[^>]*>).*?(</\2>)', lambda m: m[1] + word(m[3]) + m[4], html, flags=re.S)
    return re.sub(r'<[^>]*\sdata-i18n-[\w-]+="[^"]*"[^>]*>', attributes, html)


def language_menu(lang: str, at: str) -> str:
    """What goes in the page's <details class="langs">: this page's language, then a link to this page in every one. Real
    links, so search engines follow them; relative to the root, where every page's links start (<base>)."""
    links = ''.join(
        f'<li><a href="{path(code, at) or "./"}" hreflang="{code}" lang="{code}"'
        + (' aria-current="page"' if code == lang else '') + f'>{name}</a></li>' for code, (name, *_) in LANGS.items())
    return f'<span lang="{lang}">{LANGS[lang][0]}</span></summary><ul>{links}</ul></details>'


def page(html: str, table: dict, lang: str, at: str) -> str:
    """One of PAGES in one language. `at` is where it is in the language's folder: '' for the landing page."""
    def sub(pattern, repl):
        nonlocal html
        html, n = re.subn(pattern, lambda m: repl, html, count=1, flags=re.I)
        if n != 1:
            stop(f'src/site/{PAGES[at]} has no {pattern!r}')

    canonical, here = url(lang, at), path(lang, at)
    if lang != 'en':
        html = translate(html, table, lang)
        heading = escape(table['t.h1' if at else 'meta.title'], quote=True)
        description = escape(table['t.desc' if at else 'meta.description'], quote=True)
        sub(r'<title>.*?</title>', f'<title>{heading}{" | MC CityGen" if at else ""}</title>')
        for name, content in (('name="description"', description), ('property="og:title"', heading),
                              ('property="og:description"', description), ('property="og:url"', canonical)):
            sub(rf'<meta {name} content="[^"]*">', f'<meta {name} content="{content}">')
        html = re.sub(r'"inLanguage": "[^"]*"', f'"inLanguage": "{lang}"', html)
    sub(r'<html lang="[^"]*">', f'<html lang="{lang}">')
    if here:
        sub(r'<meta charset="utf-8">', f'<meta charset="utf-8">\n<base href="{"../" * here.count("/")}">')
        html = re.sub(r'(<a (?:class="brand" )?href=")#', rf'\g<1>{here}#', html)   # this page's own sections, and its top, not <base>'s
    html = html.replace('href="./"', f'href="{path(lang) or "./"}"').replace('href="tutorial/"', f'href="{path(lang, "tutorial/")}"')
    sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{canonical}">'
        + alternates(at, '\n<link rel="alternate" hreflang="{code}" href="{url}">'))
    locales = [f'<meta property="og:locale" content="{LANGS[lang][1]}">\n'] + [
        f'<meta property="og:locale:alternate" content="{locale}">\n' for code, (_, locale, _) in LANGS.items() if code != lang]
    sub(r'(?=<meta property="og:site_name")', ''.join(locales))
    sub(r'<!-- languages --></summary></details>', language_menu(lang, at))
    return html


def sitemap() -> str:
    today, urls = date.today().isoformat(), ''
    for at in PAGES:
        links = alternates(at, '\n\t\t<xhtml:link rel="alternate" hreflang="{code}" href="{url}"/>')
        urls += ''.join(f'\n\t<url>\n\t\t<loc>{url(code, at)}</loc>\n\t\t<lastmod>{today}</lastmod>{links}\n\t</url>' for code in LANGS)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
            f'{urls}\n</urlset>\n')


def main() -> None:
    words = load_words()
    html = {at: (SRC / 'site' / name).read_text(encoding='utf-8') for at, name in PAGES.items()}
    # The landing page's top row is the tutorial's too, with the tutorial marked as the page it's on, and the name a link home.
    top = re.search(r'  <div class="top">.*?\n  </div>', html[''], flags=re.S)[0].replace(' aria-current="page"', '')
    top = top.replace('<a href="tutorial/"', '<a href="tutorial/" aria-current="page"').replace('class="brand" href="#"', 'class="brand" href="./"')
    html['tutorial/'] = re.sub(r'  <!-- top: .*?-->', lambda m: top, html['tutorial/'], count=1)

    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir(parents=True)
    for name, target in COPY.items():
        source = SRC / name
        if source.is_dir():
            shutil.copytree(source, SITE / target, ignore=lambda folder, names: LEAVE_OUT & set(names), dirs_exist_ok=True)
        else:
            shutil.copy2(source, SITE / target)
    for at in PAGES:
        for lang in LANGS:
            out = SITE / path(lang, at) / 'index.html'
            out.parent.mkdir(exist_ok=True)
            out.write_text(page(html[at], words.get(lang, {}), lang, at), encoding='utf-8')
            print(f'dist/site/{path(lang, at)}index.html  {lang}')
    shutil.make_archive(str(SITE / 'sample-world'), 'zip', SAMPLE_WORLD.parent, SAMPLE_WORLD.name)
    print('dist/site/sample-world.zip')
    (SITE / 'sitemap.xml').write_text(sitemap(), encoding='utf-8')
    print(f'dist/site/sitemap.xml  {len(LANGS) * len(PAGES)} addresses')


if __name__ == '__main__':
    main()
