#!/usr/bin/env python3
"""Regenere llms-full.txt (texte integral des pages francaises) a partir des fichiers HTML.

Usage : python3 scripts/build-llms-full.py   (depuis la racine du depot)
- Source des pages : sitemap.xml (URLs francaises uniquement, sans /en/ ni /es/).
- Contenu : texte de la balise <main> de chaque page, titres au format markdown.
- Deterministe : la date affichee est le lastmod le plus recent du sitemap.
- N'ecrit le fichier que si le contenu change. Affiche le nombre de pages couvertes.
"""
import re, sys, html
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.sundatalab.tech"
EXCLUDE = {"mentions-legales", "confidentialite"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
SKIP_TAGS = {"script", "style", "svg", "button", "noscript", "form", "select", "option", "nav"}
BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "div", "section", "td", "th", "summary", "figcaption", "a", "span", "details"}


class MainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.skip = 0
        self.lines = []
        self.buf = []
        self.mode = None  # prefix du bloc courant

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if text:
            prefix = self.mode or ""
            self.lines.append(prefix + text)
        self.mode = None

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
            return
        if not self.in_main:
            return
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4"):
            self.flush()
            self.mode = "#" * int(tag[1]) + " "
            if tag == "h4":
                self.mode = "#### "
        elif tag == "li":
            self.flush()
            self.mode = "- "
        elif tag == "img":
            alt = dict(attrs).get("alt", "").strip()
            if alt:
                self.flush()
                self.lines.append(alt)
        elif tag in ("p", "div", "section", "tr", "summary", "figcaption", "details", "ul", "ol", "table"):
            self.flush()

    def handle_endtag(self, tag):
        if tag == "main":
            self.flush()
            self.in_main = False
            return
        if not self.in_main:
            return
        if tag in SKIP_TAGS:
            if self.skip:
                self.skip -= 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "li", "p", "div", "section", "tr", "summary", "figcaption", "details", "ul", "ol", "table"):
            self.flush()

    def handle_data(self, data):
        if self.in_main and not self.skip:
            self.buf.append(data)


def page_text(path):
    parser = MainText()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.flush()
    out, prev = [], None
    for line in parser.lines:
        if line != prev:
            out.append(line)
        prev = line
    return "\n\n".join(out)


def main():
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    entries = re.findall(r"<url>\s*<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", sitemap)
    pages, lastmods = [], []
    for loc, lastmod in entries:
        if not loc.startswith(BASE):
            continue
        slug = loc[len(BASE):].strip("/")
        if slug.startswith("en") and (slug == "en" or slug.startswith("en/")):
            continue
        if slug.startswith("es") and (slug == "es" or slug.startswith("es/")):
            continue
        if slug in EXCLUDE:
            continue
        f = ROOT / ("index.html" if slug == "" else slug + ".html")
        if not f.exists():
            continue
        pages.append((slug, f))
        if lastmod:
            lastmods.append(lastmod)
    hubs = ["", "a-propos", "clients", "blog", "ressources", "isalis", "sur-mesure", "conformite", "contact"]
    order = {s: i for i, s in enumerate(hubs)}
    pages.sort(key=lambda p: (order.get(p[0], len(hubs)), p[0]))
    d = max(lastmods) if lastmods else "1970-01-01"
    y, m, j = d.split("-")
    jour = "1er" if int(j) == 1 else str(int(j))
    date_fr = f"{jour} {MOIS[int(m) - 1]} {y}"
    parts = [
        "# Sundatalab: contenu intégral (français)\n\n"
        f"> Texte des pages publiques de {BASE}, généré le {date_fr}. "
        "Chaque section reprend une page, avec son adresse.\n\n---\n"
    ]
    for slug, f in pages:
        url = BASE + "/" + slug if slug else BASE + "/"
        parts.append(f"URL: {url}\n\n{page_text(f)}\n\n---\n")
    new = "\n".join(parts)
    target = ROOT / "llms-full.txt"
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    if new != old:
        target.write_text(new, encoding="utf-8")
        print(f"llms-full.txt mis à jour : {len(pages)} pages, {len(new)} caractères, date {date_fr}")
    else:
        print(f"llms-full.txt déjà à jour : {len(pages)} pages")


if __name__ == "__main__":
    sys.exit(main())
