"""Check local profile assets and accessible link markup without network access."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ASSETS = (ROOT / "assets").resolve()


def check_asset(src):
    path = (ROOT / src).resolve()
    if not path.is_relative_to(ASSETS) or not path.is_file():
        raise ValueError(f"Invalid local asset: {src}")
    if path.suffix == ".svg":
        svg = ET.parse(path).getroot()
        if svg.tag != "{http://www.w3.org/2000/svg}svg" or not svg.get("viewBox"):
            raise ValueError(f"Invalid SVG: {src}")
    elif path.suffix == ".webp":
        header = path.read_bytes()[:12]
        if header[:4] != b"RIFF" or header[8:] != b"WEBP":
            raise ValueError(f"Invalid WebP: {src}")


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = None
        self.assets = set()
        self.links = []
        self.images = 0
        self.variants = None

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == "a":
            self.href = attrs["href"]
            url = urlsplit(self.href)
            if not ((url.scheme == "https" and url.hostname) or
                    (url.scheme == "mailto" and "@" in url.path)):
                raise ValueError(f"Invalid link: {self.href}")
            self.links.append(self.href)
        elif tag == "picture":
            self.variants = set()
        elif tag == "source":
            if self.variants is None or not attrs.get("media") or attrs["media"] in self.variants:
                raise ValueError(f"Missing or duplicate picture condition: {attrs}")
            self.variants.add(attrs["media"])
            self.assets.add(attrs["srcset"])
        elif tag == "img":
            if not attrs.get("alt", "").strip() or not self.href:
                raise ValueError(f"Missing alternative text or link: {attrs}")
            self.images += 1
            self.assets.add(attrs["src"])
            self.variants = None

    def handle_endtag(self, tag):
        if tag == "picture" and self.variants is not None:
            raise ValueError("A picture needs a fallback image")
        if tag == "a":
            self.href = None


if __name__ == "__main__":
    profile = Profile()
    profile.feed((ROOT / "README.md").read_text(encoding="utf-8"))
    profile.close()
    if not profile.images or profile.href or profile.variants is not None:
        raise ValueError("Incomplete profile markup")
    for asset in sorted(profile.assets):
        check_asset(asset)
    print(f"Checked {len(profile.links)} links, {profile.images} images and "
          f"{len(profile.assets)} distinct assets.")
