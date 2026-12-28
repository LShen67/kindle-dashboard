#!/usr/bin/env python3
"""Render the dashboard PNG for a Kindle Paperwhite 3 (1072x1448, grayscale): weather, the Tube, and days off."""
import json
import sys
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

# --- Settings -------------------------------------------------------------
PLACE = "Westminster, London"
LAT, LON = 51.4975, -0.1357
TZ = "Europe/London"
WIDTH, HEIGHT = 1072, 1448  # Paperwhite 3 portrait
OUT = "dashboard.png"
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
# School holidays: name, first day off, last day off (weekends included)
SCHOOL = [
    ("Christmas holiday", "2026-12-12", "2027-01-04"),
    ("Half term", "2027-02-13", "2027-02-21"),
    ("Easter holiday", "2027-03-25", "2027-04-19"),
    ("Half term", "2027-05-29", "2027-06-06"),
    ("Summer holiday", "2027-07-17", "2027-09-05"),
]
# ---------------------------------------------------------------------------

WEATHER = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}&timezone={TZ.replace('/', '%2F')}"
    "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m"
    "&hourly=temperature_2m,precipitation_probability,weather_code"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset"
    "&wind_speed_unit=mph&forecast_days=4"
)
TUBE = "https://api.tfl.gov.uk/Line/Mode/tube,elizabeth-line/Status"
BANK = "https://www.gov.uk/bank-holidays.json"

# WMO weather codes, as documented by Open-Meteo
WMO = {
    0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Snow showers",
    95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
}
GOOD, NIGHT = {10, 18}, 20     # TfL's numbers for "Good Service" and "No Issues", and for "Service Closed"
WORDS = {4: "Closed", 5: "Closed in part"}   # "Planned Closure" and "Part Closure": works that were announced
LINES = ["Bakerloo", "Central", "Circle", "District", "Elizabeth line", "Hammersmith & City", "Jubilee", "Metropolitan",
         "Northern", "Piccadilly", "Victoria", "Waterloo & City"]
SHORT = {"Hammersmith & City": "H'smith & City", "Elizabeth line": "Elizabeth"}


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(FONT_DIR + name, size)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch():
    """The weather has to be there. The Tube and the bank holidays may be missing: None."""
    weather = get(WEATHER)
    if weather.get("error"):
        raise RuntimeError(weather.get("reason"))
    out = [weather]
    for url in (TUBE, BANK):
        try:
            out.append(get(url))
        except (OSError, ValueError) as e:
            print("Not available:", url, e, file=sys.stderr)
            out.append(None)
    return out


