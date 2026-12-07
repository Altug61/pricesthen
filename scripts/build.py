"""Build the static PricesThen site from data/cpi.json into dist/.

Run: python scripts/build.py      (stdlib only, no dependencies)
"""
import html
import json
import pathlib
import re
import shutil
import statistics

from countries import CURRENCY, EUROZONE, FEATURED, LEGACY, NAMES, YEAR_PAGES

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SITE = CONFIG["site_url"].rstrip("/")
BASE = CONFIG.get("base_path", "").rstrip("/")  # e.g. "/pricesthen" on a GitHub project site


def rebase(doc):
    """Prefix root-relative links with BASE so the site works under a sub-path."""
    if not BASE:
        return doc
    doc = re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{BASE}/', doc)
    return doc.replace("<head>", f'<head><script>window.PT_BASE="{BASE}"</script>', 1)
BRAND = CONFIG["brand"]
RAW = json.loads((ROOT / "data" / "cpi.json").read_text(encoding="utf-8"))
FETCHED = RAW["fetched"]
e = html.escape


# ---------------------------------------------------------------- data model
def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")


class Country:
    def __init__(self, iso3, d):
        self.iso3 = iso3
        self.name = NAMES.get(iso3, d["name"])
        self.slug = slugify(self.name)
        self.region, self.income, self.source = d["region"], d["income"], d["source"]
        self.cpi = {int(y): v for y, v in d["cpi"].items() if v > 0}
        self.years = sorted(self.cpi)
        self.first, self.last = self.years[0], self.years[-1]
        sym, one, many = CURRENCY.get(iso3, ("", "unit of local currency", "units of local currency"))
        self.sym, self.cur1, self.curn = sym, one, many
        self.legacy = LEGACY.get(iso3)

    def money(self, v, digits=None):
        if digits is None:
            digits = 0 if abs(v) >= 1000 or (abs(v) >= 1 and float(v).is_integer()) else 2
        s = f"{v:,.{digits}f}"
        if self.sym:
            return f"{self.sym}{s}" if len(self.sym) <= 2 or self.sym in ("C$", "A$", "R$") else f"{self.sym} {s}"
        return f"{s} {self.curn}"

    def factor(self, a, b):
        return self.cpi[b] / self.cpi[a]

    def inflation(self, y):  # annual % change, or None
        if y - 1 in self.cpi:
            return (self.cpi[y] / self.cpi[y - 1] - 1) * 100

    def avg_rate(self, a, b):
        return ((self.cpi[b] / self.cpi[a]) ** (1 / (b - a)) - 1) * 100 if b > a else 0.0

    @property
    def url(self):
        return f"/{self.slug}/"


COUNTRIES = sorted((Country(k, v) for k, v in RAW["countries"].items()), key=lambda c: c.name)
BY_ISO = {c.iso3: c for c in COUNTRIES}


# ------------------------------------------------------------------ helpers
def fmt_rate(r):
    return f"{r:,.0f}" if r >= 100 and r == int(r) else f"{r:,g}"


def times(f):
    return f"{f:,.0f}" if f >= 1000 else f"{f:,.1f}"


def pct(v, digits=1):
    return f"{v:,.{digits}f}%"


def nice_amount(c):
    """A round starting amount people actually search for."""
    return 100


def svg_line(c, start=None, w=760, h=260):
    """Purchasing power of one unit of money from `start`, as an inline SVG."""
    start = start or c.first
    ys = [y for y in c.years if y >= start]
    vals = [c.cpi[start] / c.cpi[y] * 100 for y in ys]
    lo, hi = 0, max(vals)
    px = lambda i: 48 + i * (w - 64) / max(1, len(ys) - 1)
    py = lambda v: 16 + (hi - v) * (h - 48) / (hi - lo or 1)
    pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(vals))
    area = f"48,{py(0):.1f} {pts} {px(len(ys)-1):.1f},{py(0):.1f}"
    grid = "".join(
        f'<line x1="48" x2="{w-16}" y1="{py(t):.1f}" y2="{py(t):.1f}" class="g"/>'
        f'<text x="40" y="{py(t)+4:.1f}" text-anchor="end">{t:g}</text>' for t in (0, 25, 50, 75, 100))
    step = max(1, round(len(ys) / 8 / 5) * 5) if len(ys) > 16 else 2
    xt = "".join(f'<text x="{px(i):.1f}" y="{h-8}" text-anchor="middle">{y}</text>'
                 for i, y in enumerate(ys) if (y % step == 0) or i == len(ys) - 1 and y % step > step / 2)
    label = (f"Line chart: purchasing power of {c.cur1 if c.sym else 'one unit'} from {start}, "
             f"falling to {vals[-1]:.1f} percent of its {start} value by {ys[-1]}.")
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}">{grid}'
            f'<polygon points="{area}" class="a"/><polyline points="{pts}" class="l"/>{xt}</svg>')


