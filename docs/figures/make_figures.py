"""Draw the figures in docs/ as plain SVG files.

Standard library only, so anyone can rerun it:

    python docs/figures/make_figures.py

They use the house's own numbers, from param() in ha/config/custom_templates/control.jinja and the
sunrise in wake.yaml, copied here so this stays standard library only.
"""

import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
# categorical slots, in order (checked for colour-blind separation on white), then ink and grid
BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
VIOLET = "#4a3aa7"
RED = "#e34948"
GRAY = "#8a8984"
INK = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e7e6e2"

# seconds per stage, from the pipeline's own timings
PIPELINE = {"before": {"end_of_turn": 0.85, "stt": 2.9, "agent_first_word": 0.8, "tts_first_audio": 1.0},
            "after": {"end_of_turn": 0.45, "stt": 0.35, "agent_first_word": 0.8, "tts_first_audio": 1.0}}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(v):
    if float(v).is_integer():
        return f"{int(v):,}"
    return f"{v:g}"


class Plot:
    """One chart on a white card: axes, lines, points, bands, labels."""

    def __init__(self, title, xlabel, ylabel, xlim, ylim, xlog=False, subtitle=None,
                 w=760, h=430, ml=78, mr=28, mt=62, mb=64, title_x=None):
        self.title, self.subtitle = title, subtitle
        self.title_x = ml if title_x is None else title_x
        self.xlabel, self.ylabel = xlabel, ylabel
        self.xlim, self.ylim, self.xlog = xlim, ylim, xlog
        self.w, self.h, self.ml, self.mr, self.mt, self.mb = w, h, ml, mr, mt, mb
        self.back, self.items, self.legend_items = [], [], []

    def _t(self, v, lim, log):
        if log:
            return (math.log10(v) - math.log10(lim[0])) / (math.log10(lim[1]) - math.log10(lim[0]))
        return (v - lim[0]) / (lim[1] - lim[0])

    def X(self, x):
        return self.ml + self._t(x, self.xlim, self.xlog) * (self.w - self.ml - self.mr)

    def Y(self, y):
        return self.h - self.mb - self._t(y, self.ylim, False) * (self.h - self.mt - self.mb)

    def axes(self, xticks, yticks, xlabels=None, ylabels=None):
        x0, x1, y0, y1 = self.ml, self.w - self.mr, self.mt, self.h - self.mb
        for i, t in enumerate(xticks):
            x = self.X(t)
            self.back.append(f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y1}" stroke="{GRID}"/>')
            lab = xlabels[i] if xlabels else fmt(t)
            self.back.append(f'<text x="{x:.1f}" y="{y1 + 20}" font-size="13" text-anchor="middle" fill="{INK2}">{esc(lab)}</text>')
        for i, t in enumerate(yticks):
            y = self.Y(t)
            self.back.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{GRID}"/>')
            lab = ylabels[i] if ylabels else fmt(t)
            self.back.append(f'<text x="{x0 - 8}" y="{y + 4:.1f}" font-size="13" text-anchor="end" fill="{INK2}">{esc(lab)}</text>')
        self.back.append(f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{INK}" stroke-width="1"/>')
        self.back.append(f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="{INK}" stroke-width="1"/>')

    def band_x(self, a, b, color, label=None, opacity=0.12, label_y=None):
        x0, x1 = self.X(a), self.X(b)
        self.back.append(f'<rect x="{x0:.1f}" y="{self.mt}" width="{x1 - x0:.1f}" height="{self.h - self.mt - self.mb}" fill="{color}" opacity="{opacity}"/>')
        if label:
            ly = self.Y(label_y) if label_y is not None else self.mt + 16
            self.back.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{ly:.1f}" font-size="12.5" text-anchor="middle" fill="{INK2}">{esc(label)}</text>')


    def hline(self, y, color, label=None, dash="6 4", label_x=None, anchor="end"):
        yy = self.Y(y)
        self.items.append(f'<line x1="{self.ml}" y1="{yy:.1f}" x2="{self.w - self.mr}" y2="{yy:.1f}" stroke="{color}" stroke-width="1.5" stroke-dasharray="{dash}"/>')
        if label:
            lx = self.X(label_x) if label_x is not None else self.w - self.mr - 6
            self.items.append(f'<text x="{lx:.1f}" y="{yy - 6:.1f}" font-size="12.5" text-anchor="{anchor}" fill="{INK2}">{esc(label)}</text>')

    def vline(self, x, color, label=None, dash="4 4", label_y=None, anchor="start"):
        xx = self.X(x)
        self.items.append(f'<line x1="{xx:.1f}" y1="{self.mt}" x2="{xx:.1f}" y2="{self.h - self.mb}" stroke="{color}" stroke-width="1.4" stroke-dasharray="{dash}"/>')
        if label:
            ly = self.Y(label_y) if label_y is not None else self.mt + 16
            dx = 5 if anchor == "start" else -5
            self.items.append(f'<text x="{xx + dx:.1f}" y="{ly:.1f}" font-size="12.5" text-anchor="{anchor}" fill="{INK2}">{esc(label)}</text>')

    def line(self, pts, color, label=None, width=2, dash=None, step=False):
        pts = [(x, y) for x, y in pts if self.xlim[0] <= x <= self.xlim[1]]
        if step:
            stepped = []
            for i, (x, y) in enumerate(pts):
                if i:
                    stepped.append((x, pts[i - 1][1]))
                stepped.append((x, y))
            pts = stepped
        d = " ".join(f"{'M' if i == 0 else 'L'}{self.X(x):.1f},{self.Y(min(max(y, self.ylim[0]), self.ylim[1])):.1f}"
                     for i, (x, y) in enumerate(pts))
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"{da}/>')
        if label:
            self.legend_items.append((label, color, dash, "line"))

    def rect(self, x0, x1, y0, y1, color, opacity=1.0, rx=3):
        X0, X1 = sorted((self.X(x0), self.X(x1)))
        Y0, Y1 = sorted((self.Y(y0), self.Y(y1)))
        self.items.append(f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{X1 - X0:.1f}" height="{Y1 - Y0:.1f}" rx="{rx}" fill="{color}" fill-opacity="{opacity}" stroke="white" stroke-width="2"/>')

    def point(self, x, y, color, r=4.5, label=None):
        if not (self.xlim[0] <= x <= self.xlim[1]):
            return
        self.items.append(f'<circle cx="{self.X(x):.1f}" cy="{self.Y(y):.1f}" r="{r}" fill="{color}" stroke="white" stroke-width="1.5"/>')
        if label and not any(l == label for l, *_ in self.legend_items):
            self.legend_items.append((label, color, None, "dot"))


    def text(self, x, y, s, color=INK, size=12.5, anchor="start", dx=0, dy=0, weight="normal"):
        self.items.append(f'<text x="{self.X(x) + dx:.1f}" y="{self.Y(y) + dy:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{esc(s)}</text>')

    def legend(self, pos="tr", at=None):
        """pos is a corner (tl, tr, bl, br), or at=(x, y) puts its top-left corner there, in data units"""
        if not self.legend_items:
            return
        n = len(self.legend_items)
        bw = max(len(l) for l, *_ in self.legend_items) * 6.9 + 50
        bh = n * 20 + 12
        x = self.w - self.mr - bw - 10 if pos.endswith("r") else self.ml + 10
        y = self.mt + 10 if pos.startswith("t") else self.h - self.mb - bh - 10
        if at:
            x, y = self.X(at[0]), self.Y(at[1])
        self.items.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh}" rx="6" fill="white" fill-opacity="0.94" stroke="{GRID}"/>')
        for i, (lab, col, dash, kind) in enumerate(self.legend_items):
            yy = y + 18 + i * 20
            if kind == "dot":
                self.items.append(f'<circle cx="{x + 22:.1f}" cy="{yy - 4:.1f}" r="5" fill="{col}"/>')
            else:
                da = f' stroke-dasharray="{dash}"' if dash else ""
                self.items.append(f'<line x1="{x + 10:.1f}" y1="{yy - 4:.1f}" x2="{x + 34:.1f}" y2="{yy - 4:.1f}" stroke="{col}" stroke-width="3"{da}/>')
            self.items.append(f'<text x="{x + 42:.1f}" y="{yy:.1f}" font-size="12.5" fill="{INK}">{esc(lab)}</text>')

    def body(self):
        out = [f'<rect x="0.5" y="0.5" width="{self.w - 1}" height="{self.h - 1}" rx="10" fill="white" stroke="{GRID}"/>',
               f'<text x="{self.title_x}" y="28" font-size="16" font-weight="600" fill="{INK}">{esc(self.title)}</text>']
        if self.subtitle:
            out.append(f'<text x="{self.title_x}" y="47" font-size="12.5" fill="{INK2}">{esc(self.subtitle)}</text>')
        out += self.back + self.items
        cx = (self.ml + self.w - self.mr) / 2
        out.append(f'<text x="{cx:.1f}" y="{self.h - 16}" font-size="13.5" text-anchor="middle" fill="{INK}">{esc(self.xlabel)}</text>')
        cy = (self.mt + self.h - self.mb) / 2
        out.append(f'<text x="24" y="{cy:.1f}" font-size="13.5" text-anchor="middle" fill="{INK}" transform="rotate(-90 24 {cy:.1f})">{esc(self.ylabel)}</text>')
        return out

    def svg(self):
        head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">'
        return "\n".join([head] + self.body() + ["</svg>"]) + "\n"


def stack(*plots):
    """Several plots on top of each other in one file."""
    w = max(p.w for p in plots)
    h = sum(p.h for p in plots) + 10 * (len(plots) - 1)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">']
    y = 0
    for p in plots:
        out.append(f'<g transform="translate(0 {y})">')
        out += p.body()
        out.append("</g>")
        y += p.h + 10
    out.append("</svg>")
    return "\n".join(out) + "\n"


def save(name, svg):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print("wrote", name)


# ---------------------------------------------------------------------------------------------
# Voice (docs/voice.md)
# ---------------------------------------------------------------------------------------------

def voice_latency():
    stages = [("end_of_turn", "Knowing I'm done", BLUE), ("stt", "Speech to text", ORANGE),
              ("agent_first_word", "Agent's first word", AQUA), ("tts_first_audio", "Kokoro's first sound", VIOLET)]
    rows = [("before", "Before"), ("after", "Now")]
    p = Plot("Where the wait goes, after I stop talking", "Seconds after the last word", "",
             (0, 6.2), (0, 2), w=760, h=300, ml=110, mt=86, mb=58,
             subtitle="A short question that needs no web search. Typical values from the pipeline's own timings")
    p.axes([0, 1, 2, 3, 4, 5, 6], [])
    for i, (key, name) in enumerate(rows):
        yc = 1.5 - i
        x = 0.0
        for k, label, col in stages:
            v = PIPELINE[key][k]
            p.rect(x, x + v, yc - 0.3, yc + 0.3, col, opacity=0.95)
            if v > 0.28:
                p.text(x + v / 2, yc - 0.3, f"{v:g}", color=INK2, size=11.5, anchor="middle", dy=15)
            x += v
        p.text(0, yc, name, color=INK, size=13, anchor="end", dx=-10, dy=4)
        p.text(x, yc, f"{x:.2f} s", color=INK, size=13, dx=8, dy=4, weight="600")
    for j, (k, label, col) in enumerate(stages):
        lx = 110 + j * 160
        p.items.append(f'<rect x="{lx}" y="60" width="12" height="12" rx="2" fill="{col}"/>')
        p.items.append(f'<text x="{lx + 18}" y="70" font-size="12.5" fill="{INK}">{esc(label)}</text>')
    save("voice-latency.svg", p.svg())


# ---------------------------------------------------------------------------------------------
# Control (docs/control.md): the blocks and the estimators, with the house's own numbers
# ---------------------------------------------------------------------------------------------

def bayes_step(b, stay, enter, ratio):
    prior = b * stay + (1 - b) * enter
    num = prior * ratio
    den = num + (1 - prior)
    return min(max(num / den if den > 0 else prior, 0.0001), 0.9999)


def asleep_minute(prev, ctx):
    """One minute of the control core's asleep_next (asleep.py), with the context handed in."""
    h = ctx["hour"]
    base = 0.008 if (h >= 23 or h < 4) else (0.003 if h >= 21 else (0.003 if h < 7 else 0.0003))
    q = ctx["quiet"]
    m = ((3 if ctx.get("night") else 1) * (1 if ctx.get("lights") else 2) * (6 if q >= 45 else (3 if q >= 15 else 1))
         * (1.5 if ctx.get("charger") else 1) * (1.3 if ctx.get("focus") else 1) * (0.5 if ctx.get("tv") else 1)
         * (1.5 if ctx.get("door_shut") and (h >= 21 or h < 6) else 1))
    enter = 0 if ctx.get("typing") else min(base * m, 0.3)
    wake = 0.002 * (4 if 5 <= h < 11 else 1) * (5 if ctx.get("waking") else 1)
    ratio = 0.001 if ctx.get("typing") else (0.05 if ctx.get("active") else 1)
    return min(bayes_step(prev, 1 - wake, enter, ratio), 0.99)


def night_context(minute):
    """A night, minute by minute from 21:00: laptop, TV, goodnight at 23:20, a bathroom trip, the alarm."""
    hour = (21 + minute // 60) % 24
    clock = 21 * 60 + minute
    ctx = {"hour": hour}
    if minute < 75:                          # 21:00 to 22:15 at the laptop
        ctx.update(typing=True, lights=True, active=True)
    elif minute < 140:                       # 22:15 to 23:20 the TV, moving now and then
        ctx.update(tv=True, lights=True, active=(minute % 6 == 0))
    elif 310 <= minute < 314:                # 02:10 a trip to the bathroom
        ctx.update(night=True, charger=True, focus=True, door_shut=False, lights=True, active=True)
    elif minute >= 476:                      # 04:56 the sunrise starts, 05:26 up and about
        ctx.update(night=True, charger=minute < 506, lights=True, waking=True, active=minute >= 506 and minute % 2 == 0)
    else:                                    # goodnight at 23:20
        ctx.update(night=True, charger=True, focus=True, door_shut=True)
    return ctx, clock


def run_night(minutes=600):
    b, quiet, last, out = 0.05, 0, False, []
    for t in range(minutes):
        ctx, clock = night_context(t)
        quiet = 0 if ctx.get("active") or ctx.get("typing") else quiet + 1
        ctx["quiet"] = quiet
        b = asleep_minute(b, ctx)
        last = b >= 0.85 or (last and b > 0.35)
        out.append((clock, b, last, ctx))
    return out


def clock_ticks(start, end, step=60):
    ticks = list(range(start, end + 1, step))
    labels = [f"{(t // 60) % 24}:{t % 60:02d}" for t in ticks]
    return ticks, labels


def control_asleep_night():
    night = run_night()
    xs, xl = clock_ticks(21 * 60, 31 * 60)
    p = Plot("A night through the asleep filter", "Time", "Belief I'm asleep (%)", (21 * 60, 31 * 60), (0, 100),
             subtitle="Simulated with the filter's own numbers: laptop, TV, goodnight at 23:20, the bathroom at 2:10, the alarm at 5:25")
    p.axes(xs, [0, 20, 35, 50, 85, 100], xl)
    on_start = None
    for clock, b, asleep, _ in night + [(31 * 60, 0, False, None)]:
        if asleep and on_start is None:
            on_start = clock
        if not asleep and on_start is not None:
            p.band_x(on_start, clock, BLUE, None, opacity=0.10)
            on_start = None
    p.hline(85, INK2, "on at 85%", label_x=21 * 60 + 8, anchor="start")
    p.hline(35, INK2, "off at 35%", label_x=21 * 60 + 8, anchor="start")
    p.line([(c, b * 100) for c, b, _, _ in night], BLUE, None, width=2.2)
    for clock, label in [(23 * 60 + 20, "goodnight"), (26 * 60 + 10, "bathroom"), (29 * 60 + 26, "up")]:
        p.vline(clock, GRAY, label, label_y=92, anchor="start" if label == "up" else "end")
    p.text(24 * 60 + 45, 45, "shaded: asleep is on", color=INK2, anchor="middle")
    save("control-asleep-night.svg", p.svg())


def control_schmitt():
    rng = random.Random(11)
    xs, x = [], 0.2
    for t in range(240):
        target = 0.2 + 0.7 / (1 + math.exp(-(t - 80) / 12)) - 0.5 / (1 + math.exp(-(t - 180) / 10))
        x += 0.25 * (target - x) + rng.gauss(0, 0.05)
        xs.append((t, min(max(x, 0.01), 0.99)))
    one, hyst, flips1, flips2, s1, s2 = [], [], 0, 0, False, False
    for t, v in xs:
        n1 = v >= 0.6
        flips1 += n1 != s1
        s1 = n1
        n2 = True if v >= 0.85 else (False if v <= 0.35 else s2)
        flips2 += n2 != s2
        s2 = n2
        one.append((t, 1 if s1 else 0))
        hyst.append((t, 1 if s2 else 0))
    a = Plot("A threshold on a noisy belief", "Minutes", "Belief", (0, 240), (0, 1), h=300,
             subtitle="The same signal into one threshold at 60%, and into a Schmitt trigger at 85% on, 35% off")
    a.axes([0, 60, 120, 180, 240], [0, 0.35, 0.6, 0.85, 1])
    a.hline(0.85, INK2, "on at 85%", dash="5 3", label_x=3, anchor="start")
    a.hline(0.6, ORANGE, "single threshold, 60%", dash="2 3", label_x=3, anchor="start")
    a.hline(0.35, INK2, "off at 35%", dash="5 3", label_x=3, anchor="start")
    a.line(xs, GRAY, None, width=1.6)
    b = Plot("What comes out", "Minutes", "Output", (0, 240), (-0.25, 3.05), h=260, mt=50,
             subtitle=f"One threshold flipped {flips1} times. The Schmitt trigger flipped {flips2} times")
    b.axes([0, 60, 120, 180, 240], [0, 1, 1.8, 2.8], None, ["off", "on", "off", "on"])
    b.line([(t, v + 1.8) for t, v in one], ORANGE, None, step=True)
    b.line(hyst, BLUE, None, step=True)
    b.text(140, 2.15, "one threshold", color=INK, anchor="middle")
    b.text(150, 0.35, "Schmitt trigger", color=INK, anchor="middle")
    save("control-schmitt.svg", stack(a, b))


def control_arbiter():
    p = Plot("An evening through the gate", "Time", "Lamp (%)",
             (16.5 * 60, 21 * 60), (0, 100), subtitle="Priority 2 is a hand at the switch, 3 a routine, 4 the clock's look. A hold blocks anything weaker until it expires")
    xs, xl = clock_ticks(17 * 60, 21 * 60)
    p.axes(xs, [0, 25, 50, 75, 100], xl)
    p.band_x(18 * 60 + 45, 20 * 60 + 18, ORANGE, "held: priority 2, by hand", opacity=0.12, label_y=45)
    level = [(16.5 * 60, 0), (17 * 60 + 2, 80), (18 * 60 + 45, 0), (20 * 60 + 18, 80), (21 * 60, 80)]
    p.line(level, BLUE, None, width=2.4, step=True)
    events = [(17 * 60 + 2, 80, "17:02 Evening picked: go"), (18 * 60 + 45, 0, "18:45 off at the switch: hold for 3 h"),
              (19 * 60 + 30, 0, "a clock look, priority 4: held"), (20 * 60 + 18, 80, "20:18 home again, override: go, hold released")]
    for x, y, lab in events:
        p.point(x, y, INK if "held" not in lab else RED, r=5)
    p.text(17 * 60 + 2, 80, events[0][2], dx=8, dy=-10)
    p.text(18 * 60 + 45, 0, events[1][2], anchor="end", dx=-8, dy=-10)
    p.text(19 * 60 + 30, 0, events[2][2], anchor="middle", dy=-14)
    p.text(20 * 60 + 18, 80, events[3][2], anchor="end", dx=-8, dy=-10)
    save("control-arbiter.svg", p.svg())


# ---------------------------------------------------------------------------------------------
# Routines, hardware, sensing
# ---------------------------------------------------------------------------------------------

def lightness(level):
    """CIE L*, with the bulb's light taken as proportional to its level (roughly true)."""
    y = level / 100
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def routines_sunrise():
    n, floor = 31, 28
    sq = [(i - 30, floor + (100 - floor) * (i / (n - 1)) ** 2) for i in range(n)]
    lin = [(i - 30, floor + (100 - floor) * (i / (n - 1))) for i in range(n)]
    p = Plot("Why the sunrise is squared", "Minutes to the wake time", "Percent",
             (-30, 0), (0, 100), subtitle="Bedroom overhead from 28% (where the bulbs start to glow) to full, one step a minute")
    p.axes([-30, -25, -20, -15, -10, -5, 0], [0, 20, 40, 60, 80, 100])
    p.line(lin, GRAY, "level, straight line", dash="6 4")
    p.line(sq, BLUE, "level, squared (wake.yaml)", dash="6 4")
    p.line([(x, lightness(v)) for x, v in lin], GRAY, "how bright it looks, straight line")
    p.line([(x, lightness(v)) for x, v in sq], BLUE, "how bright it looks, squared")
    p.legend("br")
    save("routines-sunrise.svg", p.svg())


# ---------------------------------------------------------------------------------------------
# Lighting (docs/lighting.md): the light curve over a day, with the control core's numbers (curve.py)
# ---------------------------------------------------------------------------------------------

def sun_elevation(doy, hour, lat=45.0, lon=-15.0, utc_offset=0):
    """NOAA's low-precision solar position, degrees above the horizon. For a made-up place at 45 degrees
    north whose clock noon is an hour ahead of the sun's, like most of the world on summer time"""
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    ha = math.radians((hour * 60 + eqtime + 4 * lon - 60 * utc_offset) / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1, min(1, cz))))


def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def light_curve(hour, cloud, bed=21 + 40 / 60, wake=5 + 25 / 60, hrs=3.0, doy=288):
    """curve.py's light_curve(), for a clock hour in mid-October"""
    elev = sun_elevation(doy, hour)
    clear = max(0.0, min(1.0, math.sin(math.radians(elev)) / math.sin(math.radians(35))))
    d = clear * (1 - 0.75 * cloud ** 3.4)
    w = 0.0 if wake <= hour < 12 else smoothstep((hrs + 1 - (bed - hour)) / 1)
    level = 80 - (80 - 50) * d
    level += (35 - level) * w
    k = 4000 - 1300 * smoothstep((hour - 13) / 2)
    k = max(k + (2700 - k) * w, 2700)
    return level, k, elev


def lighting_curve():
    hours = [6 + i / 12 for i in range(18 * 12 + 1)]
    xs = [6, 9, 12, 15, 18, 21, 24]
    xl = ["6 AM", "9", "Noon", "3 PM", "6", "9", "12"]
    sunset = next(h for h in hours if h > 12 and sun_elevation(288, h) < 0)
    a = Plot("The ambient layer over a workday", "", "Floor lamp (%)", (6, 24), (0, 100), h=300, mb=40,
             subtitle="Mid-October at 45 degrees north, bedtime 9:40 PM, wind-down from 6:40. Clear and overcast")
    a.axes(xs, [0, 35, 50, 80, 100], xl)
    a.band_x(18 + 40 / 60 - 1, 18 + 40 / 60, VIOLET, None, opacity=0.08)
    a.band_x(18 + 40 / 60, 24, VIOLET, None, opacity=0.16)
    a.line([(h, light_curve(h, 0.0)[0]) for h in hours], BLUE, "clear", width=2.4)
    a.line([(h, light_curve(h, 0.9)[0]) for h in hours], GRAY, "overcast", width=2.4, dash="6 4")
    a.vline(sunset, INK2, "sunset", label_y=92)
    a.text(21.3, 35, "wind-down: 35%", color=INK2, anchor="middle", dy=-8)
    a.text(13.5, 50, "full daylight: the windows do the work", color=INK2, anchor="middle", dy=20)
    a.legend(at=(6.4, 30))
    b = Plot("And its colour", "", "Colour temperature (K)", (6, 24), (2400, 4400), h=260, mt=50, mb=56)
    b.axes(xs, [2700, 3000, 3500, 4000], xl)
    b.band_x(18 + 40 / 60 - 1, 18 + 40 / 60, VIOLET, None, opacity=0.08)
    b.band_x(18 + 40 / 60, 24, VIOLET, None, opacity=0.16)
    b.line([(h, light_curve(h, 0.0)[1]) for h in hours], ORANGE, None, width=2.4)
    b.text(9.5, 4000, "4000 K for the morning", color=INK2, anchor="middle", dy=-10)
    b.text(16.3, 2700, "2700 K by 3", color=INK2, anchor="middle", dy=-10)
    b.text(21.3, 2700, "and no warmer", color=INK2, anchor="middle", dy=-10)
    save("lighting-curve.svg", stack(a, b))


if __name__ == "__main__":
    voice_latency()
    control_asleep_night()
    control_schmitt()
    control_arbiter()
    routines_sunrise()
    lighting_curve()
