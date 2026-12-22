"""Bounded retrieval from the guide's fixed official-source registry."""
import io
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests
from django.core.cache import cache
from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger(__name__)

ALLOWED_HOSTS = frozenset({
    "cac.gov.ng", "nass.gov.ng", "nigeriareposit.nln.gov.ng", "ndpc.gov.ng",
    "nafdac.gov.ng", "www.nafdac.gov.ng", "cbn.gov.ng", "www.cbn.gov.ng",
    "ncc.gov.ng", "ig.ncc.gov.ng", "advertcouncil.gov.ng", "www.advertcouncil.gov.ng",
    "son.gov.ng", "coren.gov.ng", "portal.coren.gov.ng", "mdcn.gov.ng",
    "blog.nigerianbar.org.ng",
})
STOP = frozenset("what which where when does have should this that from with your about need apply check start the for are and can how is do i we a to of in on".split())


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "nav", "footer", "header"}:
            self.skip += 1
        if tag in {"p", "li", "h1", "h2", "h3", "h4", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "nav", "footer", "header"} and self.skip:
            self.skip -= 1
        if tag in {"p", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _tokens(value):
    return {word for word in re.findall(r"[a-z]{3,}", value.lower()) if word not in STOP}


def _read_source(source):
    url = source["url"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        return []
    cache_key = "regulatory-doc:v1:" + sha256(url.encode()).hexdigest()[:24]
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    try:
        current_url = url
        for _ in range(3):
            response = requests.get(current_url, headers={"User-Agent": "KraftaaRegulatoryGuide/1.0 (https://kraftaa.com)"},
                                    timeout=(3, 10), stream=True, allow_redirects=False)
            if response.status_code not in (301, 302, 307, 308):
                break
            target = urljoin(current_url, response.headers.get("Location", ""))
            response.close()
            target_parts = urlparse(target)
            if target_parts.scheme != "https" or target_parts.hostname not in ALLOWED_HOSTS:
                return []
            current_url = target
        with response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "").lower()
            is_pdf = "pdf" in content_type or parsed.path.lower().endswith(".pdf")
            if not is_pdf and "html" not in content_type:
                return []
            limit = 8_000_000 if is_pdf else 1_500_000
            chunks, total = [], 0
            for chunk in response.iter_content(65536):
                total += len(chunk)
                if total > limit:
                    return []
                chunks.append(chunk)
        raw = b"".join(chunks)
        if is_pdf:
            reader = PdfReader(io.BytesIO(raw))
            pages = [(page.extract_text() or "") for page in reader.pages[:35]]
            sections = [(f"page {index + 1}", text) for index, text in enumerate(pages)]
        else:
            parser = PageText()
            parser.feed(raw.decode("utf-8", errors="replace"))
            sections = [("web page", "".join(parser.parts))]
        passages = []
        for location, section in sections:
            text = re.sub(r"[ \t]+", " ", section)
            for paragraph in re.split(r"\n\s*\n|(?<=[.!?])\s+(?=[A-Z])", text):
                clean = " ".join(paragraph.split())
                if 70 <= len(clean) <= 1700:
                    passages.append({"location": location, "text": clean})
        cache.set(cache_key, passages[:200], 60 * 60 * 6)
        return passages[:200]
    except (requests.RequestException, PdfReadError, ValueError, TypeError, OSError) as error:
        logger.info("Regulatory source retrieval unavailable: %s", type(error).__name__)
        return []


def retrieve_passages(question, cards):
    """Return cited snippets, not entire documents or an open-web search."""
    terms = _tokens(question)
    candidates = []
    for card in cards:
        relevance = len(terms & _tokens(" ".join((card["title"], card["summary"], card["when"]))))
        for source in card["sources"]:
            candidates.append((relevance + len(terms & _tokens(source["title"])), source))
    chosen, seen = [], set()
    for _, source in sorted(candidates, key=lambda item: item[0], reverse=True):
        if source["url"] not in seen:
            seen.add(source["url"])
            chosen.append(source)
        if len(chosen) == 3:
            break
    ranked = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        source_passages = list(pool.map(_read_source, chosen))
    for source, passages in zip(chosen, source_passages):
        for passage in passages:
            score = len(terms & _tokens(passage["text"]))
            if score or not terms:
                ranked.append((score, {"source": source, **passage}))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [item for _, item in ranked[:6]]
