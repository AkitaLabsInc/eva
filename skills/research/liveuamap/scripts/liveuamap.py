#!/usr/bin/env python3
"""Read LiveUAMap public map pages (saved HTML) and the paid API.

Stdlib only. Subcommands:

  parse FILE      Parse saved LiveUAMap HTML (map feed or event page), filter
                  by keyword/place/time, print a cited list or JSON.
  api             Query the official LiveUAMap API when LIVEUAMAP_API_KEY is
                  set (paid: Pro $150/month, 200 requests/day).
  regions [Q]     List common LiveUAMap region page URLs.

LiveUAMap map pages are JS-rendered and block plain curl/urllib (HTTP 403);
save them with browser_exec (document.documentElement.outerHTML) or read them
with web_extract, then feed the HTML to `parse`.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser

API_URL = "https://a.liveuamap.com/api"
API_DOCS = "https://me.liveuamap.com/devapi"
API_PRICING = "https://liveuamap.com/promo/api"

NO_KEY_MESSAGE = (
    "LIVEUAMAP_API_KEY is not set. The official LiveUAMap API is paid: "
    "Pro is $150/month for 200 requests/day (Enterprise from $1,000/month); "
    f"keys come from {API_DOCS} (pricing: {API_PRICING}).\n"
    "Without a key, read public map pages with web_extract or browser_exec and "
    "run `parse` on the saved HTML."
)

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
}

REGION_HOSTS = {
    "Ukraine": "liveuamap.com",
    "World": "world.liveuamap.com",
    "Israel-Palestine": "israelpalestine.liveuamap.com",
    "Syria": "syria.liveuamap.com",
    "Iran": "iran.liveuamap.com",
    "Lebanon": "lebanon.liveuamap.com",
    "Hezbollah": "hezbollah.liveuamap.com",
    "Iraq": "iraq.liveuamap.com",
    "Yemen": "yemen.liveuamap.com",
    "Sudan": "sudan.liveuamap.com",
    "Libya": "libya.liveuamap.com",
    "Egypt": "egypt.liveuamap.com",
    "Turkiye": "turkey.liveuamap.com",
    "Middle East": "mideast.liveuamap.com",
    "Caucasus": "caucasus.liveuamap.com",
    "Russia": "russia.liveuamap.com",
    "Belarus": "belarus.liveuamap.com",
    "Moldova": "moldova.liveuamap.com",
    "Poland": "poland.liveuamap.com",
    "Baltics": "baltics.liveuamap.com",
    "Germany": "germany.liveuamap.com",
    "France": "france.liveuamap.com",
    "UK": "uk.liveuamap.com",
    "Spain": "spain.liveuamap.com",
    "Italy": "italy.liveuamap.com",
    "Europe": "europe.liveuamap.com",
    "Central and Eastern Europe": "cee.liveuamap.com",
    "USA": "usa.liveuamap.com",
    "Canada": "canada.liveuamap.com",
    "Mexico": "mexico.liveuamap.com",
    "Venezuela": "venezuela.liveuamap.com",
    "Colombia": "colombia.liveuamap.com",
    "Brazil": "brazil.liveuamap.com",
    "Latin America": "latam.liveuamap.com",
    "Caribbean": "caribbean.liveuamap.com",
    "Africa": "africa.liveuamap.com",
    "DR Congo": "drcongo.liveuamap.com",
    "Nigeria": "nigeria.liveuamap.com",
    "Ethiopia": "ethiopia.liveuamap.com",
    "Somalia": "somalia.liveuamap.com",
    "Sahel": "sahel.liveuamap.com",
    "South Africa": "southafrica.liveuamap.com",
    "Asia": "asia.liveuamap.com",
    "China": "china.liveuamap.com",
    "Taiwan": "taiwan.liveuamap.com",
    "Japan": "japan.liveuamap.com",
    "Korea": "koreas.liveuamap.com",
    "India": "india.liveuamap.com",
    "Pakistan": "pakistan.liveuamap.com",
    "Afghanistan": "afghanistan.liveuamap.com",
    "Central Asia": "centralasia.liveuamap.com",
    "Myanmar": "myanmar.liveuamap.com",
    "Thailand": "thailand.liveuamap.com",
    "Philippines": "philippines.liveuamap.com",
    "Indonesia": "indonesia.liveuamap.com",
    "Kashmir": "kashmir.liveuamap.com",
    "Epidemics": "health.liveuamap.com",
    "Energy": "energy.liveuamap.com",
    "Climate": "climate.liveuamap.com",
    "Cyberwar": "cyberwar.liveuamap.com",
    "Disasters": "disasters.liveuamap.com",
    "Trade Wars": "tradewars.liveuamap.com",
    "Weapons": "weapons.liveuamap.com",
    "Human Rights": "humanrights.liveuamap.com",
}


# ---------------------------------------------------------------------------
# Helpers


def clean_text(value) -> str:
    """Unescape HTML entities and collapse whitespace."""
    if value is None:
        return ""
    return " ".join(html.unescape(str(value)).split())


def normalize_link(url: str) -> str:
    """Make a LiveUAMap/source link absolute and tidy duplicate slashes."""
    if not url:
        return ""
    url = html.unescape(url.strip())
    if url.startswith("//"):
        url = "https:" + url
    elif url.startswith("/"):
        url = "https://liveuamap.com" + url
    url = re.sub(r"^(https?://[^/]+)/{2,}", r"\1/", url)
    return url


def parse_iso_dt(value: str):
    """Parse an ISO-8601 datetime (or date) into an aware UTC datetime."""
    if not value:
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_when(value: str, now: datetime | None = None) -> datetime:
    """Parse a CLI time: YYYY-MM-DD[THH:MM[:SS]], now, or relative 24h/7d/2w."""
    now = now or datetime.now(UTC)
    text = (value or "").strip().lower()
    if text == "now":
        return now
    m = re.fullmatch(r"(\d+)\s*([hdwm])", text)
    if m:
        amount = int(m.group(1))
        unit = m.group(2)
        delta = {
            "h": timedelta(hours=amount),
            "d": timedelta(days=amount),
            "w": timedelta(weeks=amount),
            "m": timedelta(days=30 * amount),
        }[unit]
        return now - delta
    m = re.fullmatch(
        r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ](\d{1,2}):(\d{2})(?::(\d{2}))?)?",
        text,
    )
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hour = int(m.group(4) or 0)
        minute = int(m.group(5) or 0)
        second = int(m.group(6) or 0)
        try:
            return datetime(year, month, day, hour, minute, second, tzinfo=UTC)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid date/time {value!r}: {exc}")
    raise argparse.ArgumentTypeError(
        f"invalid time {value!r}; use YYYY-MM-DD, YYYY-MM-DDTHH:MM, now, or 24h/7d"
    )


def dt_from_permalink(link: str):
    """Fallback time from a LiveUAMap permalink: /en/2027/1-january-20-slug.

    Returns (datetime|None, precision). LiveUAMap permalinks encode the UTC
    date and hour (hour is absent on older items); they never encode minutes.
    """
    if not link:
        return None, "none"
    m = re.search(
        r"/(\d{4})/(\d{1,2})-([a-z]+)(?:-(\d{1,2}))?(?=-|/|$)", link, re.IGNORECASE
    )
    if not m:
        return None, "none"
    year, day, month_name = int(m.group(1)), int(m.group(2)), m.group(3).lower()
    hour = int(m.group(4)) if m.group(4) is not None else None
    month = MONTHS.get(month_name)
    if not month or not (1 <= day <= 31):
        return None, "none"
    if hour is not None and not (0 <= hour <= 23):
        hour = None
    try:
        dt = datetime(year, month, day, hour or 0, tzinfo=UTC)
    except ValueError:
        return None, "none"
    return dt, ("hour" if hour is not None else "day")


def event_sort_key(event: dict):
    dt = parse_iso_dt(event.get("datetime") or "")
    return (dt is not None, dt.timestamp() if dt else 0.0)


def dedupe_events(events):
    seen = set()
    out = []
    for ev in events:
        key = ev.get("id") or ev.get("link") or (ev.get("title"), ev.get("datetime"))
        if key in seen:
            continue
        seen.add(key)
        out.append(ev)
    return out


def iso_utc(dt):
    return dt.astimezone(UTC).isoformat() if dt else None


# ---------------------------------------------------------------------------
# HTML parsing


class _LiveUAMapHTMLParser(HTMLParser):
    """Pull div.event nodes, clink locations, JSON-LD and meta timestamps."""

    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.events = []
        self.clinks = []
        self.ld_json = []
        self.meta_published = ""
        self.meta_description = ""
        self.page_title = ""
        self.page_time_iso = ""
        self._stack = []

    def _cur_event(self):
        for item in reversed(self._stack):
            if item.get("ev_root"):
                return item.get("event")
        return None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        classes = set((a.get("class") or "").split())

        if tag == "meta":
            prop = (a.get("property") or a.get("name") or "").lower()
            content = a.get("content") or ""
            if prop == "article:published_time" and content and not self.meta_published:
                self.meta_published = content
            elif prop == "description" and content and not self.meta_description:
                self.meta_description = content
            return

        if tag in self.VOID_TAGS:
            return

        node = {
            "tag": tag, "role": None, "buf": None, "ev": None,
            "ev_root": False, "event": None, "iso": "",
        }

        if tag == "div" and "event" in classes and (
            a.get("data-link") or a.get("data-id") or "post-" in (a.get("id") or "")
        ):
            event = {
                "id": a.get("data-id") or "",
                "link": a.get("data-link") or "",
                "class": a.get("class") or "",
                "title": "",
                "time_relative": "",
                "location": "",
                "source": "",
                "_iso": "",
            }
            self.events.append(event)
            node.update({"ev_root": True, "event": event})
            self._stack.append(node)
            return

        cur = self._cur_event()
        if cur is not None:
            node["ev"] = cur
            if tag in ("div", "span", "a") and "title" in classes and not cur["title"]:
                node["role"] = "title"
                node["buf"] = []
            elif "date_add" in classes and not cur["time_relative"]:
                node["role"] = "date_add"
                node["buf"] = []
            elif tag == "a" and "source-link" in classes and not cur["source"]:
                href = normalize_link(a.get("href") or "")
                if href:
                    cur["source"] = href
            elif tag == "time" and a.get("datetime") and not cur["_iso"]:
                cur["_iso"] = a.get("datetime", "")

        if tag == "a" and "clink" in classes and a.get("data-id"):
            self.clinks.append({
                "id": a.get("data-id"),
                "href": a.get("href") or "",
                "title": a.get("title") or "",
            })

        if tag == "script" and "application/ld+json" in (a.get("type") or "").lower():
            node["role"] = "ldjson"
            node["buf"] = []
        elif tag == "title":
            node["role"] = "page_title"
            node["buf"] = []
        elif tag == "time" and a.get("datetime") and cur is None:
            node["role"] = "page_time"
            node["iso"] = a.get("datetime", "")

        self._stack.append(node)

    def handle_data(self, data):
        for item in self._stack:
            if item.get("buf") is not None:
                item["buf"].append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        idx = None
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == tag:
                idx = i
                break
        if idx is None:
            return
        while len(self._stack) > idx:
            self._commit(self._stack.pop())

    @staticmethod
    def _set_event_text(node, text, field):
        ev = node.get("ev")
        if ev is not None and text and not ev.get(field):
            ev[field] = text

    def _commit_title(self, node, text):
        self._set_event_text(node, text, "title")

    def _commit_date_add(self, node, text):
        self._set_event_text(node, text, "time_relative")

    def _commit_ldjson(self, node, text):
        if text:
            self.ld_json.append(text)

    def _commit_page_title(self, node, text):
        if text and not self.page_title:
            self.page_title = text

    def _commit_page_time(self, node, text):
        if node.get("iso") and not self.page_time_iso:
            self.page_time_iso = node["iso"]

    _COMMIT_HANDLERS = {
        "title": _commit_title,
        "date_add": _commit_date_add,
        "ldjson": _commit_ldjson,
        "page_title": _commit_page_title,
        "page_time": _commit_page_time,
    }

    def _commit(self, node):
        handler = self._COMMIT_HANDLERS.get(node.get("role"))
        if handler is not None:
            handler(self, node, clean_text("".join(node.get("buf") or [])))

    def finish(self):
        while self._stack:
            self._commit(self._stack.pop())


def _apply_ld(event, article):
    if article.get("datePublished") and not event.get("_iso"):
        event["_iso"] = str(article["datePublished"])
    loc = article.get("contentLocation")
    if isinstance(loc, dict) and loc.get("name") and not event.get("location"):
        event["location"] = clean_text(loc["name"])
    src = article.get("isBasedOn")
    if isinstance(src, list) and src:
        src = src[0]
    if isinstance(src, str) and src and not event.get("source"):
        event["source"] = normalize_link(src)
    if article.get("headline") and not event.get("title"):
        event["title"] = clean_text(article["headline"])


def _ld_articles(blobs) -> list[dict]:
    articles = []
    for blob in blobs:
        try:
            obj = json.loads(blob)
        except ValueError:
            continue
        for item in obj if isinstance(obj, list) else [obj]:
            if isinstance(item, dict) and "NewsArticle" in str(item.get("@type", "")):
                articles.append(item)
    return articles


def parse_html(text: str):
    """Parse LiveUAMap HTML into normalized event dicts."""
    parser = _LiveUAMapHTMLParser()
    parser.feed(text)
    parser.close()
    parser.finish()

    clinks = {}
    for clink in parser.clinks:
        loc = re.sub(
            r"^event located at\s+", "", clink["title"].strip(), flags=re.IGNORECASE
        )
        entry = clinks.setdefault(clink["id"], {})
        if loc:
            entry["location"] = loc
        if clink["href"]:
            entry["link"] = normalize_link(clink["href"])

    articles = _ld_articles(parser.ld_json)
    events = list(parser.events)

    # Event page saved without its div.event: build the event from JSON-LD.
    if not events and articles:
        for article in articles:
            url = normalize_link(str(article.get("url") or article.get("mainEntityOfPage") or ""))
            event = {
                "id": _id_from_link(url),
                "link": url,
                "class": "",
                "title": "",
                "time_relative": "",
                "location": "",
                "source": "",
                "_iso": "",
            }
            _apply_ld(event, article)
            events.append(event)

    single = len(events) == 1

    for event in events:
        event["link"] = normalize_link(event.get("link") or "")
        event["source"] = normalize_link(event.get("source") or "")
        if not event.get("id"):
            event["id"] = _id_from_link(event["link"])
        clink = clinks.get(event["id"]) or {}
        if clink.get("location") and not event.get("location"):
            event["location"] = clean_text(clink["location"])
        if not event["link"] and clink.get("link"):
            event["link"] = normalize_link(clink["link"])

        if event["link"]:
            for article in articles:
                art_url = normalize_link(
                    str(article.get("url") or article.get("mainEntityOfPage") or "")
                )
                if art_url and art_url == event["link"]:
                    _apply_ld(event, article)
                    break

        iso = event.pop("_iso", "") or ""
        dt = parse_iso_dt(iso)
        precision = "minute"
        if dt is None and single and parser.page_time_iso:
            dt = parse_iso_dt(parser.page_time_iso)
        if dt is None and single and parser.meta_published:
            dt = parse_iso_dt(parser.meta_published)
        if dt is None:
            dt, precision = dt_from_permalink(event["link"])
        event["datetime"] = iso_utc(dt)
        event["time_precision"] = precision if dt else "none"
        event["title"] = clean_text(event.get("title"))
        event["location"] = clean_text(event.get("location"))
        if not event.get("time_relative"):
            event["time_relative"] = None
        event.pop("class", None)

    events = dedupe_events(events)
    events.sort(key=event_sort_key, reverse=True)
    return events


def _id_from_link(link: str) -> str:
    m = re.search(r"/post-(\d+)", link or "")
    return m.group(1) if m else ""


# ---------------------------------------------------------------------------
# Filtering and output


def filter_events(events, keywords=None, place=None, since=None, until=None, limit=None):
    terms = [
        term.strip().casefold()
        for raw in (keywords or [])
        for term in re.split(r"[,\n]", raw)
        if term.strip()
    ]
    place_cf = (place or "").strip().casefold()

    out = []
    for ev in events:
        if terms:
            haystack = " ".join([
                ev.get("title") or "",
                ev.get("location") or "",
                ev.get("source") or "",
            ]).casefold()
            if not any(term in haystack for term in terms):
                continue
        if place_cf:
            if place_cf not in (ev.get("location") or "").casefold():
                continue
        if since is not None or until is not None:
            dt = parse_iso_dt(ev.get("datetime") or "")
            if dt is None:
                continue
            if since is not None and dt < since:
                continue
            if until is not None and dt > until:
                continue
        out.append(ev)
    if limit is not None and limit >= 0:
        out = out[:limit]
    return out


def display_time(event: dict) -> str:
    dt = parse_iso_dt(event.get("datetime") or "")
    if dt is not None:
        if event.get("time_precision") == "hour":
            return dt.strftime("%Y-%m-%d ~%H:%M UTC")
        if event.get("time_precision") == "day":
            return dt.strftime("%Y-%m-%d (day) UTC")
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    rel = event.get("time_relative")
    if rel:
        return f"({rel}, no absolute time)"
    return "(undated)"


def render(events, as_json=False, total=None):
    if as_json:
        print(json.dumps(events, ensure_ascii=False, indent=2))
        return
    shown = len(events)
    suffix = f" of {total} parsed" if total is not None and total != shown else ""
    print(f"LiveUAMap events (times UTC) — {shown} shown{suffix}")
    if not events:
        print("No matching events.")
        return
    for i, ev in enumerate(events, 1):
        print(f"{i}. [{display_time(ev)}] {ev.get('title') or '(no title)'}")
        if ev.get("location"):
            print(f"   Place: {ev['location']}")
        if ev.get("link"):
            print(f"   LiveUAMap: {ev['link']}")
        if ev.get("source"):
            print(f"   Source: {ev['source']}")
        else:
            print("   Source: (no source link shown)")
        if ev.get("lat") and ev.get("lng"):
            print(f"   Coords: {ev['lat']}, {ev['lng']}")


# ---------------------------------------------------------------------------
# Paid API


class ApiError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def api_get(key: str, resid: int, count: int, timestamp: int, geojson: bool):
    params = {
        "a": "mpts",
        "resid": str(resid),
        "time": str(timestamp),
        "count": str(count),
        "key": key,
    }
    if geojson:
        params["geojson"] = "true"
    url = API_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Eva-LiveUAMap-Skill/1.0 (stdlib)",
            "Accept": "application/json, application/geo+json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            data = json.loads(raw)
        except ValueError:
            raise ApiError(97, f"HTTP {exc.code} from LiveUAMap API")
        raise _api_error_from(data, key)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ApiError(97, f"network error talking to LiveUAMap API: {exc}")

    try:
        data = json.loads(raw)
    except ValueError:
        raise ApiError(97, "LiveUAMap API returned non-JSON content")
    if isinstance(data, dict) and data.get("success") is False:
        raise _api_error_from(data, key)
    return data


def _api_error_from(data: dict, key: str):
    code = int(data.get("error_code") or 0)
    message = str(data.get("message") or "unknown error")
    if key:
        message = message.replace(key, "***")
    return ApiError(code, message)


def events_from_api_json(data: dict):
    events = []
    for venue in data.get("venues") or []:
        if not isinstance(venue, dict):
            continue
        ts = venue.get("timestamp")
        dt = None
        if ts not in (None, ""):
            try:
                dt = datetime.fromtimestamp(int(ts), tz=UTC)
            except (ValueError, OSError, OverflowError):
                dt = None
        event = {
            "id": str(venue.get("id") or ""),
            "datetime": iso_utc(dt),
            "time_precision": "minute" if dt else "none",
            "time_relative": venue.get("time") or None,
            "title": clean_text(venue.get("name") or venue.get("title") or ""),
            "location": clean_text(venue.get("location") or ""),
            "link": normalize_link(venue.get("link") or ""),
            "source": normalize_link(venue.get("source") or ""),
        }
        if venue.get("lat") not in (None, "") and venue.get("lng") not in (None, ""):
            event["lat"] = venue.get("lat")
            event["lng"] = venue.get("lng")
        events.append(event)
    events = dedupe_events(events)
    events.sort(key=event_sort_key, reverse=True)
    return events


def events_from_geojson(data: dict):
    events = []
    for feature in data.get("features") or []:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") or {}
        text = clean_text(props.get("title") or props.get("message") or props.get("name") or "")
        urls = re.findall(r"https?://[^\s\"'<>]+", text)
        link = normalize_link(urls[0]) if urls else ""
        title = clean_text(re.sub(r"https?://\S+", " ", text))
        ts = props.get("timestamp") or feature.get("timestamp")
        dt = None
        if ts not in (None, ""):
            try:
                dt = datetime.fromtimestamp(int(ts), tz=UTC)
            except (ValueError, OSError, OverflowError):
                dt = None
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates") or []
        event = {
            "id": str(props.get("id") or ""),
            "datetime": iso_utc(dt),
            "time_precision": "minute" if dt else "none",
            "time_relative": None,
            "title": title,
            "location": clean_text(props.get("location") or props.get("place") or ""),
            "link": link,
            "source": normalize_link(props.get("source") or ""),
        }
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            event["lng"], event["lat"] = coords[0], coords[1]
        events.append(event)
    events = [ev for ev in events if ev["title"] or ev["link"]]
    events = dedupe_events(events)
    events.sort(key=event_sort_key, reverse=True)
    return events


# ---------------------------------------------------------------------------
# CLI


def _add_filter_args(parser):
    parser.add_argument(
        "--keyword", action="append", default=[],
        help="case-insensitive substring (title/place/source); repeatable or comma-separated; any match",
    )
    parser.add_argument("--place", default="", help="substring match on the event location")
    parser.add_argument("--since", type=parse_when, default=None, help="UTC start: YYYY-MM-DD[THH:MM], 24h, 7d")
    parser.add_argument("--until", type=parse_when, default=None, help="UTC end: YYYY-MM-DD[THH:MM], now")
    parser.add_argument("--limit", type=int, default=None, help="maximum events to print")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a readable list")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="liveuamap.py",
        description="Read LiveUAMap map pages (saved HTML) and the paid API.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="parse saved LiveUAMap HTML (feed or event page)")
    p_parse.add_argument("file", nargs="?", default="-", help="HTML file, or - for stdin (default)")
    _add_filter_args(p_parse)

    p_api = sub.add_parser("api", help="query the official API (needs LIVEUAMAP_API_KEY)")
    p_api.add_argument("--resid", type=int, required=True, help="region id from the API console")
    p_api.add_argument("--count", type=int, default=30, help="events to request (1-200; default 30)")
    p_api.add_argument("--time", type=parse_when, default=None, help="UTC time cursor (default now)")
    p_api.add_argument("--geojson", action="store_true", help="request GeoJSON instead of JSON venues")
    _add_filter_args(p_api)

    p_regions = sub.add_parser("regions", help="list common region page URLs")
    p_regions.add_argument("query", nargs="?", default="", help="filter by name or host")
    return parser


def cmd_parse(args) -> int:
    if args.file == "-":
        text = sys.stdin.read()
    else:
        try:
            with open(args.file, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError as exc:
            print(f"Could not read {args.file}: {exc}", file=sys.stderr)
            return 2

    events = parse_html(text)
    if not events:
        print(
            "No LiveUAMap events found in the input. Pass HTML saved from a LiveUAMap "
            "map or event page (browser_exec: document.documentElement.outerHTML); "
            "web_extract markdown is not parseable HTML.",
            file=sys.stderr,
        )
        return 2

    selected = filter_events(
        events, keywords=args.keyword, place=args.place,
        since=args.since, until=args.until, limit=args.limit,
    )
    render(selected, as_json=args.json, total=len(events))
    return 0


def cmd_api(args) -> int:
    key = os.environ.get("LIVEUAMAP_API_KEY", "").strip()
    if not key:
        print(NO_KEY_MESSAGE, file=sys.stderr)
        return 3
    if not (1 <= args.count <= 200):
        print("--count must be between 1 and 200", file=sys.stderr)
        return 2
    cursor = args.time or datetime.now(UTC)
    timestamp = int(cursor.timestamp())

    try:
        data = api_get(key, args.resid, args.count, timestamp, args.geojson)
    except ApiError as exc:
        print(f"LiveUAMap API error: {exc.message} (code {exc.code})", file=sys.stderr)
        if exc.code in (100, 101):
            print(
                "API key missing or rejected. The official API is paid (Pro $150/month, "
                f"200 requests/day; Enterprise from $1,000/month). Get a key at {API_DOCS}.",
                file=sys.stderr,
            )
            return 3
        return 4

    if isinstance(data, dict) and (
        data.get("type") == "FeatureCollection" or "features" in data
    ):
        events = events_from_geojson(data)
        got = len(events)
    else:
        events = events_from_api_json(data)
        got = len(data.get("venues") or []) if isinstance(data, dict) else 0

    selected = filter_events(
        events, keywords=args.keyword, place=args.place,
        since=args.since, until=args.until, limit=args.limit,
    )
    if args.geojson and not selected:
        print(
            "Note: GeoJSON features may not include timestamps, so --since/--until can "
            "filter everything out; query without --geojson for dated events.",
            file=sys.stderr,
        )
    render(selected, as_json=args.json, total=got or None)
    return 0


def cmd_regions(args) -> int:
    query = (args.query or "").strip().casefold()
    rows = [
        (name, host) for name, host in REGION_HOSTS.items()
        if not query or query in name.casefold() or query in host.casefold()
    ]
    if not rows:
        print("No region matched. Full list: the region menu on any map page.")
        return 0
    width = max(len(name) for name, _ in rows)
    for name, host in rows:
        print(f"{name.ljust(width)}  https://{host}/en")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "parse":
        return cmd_parse(args)
    if args.command == "api":
        return cmd_api(args)
    if args.command == "regions":
        return cmd_regions(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