def svg_bars(c, w=760, h=220):
    ys = [y for y in c.years if c.inflation(y) is not None]
    vals = [c.inflation(y) for y in ys]
    cap = sorted(abs(v) for v in vals)[int(len(vals) * 0.95) - 1] if len(vals) > 20 else max(map(abs, vals))
    cap = max(cap, 5)
    if max(vals) <= cap * 3:  # clip only true outliers such as hyperinflation years
        cap = max(vals)
    top = max(min(max(vals), cap), 1)
    bot = min(min(vals), 0)
    py = lambda v: 12 + (top - max(min(v, top), bot)) * (h - 40) / (top - bot)
    bw = (w - 64) / len(ys)
    bars = "".join(
        f'<rect x="{48 + i*bw:.1f}" y="{min(py(v), py(0)):.1f}" width="{max(bw-1,1):.1f}" '
        f'height="{abs(py(v)-py(0)):.1f}" class="{"n" if v < 0 else ("x" if v > top else "b")}">'
        f'<title>{y}: {v:.1f}%</title></rect>' for i, (y, v) in enumerate(zip(ys, vals)))
    ticks = sorted({0, round(top / 2), round(top)})
    grid = "".join(f'<line x1="48" x2="{w-16}" y1="{py(t):.1f}" y2="{py(t):.1f}" class="g"/>'
                   f'<text x="40" y="{py(t)+4:.1f}" text-anchor="end">{t}%</text>' for t in ticks)
    xt = "".join(f'<text x="{48 + i*bw + bw/2:.1f}" y="{h-6}" text-anchor="middle">{y}</text>'
                 for i, y in enumerate(ys) if y % 10 == 0)
    note = f" Bars above {top:.0f}% are cut off and drawn darker." if max(vals) > top else ""
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="Bar chart of annual inflation in '
            f'{e(c.name)}, {ys[0]} to {ys[-1]}.{note}">{grid}{bars}{xt}</svg>'), note