def sample():
    """Offline example data, used with --sample for testing the layout."""
    now = datetime.now(ZoneInfo(TZ))
    hours = [(now.replace(hour=0) + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(96)]
    days = [(now.date() + timedelta(days=i)).isoformat() for i in range(4)]
    weather = {
        "current": {"temperature_2m": -8.4, "apparent_temperature": -15.9, "weather_code": 96,
                    "wind_speed_10m": 11.2, "relative_humidity_2m": 81},
        "hourly": {"time": hours, "temperature_2m": [6 + (h % 12) * 0.4 for h in range(96)],
                   "precipitation_probability": [(h * 7) % 101 for h in range(96)], "weather_code": [3] * 96},
        "daily": {"time": days, "weather_code": [3, 56, 2, 82],
                  "temperature_2m_max": [10, 9, 11, 8], "temperature_2m_min": [4, 5, 3, -12],
                  "precipitation_probability_max": [20, 100, 10, None],
                  "sunrise": [d + "T07:31" for d in days], "sunset": [d + "T16:01" for d in days]},
    }
    lines = [("Bakerloo", 9, "Minor Delays"), ("Central", 6, "Severe Delays"), ("Circle", 6, "Severe Delays"),
             ("District", 5, "Part Closure"), ("Elizabeth line", 5, "Part Closure"), ("Hammersmith & City", 5, "Part Closure"),
             ("Jubilee", 10, "Good Service"), ("Metropolitan", 9, "Minor Delays"), ("Northern", 3, "Part Suspended"),
             ("Piccadilly", 5, "Part Closure"), ("Victoria", 10, "Good Service"), ("Waterloo & City", 4, "Planned Closure")]
    tube = [{"name": n, "lineStatuses": [{"statusSeverity": s, "statusSeverityDescription": t}]} for n, s, t in lines]
    return [weather, tube, {"england-and-wales": {"events": [{"title": "Early May bank holiday", "date": days[3], "notes": ""}]}}]


def tube_rows(tube, expected=()):
    """[(what is wrong, which lines)], the worst first. The rest runs well. expected: the lines TfL should tell about."""
    if not tube or not isinstance(tube, list):
        return [("Not available just now", "")]
    names = [line["name"] for line in tube]
    tube = tube + [{"name": n} for n in expected if n not in names]
    worst, order = {}, {}
    for line in tube:
        states = [(s["statusSeverity"], s["statusSeverityDescription"]) for s in line.get("lineStatuses") or []] or [(98, "No information")]
        bad = sorted(s for s in states if s[0] not in GOOD)
        if bad:
            number, text = bad[0]
            text = WORDS.get(number) or text.capitalize()
            worst.setdefault(text, []).append(SHORT.get(line["name"], line["name"]))
            order[text] = min(number, order.get(text, 99))
    if not worst:
        return [("Good service on all lines", "")]
    if NIGHT in order.values() and sum(len(v) for k, v in worst.items() if order[k] in (NIGHT, 4)) == len(tube):
        return [("Closed for the night", "")]
    if len(worst) == 1 and len(tube) == sum(len(v) for v in worst.values()):
        return [(list(worst)[0], "all lines")]
    rows = [(k, ", ".join(worst[k])) for k in sorted(worst, key=order.get)]
    if len(rows) > 4:              # there is room for four
        rows[3:] = [("Also trouble", ", ".join(r[1] for r in rows[3:]))]
    elif len(rows) < 4 and sum(len(v) for v in worst.values()) < len(tube):
        rows.append(("Good service", "all other lines"))
    return rows


def when(days):
    return "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"


def span(a, b):
    left = a.strftime("%-d") if a.month == b.month else a.strftime("%-d %b")
    return f"{left}–{b.strftime('%-d %b')}"


def days_off(bank, today):
    """[(what, when, dates)] for the school holidays and the next bank holiday."""
    rows, coming = [], 0
    for name, a, b in SCHOOL:
        a, b = date.fromisoformat(a), date.fromisoformat(b)
        if a <= today <= b:
            left = (b - today).days
            rows.append((name, "last day" if left == 0 else f"{left} more day{'' if left == 1 else 's'}", "until " + b.strftime("%a %-d %b")))
        elif a > today and not coming:
            coming = 1
            rows.append((name, when((a - today).days), span(a, b)))
    events = ((bank or {}).get("england-and-wales") or {}).get("events") or []
    events = [e for e in events if e.get("date") and e.get("title")]
    for e in sorted(events, key=lambda e: e["date"]):
        d = date.fromisoformat(e["date"])
        if d >= today:
            moved = " (moved)" if "substitute" in (e.get("notes") or "").lower() else ""   # 27 Dec 2027 is "Christmas Day" there
            rows.append((e["title"].replace("’", "'") + moved, when((d - today).days), d.strftime("%a %-d %b")))
            break
    return rows[:3]


def num(v):
    """A figure to show; a missing one is not 0."""
    return "–" if v is None else round(v)


def fit(d, text, f, width):
    """The text, cut with … where it would run out of its space."""
    if d.textlength(text, font=f) <= width:
        return text
    while text and d.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text.rstrip(" ,") + "…"


def wrap(d, text, f, width):
    lines, line = [], ""
    for word in text.split():
        longer = (line + " " + word).strip()
        if line and d.textlength(longer, font=f) > width:
            lines.append(line)
            line = word
        else:
            line = longer
    return lines + [line]


def render(data, out=OUT, now=None):
    w, tube, bank = data
    img = Image.new("L", (WIDTH, HEIGHT), 255)  # 8-bit grayscale, no alpha
    d = ImageDraw.Draw(img)
    now = now or datetime.now(ZoneInfo(TZ))
    M = 64  # outer margin
    cur, daily, hourly = w["current"], w["daily"], w["hourly"]
    rule = lambda y: d.line((M, y, WIDTH - M, y), fill=0, width=3)
    head = lambda y, text: d.text((M, y), text, font=font(26, True), fill=80)

    # Header
    d.text((M, 44), now.strftime("%A %-d %B"), font=font(56, True), fill=0)
    d.text((M, 112), PLACE, font=font(30), fill=80)
    d.text((WIDTH - M, 112), f"Updated {now.strftime('%H:%M')}", font=font(30), fill=80, anchor="ra")
    rule(166)

    # Now
    d.text((M, 172), f"{num(cur['temperature_2m'])}°", font=font(200, True), fill=0)
    x = 560
    d.text((x, 196), fit(d, WMO.get(cur["weather_code"], "—"), font(48, True), WIDTH - M - x), font=font(48, True), fill=0)
    d.text((x, 266), f"Feels like {num(cur['apparent_temperature'])}°", font=font(36), fill=40)
    d.text((x, 316), f"Wind {num(cur['wind_speed_10m'])} mph", font=font(36), fill=40)
    d.text((x, 366), f"Humidity {num(cur['relative_humidity_2m'])}%", font=font(36), fill=40)
    sr, ss = (daily["sunrise"][0] or "")[11:16] or "–", (daily["sunset"][0] or "")[11:16] or "–"
    d.text((M, 432), f"Today {num(daily['temperature_2m_min'][0])}° – {num(daily['temperature_2m_max'][0])}°"
                     f"   ·   Sunrise {sr}   Sunset {ss}", font=font(32), fill=40)
    rule(492)

    # Next hours (from the current hour, every 2 hours, 6 columns)
    head(508, "NEXT HOURS, AND CHANCE OF RAIN")
    times = hourly["time"]
    key = now.strftime("%Y-%m-%dT%H:00")
    start = times.index(key) if key in times else 0
    idx = [start + i * 2 for i in range(6) if start + i * 2 < len(times)]
    col = (WIDTH - 2 * M) / 6
    for n, i in enumerate(idx):
        cx = M + col * n + col / 2
        for text, y, f, fill in (
            (times[i][11:16], 552, font(30), 60),
            (f"{num(hourly['temperature_2m'][i])}°", 590, font(50, True), 0),
            (f"{num(hourly['precipitation_probability'][i])}%", 654, font(30), 60),
        ):
            d.text((cx, y), text, font=f, fill=fill, anchor="ma")
    rule(708)

    # Next days
    head(724, "NEXT DAYS")
    y = 764
    for i in range(1, min(4, len(daily["time"]))):
        day = datetime.fromisoformat(daily["time"][i]).strftime("%A")
        d.text((M, y), day, font=font(38, True), fill=0)
        d.text((M + 272, y + 3), fit(d, WMO.get(daily["weather_code"][i], "—"), font(34), 290), font=font(34), fill=40)
        d.text((WIDTH - M - 222, y + 5), f"{num(daily['precipitation_probability_max'][i])}% rain", font=font(30), fill=80, anchor="ra")
        d.text((WIDTH - M, y), f"{num(daily['temperature_2m_min'][i])}° / {num(daily['temperature_2m_max'][i])}°",
               font=font(38, True), fill=0, anchor="ra")
        y += 54
    rule(938)

    # The Tube: what is wrong in bold, then the lines; at most four lines of text
    head(954, "TUBE AND ELIZABETH LINE")
    y, f = 994, font(32)
    rows = tube_rows(tube, LINES)
    for n, (what, lines) in enumerate(rows):
        big = font(38 if not lines else 32, True)
        what = fit(d, what, big, 560 if lines else WIDTH - 2 * M)
        d.text((M, y), what, font=big, fill=0)
        if not lines:
            break
        x = M + d.textlength(what, font=big) + 18
        text = wrap(d, lines, f, WIDTH - M - x)
        room = (1162 - y) // 42 - (len(rows) - n - 1)          # every other row needs a line as well
        if len(text) > max(1, room):
            text = text[:max(1, room) - 1] + [fit(d, " ".join(text[max(1, room) - 1:]), f, WIDTH - M - x)]
        for part in text:
            d.text((x, y), part, font=f, fill=40)
            y += 42
        if y > 1120:
            break
    rule(1174)

    # Days off
    head(1190, "DAYS OFF")
    y = 1230
    for name, soon, dates in days_off(bank, now.date()):
        d.text((M, y), fit(d, name, font(34, True), 466), font=font(34, True), fill=0)
        if M + 474 + d.textlength(soon, font=font(32)) + 16 > WIDTH - M - d.textlength(dates, font=font(32)):
            soon = soon.replace(" more", "")           # "25 days until Mon 19 Apr"
        d.text((M + 474, y + 1), soon, font=font(32), fill=40)
        d.text((WIDTH - M, y + 1), dates, font=font(32), fill=40, anchor="ra")
        y += 48
    rule(1386)

    d.text((WIDTH / 2, 1400), "Weather: Open-Meteo.com · Powered by TfL Open Data · Bank holidays: GOV.UK (OGL v3.0)",
           font=font(19), fill=120, anchor="ma")

    img = img.point([round(v / 17) * 17 for v in range(256)])   # the 16 greys a Kindle can show: a third off the file
    img.save(out, optimize=True)
    print(f"Saved {out}")


if __name__ == "__main__":
    render(sample() if "--sample" in sys.argv else fetch(), OUT if "--sample" not in sys.argv else "sample.png")
