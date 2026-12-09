#!/usr/bin/env python3
"""Check the task guides over HTTP without executing JavaScript."""

import argparse
import xml.etree.ElementTree as ET
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import urlopen

from generate import BASE, GUIDES

NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = Counter()
        self.links = []
        self.anchors = []
        self.metadata = {}
        self.ids = set()
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attributes):
        self.tags[tag] += 1
        attrs = dict(attributes)
        if tag == "title":
            self.in_title = True
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "meta":
            self.metadata[attrs.get("name") or attrs.get("property")] = attrs.get("content")
        if tag == "html":
            self.metadata["lang"] = attrs.get("lang")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.metadata["canonical"] = attrs["href"]
            self.tags["canonical"] += 1
        elif tag in {"a", "link"} and "href" in attrs:
            self.links.append(attrs["href"])
            if tag == "a":
                self.anchors.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def fetch(url, mime):
    with urlopen(url, timeout=10) as response:
        assert response.status == 200 and response.url == url, f"Unexpected status or redirect for {url}"
        if mime:
            assert response.headers.get_content_type() == mime, f"Unexpected MIME for {url}"
        assert "noindex" not in response.headers.get("X-Robots-Tag", "").lower(), url
        return response.read()


def parse_page(content):
    page = Page()
    page.feed(content.decode("utf-8"))
    page.close()
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="HTTP origin and project subpath, ending in /")
    parser.add_argument("--home-links", action="store_true", help="Require links from the integrated homepage.")
    args = parser.parse_args()
    base = args.url
    assert urlsplit(base).path == urlsplit(BASE).path, "Serve the project under its GitHub Pages subpath."

    sitemap = ET.fromstring(fetch(urljoin(base, "sitemap.xml"), "application/xml"))
    routes = ["", *(f"tasks/{slug}.html" for slug in GUIDES)]
    assert sitemap.tag == f"{NAMESPACE}urlset"
    assert [item.tag for item in sitemap] == [f"{NAMESPACE}url"] * len(routes)
    assert [item.findtext(f"{NAMESPACE}loc") for item in sitemap] == [BASE + route for route in routes]
    assert all([child.tag for child in item] == [f"{NAMESPACE}loc"] for item in sitemap)

    home = parse_page(fetch(base, "text/html"))
    assert home.tags["canonical"] == 1 and home.metadata["canonical"] == BASE, "Homepage canonical mismatch."
    if args.home_links:
        homepage_links = {urljoin(base, link) for link in home.anchors}
        assert all(urljoin(base, route) in homepage_links or BASE + route in homepage_links
                   for route in routes[1:]), "A guide link is missing from the homepage."

    titles, descriptions = set(), set()
    for route, guide in zip(routes[1:], GUIDES.values()):
        url = urljoin(base, route)
        content = fetch(url, "text/html")
        page = parse_page(content)
        metadata = page.metadata
        assert page.tags["h1"] == page.tags["canonical"] == page.tags["main"] == 1, url
        assert not page.tags["script"], url
        decoded = unescape(content.decode("utf-8"))
        assert guide["answer"] in decoded and guide["example"] in decoded, url
        assert metadata["lang"] == "ko" and metadata["canonical"] == metadata["og:url"] == BASE + route, url
        assert metadata["og:title"] == guide["title"] and metadata["og:description"] == guide["description"], url
        assert "noindex" not in metadata.get("robots", "").lower(), url
        assert page.title.startswith(guide["title"]) and page.title not in titles, url
        assert metadata["description"] == guide["description"] and metadata["description"] not in descriptions, url
        titles.add(page.title)
        descriptions.add(metadata["description"])

        evidence = []
        for link in page.links:
            if link.startswith("https://github.com/"):
                evidence.append(link)
                continue
            target, fragment = urldefrag(urljoin(url, link))
            assert target.startswith(base), f"{url} links outside the project: {target}"
            response = fetch(target, None)
            if fragment:
                assert fragment in parse_page(response).ids, f"Missing fragment {link}"
        assert len(evidence) == 1 and "/blob/" in evidence[0], url
        assert metadata["og:image"].startswith(BASE), url
        fetch(urljoin(base, metadata["og:image"].removeprefix(BASE)), "image/png")

    print(f"OK: {len(GUIDES)} initial HTML guides, metadata, internal links, OG image and {len(routes)} sitemap URLs")


if __name__ == "__main__":
    main()