# -------------------------------------------------------------------- facts
def country_facts(c):
    infl = {y: c.inflation(y) for y in c.years if c.inflation(y) is not None}
    worst = max(infl, key=infl.get)
    best = min(infl, key=infl.get)
    deflation = [y for y, v in infl.items() if v < 0]
    decades = {}
    for d0 in range((c.first // 10) * 10, c.last + 1, 10):
        a, b = max(d0, c.first), min(d0 + 9, c.last)
        if b - a >= 4 and a in c.cpi and b in c.cpi:
            decades[d0] = c.avg_rate(a, b)
    return dict(infl=infl, worst=worst, best=best, deflation=deflation, decades=decades,
                median=statistics.median(infl.values()), total=c.factor(c.first, c.last))


def peers(c, start):
    """Same start year in other well-known economies, for context."""
    out = []
    for iso in ("USA", "GBR", "DEU", "JPN", "IND", "TUR"):
        p = BY_ISO.get(iso)
        if p and p is not c and start in p.cpi:
            out.append((p, p.factor(start, p.last), p.last))
    return out[:4]


# ------------------------------------------------------------------- layout
CSS_V = "1"


def page(path, title, desc, body, schema=None, canonical=True):
    url = SITE + path
    ld = f'<script type="application/ld+json">{json.dumps(schema)}</script>' if schema else ""
    ads = ""
    if CONFIG.get("adsense_client"):
        ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client='
               f'{e(CONFIG["adsense_client"])}" crossorigin="anonymous"></script>')
    analytics = CONFIG.get("analytics_snippet", "")
    doc = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
{f'<link rel="canonical" href="{url}">' if canonical else '<meta name="robots" content="noindex">'}
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:url" content="{url}">
<meta property="og:site_name" content="{e(BRAND)}"><meta name="twitter:card" content="summary">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/style.css?v={CSS_V}">{ld}{ads}{analytics}
</head><body>
<header class="top"><div class="wrap"><a class="logo" href="/"><span>◷</span> {e(BRAND)}</a>
<nav><a href="/countries/">Countries</a><a href="/rankings/">Rankings</a><a href="/embed/">Free widget</a><a href="/about/">Method</a></nav></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap"><p>{e(BRAND)} turns official consumer price indexes into plain answers about what money was worth.
Data: World Bank and US Bureau of Labor Statistics, updated {FETCHED}.</p>
<p><a href="/about/">Methodology &amp; sources</a> · <a href="/privacy/">Privacy</a> · <a href="/countries/">All countries</a> · <a href="/data/">Download the data</a></p></div></footer>
<script src="/app.js?v={CSS_V}" defer></script>
</body></html>"""
    out = DIST / path.lstrip("/") / "index.html" if path.endswith("/") else DIST / path.lstrip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rebase(doc), encoding="utf-8")
    if canonical:
        SITEMAP.append(path)


SITEMAP = []


def ad_slot(name):
    if not CONFIG.get("adsense_client") or not CONFIG.get("ad_slots", {}).get(name):
        return ""
    return (f'<div class="ad"><ins class="adsbygoogle" style="display:block" data-ad-client="{e(CONFIG["adsense_client"])}" '
            f'data-ad-slot="{e(CONFIG["ad_slots"][name])}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
            f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>')


def calculator(c=None, start=None, amount=100):
    """The interactive calculator. Works without JS as a static answer line."""
    c = c or BY_ISO["USA"]
    start = start or (1970 if 1970 in c.cpi else c.first)
    val = amount * c.factor(start, c.last)
    L = c.legacy
    if L and L.get("since", c.first) <= start < L["switch"]:
        answer = "Calculating…"  # the page text states the old-currency answer
    else:
        answer = f"{c.money(amount)} in {start} is worth <b>{c.money(val)}</b> in {c.last}."
    opts = "".join(f'<option value="{x.iso3}"{" selected" if x is c else ""}>{e(x.name)}</option>' for x in COUNTRIES)
    return f"""<form class="calc" data-country="{c.iso3}" data-from="{start}" data-to="{c.last}" onsubmit="return false">
<div class="row"><label>Country<select name="country">{opts}</select></label>
<label>Amount<input name="amount" type="number" min="0" step="any" value="{amount}" inputmode="decimal"></label></div>
<div class="row"><label>From year<select name="from"></select></label>
<label>To year<select name="to"></select></label></div>
<p class="answer" aria-live="polite">{answer}</p>
<p class="sub" aria-live="polite"></p>
</form>"""


def breadcrumbs(items):
    links = " › ".join(f'<a href="{u}">{e(t)}</a>' if u else e(t) for t, u in items)
    schema = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": t, **({"item": SITE + u} if u else {})}
        for i, (t, u) in enumerate(items)]}
    return f'<p class="crumbs">{links}</p>', schema


def faq_schema(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", a)}}
        for q, a in qas]}


def faq_html(qas):
    return "<h2>Questions people ask</h2>" + "".join(f"<details><summary>{e(q)}</summary><p>{a}</p></details>" for q, a in qas)


# --------------------------------------------------------------- page types
def legacy_note(c):
    L = c.legacy
    if not L:
        return ""
    since = L.get("since", c.first)
    if c.iso3 in EUROZONE:
        return (f'<p class="note"><b>Before the euro.</b> {e(c.name)} priced things in the {e(L["name"])} until '
                f'{L["switch"]}. The index below is continuous, so figures for earlier years are shown in today\'s euros. '
                f'To convert an old amount, divide by {fmt_rate(L["rate"])} (the fixed rate: {fmt_rate(L["rate"])} {e(L["name"])} = €1). '
                f'The calculator does this for you when you pick a year before {L["switch"]}.</p>')
    return (f'<p class="note"><b>Currency change.</b> In {L["switch"]} {e(c.name)} replaced the {e(L["name"])} with '
            f'today\'s currency at {fmt_rate(L["rate"])} old units to one new unit. Amounts for {since}–{L["switch"]-1} below are '
            f'in today\'s units; the calculator also converts an old-currency amount when you pick a year in that range.</p>')


def country_page(c):
    f = country_facts(c)
    start = 1970 if 1970 in c.cpi else c.first
    since2000 = c.factor(2000, c.last) if 2000 in c.cpi else None
    last_inf = f["infl"].get(c.last)
    crumbs, bc = breadcrumbs([("Home", "/"), ("Countries", "/countries/"), (c.name, None)])
    lead = (f"Prices in {e(c.name)} were <b>{times(f['total'])} times</b> higher in {c.last} than in {c.first}"
            f"{', an average of ' + pct(c.avg_rate(c.first, c.last)) + ' a year' if c.last > c.first else ''}.")
    bits = []
    if last_inf is not None:
        bits.append(f"Inflation in {c.last} was {pct(last_inf)}.")
    if since2000:
        bits.append(f"Something that cost {c.money(100)} in 2000 cost about {c.money(100*since2000)} in {c.last}.")
    bits.append(f"The worst year on record here was {f['worst']}, when prices rose {pct(f['infl'][f['worst']])}.")
    if f["deflation"]:
        n = len(f["deflation"])
        bits.append(f"Prices actually fell in {n} year{'s' if n > 1 else ''}"
                    f"{' (' + ', '.join(map(str, f['deflation'][-5:])) + ')' if n <= 5 else ', most recently in ' + str(f['deflation'][-1])}.")
    dec_rows = "".join(f"<tr><td>{d}s</td><td>{pct(v)}</td></tr>" for d, v in f["decades"].items())
    bars, bars_note = svg_bars(c)
    rows = []
    for y in reversed(c.years):
        i = c.inflation(y)
        val = 100 * c.factor(y, c.last)
        link = f'<a href="{c.url}{y}/">{y}</a>' if c.iso3 in YEAR_PAGES and y < c.last else str(y)
        rows.append(f"<tr><td>{link}</td><td>{'' if i is None else pct(i)}</td><td>{c.cpi[y]:,.2f}</td>"
                    f"<td>{c.money(val)}</td></tr>")
    qas = [
        (f"How much is {c.money(100)} from {start} worth today in {c.name}?",
         f"{c.money(100)} in {start} has the same buying power as about {c.money(100*c.factor(start, c.last))} in {c.last}, "
         f"based on {e(c.source)} consumer price data."),
        (f"What was the inflation rate in {c.name} in {c.last}?",
         f"Consumer prices rose {pct(last_inf)} in {c.last}." if last_inf is not None else "No figure published yet."),
        (f"What was the highest inflation in {c.name}?",
         f"The highest annual rate in this data is {pct(f['infl'][f['worst']])} in {f['worst']}. "
         f"The median year since {c.first+1} saw {pct(f['median'])}."),
    ]
    schema = [bc, faq_schema(qas), {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": f"Consumer price index and inflation, {c.name}, {c.first}–{c.last}",
        "description": f"Annual consumer price index and inflation rate for {c.name}.",
        "url": SITE + c.url, "temporalCoverage": f"{c.first}/{c.last}", "spatialCoverage": c.name,
        "isBasedOn": c.source, "license": "https://creativecommons.org/licenses/by/4.0/",
        "creator": {"@type": "Organization", "name": BRAND},
        "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{SITE}/data/{c.iso3}.json"}}]
    body = f"""{crumbs}
<h1>Inflation calculator for {e(c.name)}</h1>
<p class="lead">{lead}</p>
{calculator(c, start)}
{legacy_note(c)}
<p>{' '.join(bits)}</p>
{ad_slot("country_top")}
<h2>What {c.money(100) if c.sym else '100 units'} from {c.first} buys over time</h2>
<p>The line shows how much of its {c.first} buying power a sum of money kept. At 100 it buys everything it did; at 50 it buys half.</p>
{svg_line(c)}
<h2>Inflation year by year</h2>
{bars}<p class="small">Annual change in consumer prices.{bars_note}</p>
<h2>Average inflation by decade</h2>
<table class="t narrow"><thead><tr><th>Decade</th><th>Average a year</th></tr></thead><tbody>{dec_rows}</tbody></table>
<h2>Full table, {c.first}–{c.last}</h2>
<p>The last column answers: what would {c.money(100)} from that year be worth in {c.last}?</p>
<div class="scroll"><table class="t"><thead><tr><th>Year</th><th>Inflation</th><th>Price index</th><th>{c.money(100)} then = in {c.last}</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
{ad_slot("country_bottom")}
{faq_html(qas)}
<p class="small">Source: {e(c.source)}. Index values are annual averages; the World Bank series uses 2010 = 100.
<a href="/about/">How we calculate</a>.</p>"""
    title = f"{c.name} Inflation Calculator ({c.first}–{c.last}) | {BRAND}"
    desc = (f"What is money from any year worth today in {c.name}? Free calculator plus inflation by year, "
            f"{c.first}–{c.last}, from official consumer price data.")
    page(c.url, title, desc, body, schema)


def year_page(c, y):
    L = c.legacy if c.legacy and c.legacy.get("since", c.first) <= y < c.legacy["switch"] else None
    div = L["rate"] if L else 1          # old units per today's unit
    scale = div if div >= 100 else 1     # 1,000,000 old lira reads better than 100
    amt = 100

    def then(v, x=y):
        """Format an amount as it was written in year x."""
        if L and x < L["switch"]:
            return f"{v:,.0f} {L['name']}" if v >= 100 else f"{v:,.2f} {L['name']}"
        return c.money(v)

    def now(v_then, x):
        """Value in year x of v_then held in year y, in the currency used in year x."""
        r = c.factor(y, x)
        return then(v_then * r, x) if L and x < L["switch"] else c.money(v_then / div * r)

    if scale > 1:
        amt = scale
    val = amt / div * c.factor(y, c.last)
    loss = (1 - 1 / c.factor(y, c.last)) * 100
    avg = c.avg_rate(y, c.last)
    crumbs, bc = breadcrumbs([("Home", "/"), (c.name, c.url), (str(y), None)])
    milestones = sorted({x for x in c.years if x > y and (x % 5 == 0 or x == c.last or x == y + 1)})
    trows = "".join(f"<tr><td>{x}</td><td>{now(amt, x)}</td><td>{pct((c.factor(y, x)-1)*100, 0)}</td></tr>"
                    for x in milestones)
    amounts = [a * scale for a in (1, 5, 10, 20, 50, 100, 500, 1000, 10000, 100000)]
    arows = "".join(f"<tr><td>{then(a)}</td><td>{now(a, c.last)}</td></tr>" for a in amounts)
    back = 100 * div / c.factor(y, c.last)
    peer = peers(c, y)
    peer_txt = ""
    if peer:
        peer_txt = "<h2>The same years elsewhere</h2><ul>" + "".join(
            f'<li>In <a href="{p.url}">{e(p.name)}</a>, prices rose {pct((f-1)*100, 0)} between {y} and {last} '
            f'({pct(p.avg_rate(y, last))} a year).</li>' for p, f, last in peer) + "</ul>"
    legacy = ""
    if L:
        legacy = (f'<p class="note"><b>Old and new money.</b> In {y} prices in {e(c.name)} were in the {e(L["name"])}. '
                  f'It was replaced in {L["switch"]} at {fmt_rate(L["rate"])} {e(L["name"])} = {c.money(1)}, so {then(amt)} '
                  f'equals {c.money(amt / div)} in today&#8217;s currency before any inflation. Every figure on this page applies that rate.</p>')
    nav = []
    if y - 1 in c.cpi:
        nav.append(f'<a href="{c.url}{y-1}/">← {y-1}</a>')
    if y + 1 < c.last:
        nav.append(f'<a href="{c.url}{y+1}/">{y+1} →</a>')
    qas = [
        (f"How much is {then(amt)} from {y} worth today?",
         f"About {c.money(val)} in {c.last}. Prices in {c.name} rose {pct((c.factor(y, c.last)-1)*100, 0)} over that time."),
        (f"How much buying power has money from {y} lost?",
         f"Money from {y} buys {pct(100-loss)} of what it used to, a loss of {pct(loss)}."),
        (f"What was the average inflation rate since {y}?", f"{pct(avg, 2)} a year from {y} to {c.last}."),
    ]
    infl_y = c.inflation(y)
    body = f"""{crumbs}
<h1>{then(amt)} in {y} is worth {c.money(val)} today</h1>
<p class="lead">In {e(c.name)}, {then(amt)} from {y} has the same buying power as <b>{c.money(val)}</b> in {c.last}.
Prices rose {pct((c.factor(y, c.last)-1)*100, 0)} in that time, an average of {pct(avg, 2)} a year.
{f'Inflation in {y} itself was {pct(infl_y)}.' if infl_y is not None else ''}</p>
{calculator(c, y, amt)}
{legacy}
<p>Turned around, {c.money(100)} in {c.last} would have bought what {then(back)} bought in {y}.
Money kept under a mattress since {y} has lost {pct(loss)} of its value.</p>
{ad_slot("year_top")}
<h2>{then(amt)} from {y}, year by year</h2>
<table class="t narrow"><thead><tr><th>Year</th><th>Same buying power</th><th>Total inflation</th></tr></thead><tbody>{trows}</tbody></table>
<h2>Other amounts from {y}</h2>
<table class="t narrow"><thead><tr><th>In {y}</th><th>In {c.last}</th></tr></thead><tbody>{arows}</tbody></table>
<h2>Buying power since {y}</h2>
{svg_line(c, y)}
{peer_txt}
{faq_html(qas)}
<p class="pager">{' · '.join(nav)}</p>
<p class="small">Source: {e(c.source)}. <a href="{c.url}">All years for {e(c.name)}</a>.</p>"""
    title = f"{then(amt)} in {y} Worth Today ({c.name}) | {BRAND}"
    desc = (f"{then(amt)} in {y} is worth {c.money(val)} in {c.last} in {c.name}. Inflation since {y}: "
            f"{pct((c.factor(y, c.last)-1)*100, 0)}, {pct(avg, 2)} a year. Calculator and tables.")
    page(f"{c.url}{y}/", title, desc, body, [bc, faq_schema(qas)])


def rankings_page():
    rows = []
    for c in COUNTRIES:
        if 2000 in c.cpi and c.last >= 2023:
            rows.append((c, c.factor(2000, c.last), c.avg_rate(2000, c.last), c.inflation(c.last)))
    rows.sort(key=lambda r: -r[1])
    tr = "".join(
        f'<tr><td>{i+1}</td><td><a href="{c.url}">{e(c.name)}</a></td><td>{f:,.1f}×</td><td>{pct(a)}</td>'
        f'<td>{pct((1-1/f)*100)}</td><td>{"" if li is None else pct(li)}</td></tr>'
        for i, (c, f, a, li) in enumerate(rows))
    crumbs, bc = breadcrumbs([("Home", "/"), ("Rankings", None)])
    med = statistics.median(r[1] for r in rows)
    body = f"""{crumbs}<h1>Where money lost the most value since 2000</h1>
<p class="lead">{len(rows)} countries ranked by how much consumer prices rose from 2000 to their latest year.
In the median country prices are {med:.1f} times their 2000 level. Click a column to sort.</p>
<div class="scroll"><table class="t sortable"><thead><tr><th>#</th><th>Country</th><th>Prices vs 2000</th><th>Average a year</th>
<th>Buying power lost</th><th>Latest year</th></tr></thead><tbody>{tr}</tbody></table></div>
<p class="small">Countries without a 2000 value or with no figure since 2023 are left out. Source: World Bank WDI, US BLS.</p>"""
    page("/rankings/", f"Inflation Since 2000 by Country: Full Ranking | {BRAND}",
         f"How much prices rose from 2000 to today in {len(rows)} countries, ranked, with average yearly inflation and buying power lost.",
         body, bc)


def countries_page():
    by_region = {}
    for c in COUNTRIES:
        by_region.setdefault(c.region, []).append(c)
    blocks = "".join(
        f"<h2>{e(r)}</h2><ul class='cols'>" + "".join(f'<li><a href="{c.url}">{e(c.name)}</a></li>' for c in cs) + "</ul>"
        for r, cs in sorted(by_region.items()))
    crumbs, bc = breadcrumbs([("Home", "/"), ("Countries", None)])
    page("/countries/", f"Inflation Calculators for {len(COUNTRIES)} Countries | {BRAND}",
         f"Pick a country to see what its money from any year is worth today. {len(COUNTRIES)} countries, official data.",
         f"{crumbs}<h1>Inflation calculators by country</h1><p class='lead'>{len(COUNTRIES)} countries with official consumer price data.</p>{blocks}", bc)


def home_page():
    us = BY_ISO["USA"]
    cards = "".join(
        f'<a class="card" href="{c.url}"><b>{e(c.name)}</b><span>{c.money(100)} in 2000 → {c.money(100*c.factor(2000, c.last))}</span></a>'
        for c in (BY_ISO[i] for i in FEATURED if i in BY_ISO) if 2000 in c.cpi)
    pop = "".join(f'<li><a href="{us.url}{y}/">$100 in {y}</a></li>' for y in (1913, 1920, 1929, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020))
    schema = {"@context": "https://schema.org", "@type": "WebApplication", "name": BRAND, "url": SITE + "/",
              "applicationCategory": "FinanceApplication", "operatingSystem": "Any",
              "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
              "description": "Free inflation calculator for 180+ countries using official consumer price data."}
    body = f"""<h1>What was money worth back then?</h1>
<p class="lead">Pick a country and two years. {BRAND} uses official consumer price indexes for {len(COUNTRIES)} countries to show what an amount of money from one year buys in another.</p>
{calculator(us, 1970)}
{ad_slot("home_top")}
<h2>100 from 2000, today</h2><div class="cards">{cards}</div>
<p><a href="/countries/">See all {len(COUNTRIES)} countries →</a> · <a href="/rankings/">Where money lost the most value since 2000 →</a></p>
<h2>Popular US lookups</h2><ul class="cols">{pop}</ul>
<h2>How it works</h2>
<p>A consumer price index tracks what a typical basket of goods and services costs each year. If the index is twice as high in one year as another, you need twice as much money to buy the same things. We divide one year's index by the other and multiply by your amount. That is the whole method, and every number links back to a public source.</p>"""
    page("/", f"{BRAND}: Inflation Calculator for {len(COUNTRIES)} Countries",
         f"Free inflation calculator: what money from any year is worth today, for {len(COUNTRIES)} countries, with official data back to 1913 for the US.", body, schema)


def static_pages():
    body = f"""<h1>Methodology and sources</h1>
<h2>The calculation</h2><p>value in year B = amount × CPI(B) ÷ CPI(A). The consumer price index (CPI) measures the price of a fixed basket of goods and services bought by households.
Average yearly inflation between two years is (CPI(B) ÷ CPI(A))^(1 ÷ years) − 1.</p>
<h2>Sources</h2><ul>
<li><b>United States, 1913 onward:</b> US Bureau of Labor Statistics, CPI for All Urban Consumers (CPI-U), not seasonally adjusted, annual average of monthly values (FRED series CPIAUCNS). The 2025 average uses 11 months because the October 2025 index was never collected during the federal government shutdown.</li>
<li><b>All other countries, 1960 onward:</b> World Bank World Development Indicators, series FP.CPI.TOTL (consumer price index, 2010 = 100), which compiles IMF International Financial Statistics and national statistics offices.</li></ul>
<p>Data was last refreshed on {FETCHED} and is refreshed automatically each month. Download it at <a href="/data/">/data/</a> (CC BY 4.0, credit the original sources).</p>
<h2>Limits</h2><ul>
<li>A CPI is an average. Your own costs (rent, school fees, a car) may have risen faster or slower.</li>
<li>Annual averages smooth out swings inside a year.</li>
<li>When a country changed its currency, the index stays continuous. We note the fixed conversion rate on the page and the calculator applies it for years before the change.</li>
<li>Some countries (for example Argentina and Venezuela) are missing because the World Bank does not publish a reliable series for them.</li></ul>
<h2>Who runs this</h2><p>{BRAND} is an independent project. It is not financial advice. Corrections are welcome: open an issue on the project page.</p>"""
    page("/about/", f"Methodology and Sources | {BRAND}", "How the inflation calculator works, which official data it uses and its limits.", body)
    priv = f"""<h1>Privacy</h1><p>{BRAND} does not ask for, store or sell personal information. Calculations run in your browser.</p>
<p>If advertising is shown, Google and its partners may use cookies to serve ads based on your visits to this and other sites. You can opt out of personalised advertising at <a href="https://adssettings.google.com" rel="nofollow">Google Ads Settings</a>. Visitor counts, if collected, are aggregate and cookie-free.</p>"""
    page("/privacy/", f"Privacy | {BRAND}", "Privacy policy.", priv)
    # Privacy policy for the owner's personal OAuth app (linked from its Google consent screen); kept out of search and the sitemap.
    oauth_priv = """<h1>Florin Files Analytics: Privacy Policy</h1>
<p>Last updated: 7 December 2026</p>
<p>Florin Files Analytics is a personal OAuth application. It is used only by its owner, to read the owner's own YouTube channel data. It is not offered to the public.</p>
<h2>Data accessed</h2><p>With the owner's consent, the app reads the owner's own YouTube Analytics reports and basic channel and video information through these read-only Google permissions:</p>
<ul><li><code>yt-analytics.readonly</code>: YouTube Analytics reports</li><li><code>youtube.readonly</code>: channel and video details</li></ul>
<p>The app cannot upload, edit or delete anything on YouTube.</p>
<h2>How the data is used</h2><p>The data is used only to produce performance reports for the owner's own channel.</p>
<h2>Sharing</h2><p>The data is not shared with anyone and is not sold to third parties.</p>
<h2>Revoking access</h2><p>Access can be revoked at any time in <a href="https://myaccount.google.com/permissions" rel="nofollow">Google Account permissions</a>.</p>
<h2>Contact</h2><p><a href="mailto:altugishak2@gmail.com">altugishak2@gmail.com</a></p>"""
    page("/privacy.html", "Florin Files Analytics: Privacy Policy", "Privacy policy of the Florin Files Analytics app.", oauth_priv, canonical=False)
    embed = f"""<h1>Free inflation calculator for your website</h1>
<p class="lead">Add a working inflation calculator for any of {len(COUNTRIES)} countries to your blog, school page or newsletter. It is free, has no ads and loads in a few kilobytes.</p>
<p>Copy this code and paste it into your page. Change <code>c=USA</code> to another country code (for example <code>GBR</code>, <code>IND</code>, <code>TUR</code>).</p>
<textarea class="code" rows="4" readonly>&lt;iframe src="{SITE}/widget/?c=USA" width="100%" height="260" style="border:1px solid #ddd;border-radius:8px;max-width:520px" title="Inflation calculator" loading="lazy"&gt;&lt;/iframe&gt;
&lt;p style="font-size:12px"&gt;Inflation calculator by &lt;a href="{SITE}/"&gt;{BRAND}&lt;/a&gt;&lt;/p&gt;</textarea>
<h2>Preview</h2><iframe src="/widget/?c=USA" width="100%" height="260" style="border:1px solid #ddd;border-radius:8px;max-width:520px" title="Inflation calculator preview" loading="lazy"></iframe>"""
    page("/embed/", f"Free Embeddable Inflation Calculator Widget | {BRAND}",
         "Add a free inflation calculator for any country to your website with one line of code.", embed)
    data = f"""<h1>Download the data</h1><p>All series are free to reuse under CC BY 4.0. Please credit the original sources (World Bank, US BLS) and link to {BRAND}.</p>
<ul><li><a href="/data/all.json">All countries, one JSON file</a></li><li>One file per country: <code>/data/ISO3.json</code>, for example <a href="/data/GBR.json">/data/GBR.json</a></li></ul>
<p>Each file holds the country name, source and an object of year → index value.</p>"""
    page("/data/", f"Free Inflation and CPI Data Download | {BRAND}", "Download annual consumer price index data for 180+ countries as JSON.", data)
    page("/404.html", f"Page not found | {BRAND}", "Not found",
         '<h1>Page not found</h1><p>Try the <a href="/">calculator</a> or the <a href="/countries/">country list</a>.</p>', canonical=False)


def widget():
    w = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Inflation calculator</title><link rel="stylesheet" href="/style.css?v={CSS_V}">
</head><body class="widget">{calculator(BY_ISO["USA"], 1970)}
<p class="small">Data: World Bank, US BLS · <a href="{SITE}/" target="_blank" rel="noopener">{e(BRAND)}</a></p>
<script src="/app.js?v={CSS_V}" defer></script></body></html>"""
    (DIST / "widget").mkdir(parents=True, exist_ok=True)
    (DIST / "widget" / "index.html").write_text(rebase(w), encoding="utf-8")


def data_files():
    d = DIST / "data"
    d.mkdir(parents=True, exist_ok=True)
    meta = {}
    for c in COUNTRIES:
        item = {"iso3": c.iso3, "name": c.name, "slug": c.slug, "sym": c.sym, "cur": [c.cur1, c.curn],
                "source": c.source, "legacy": c.legacy, "cpi": {str(y): c.cpi[y] for y in c.years}}
        (d / f"{c.iso3}.json").write_text(json.dumps(item, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        meta[c.iso3] = item
    (d / "all.json").write_text(json.dumps({"updated": FETCHED, "countries": meta}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def sitemap():
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{FETCHED}</lastmod></url>" for p in SITEMAP)
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /widget/\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "static", DIST)
    home_page()
    countries_page()
    rankings_page()
    static_pages()
    widget()
    data_files()
    for c in COUNTRIES:
        country_page(c)
        if c.iso3 in YEAR_PAGES:
            for y in c.years:
                if y < c.last:
                    year_page(c, y)
    sitemap()
    if CONFIG.get("cname"):
        (DIST / "CNAME").write_text(CONFIG["cname"] + "\n")
    print(f"Built {len(SITEMAP)} indexable pages for {len(COUNTRIES)} countries into {DIST}")


if __name__ == "__main__":
    main()
