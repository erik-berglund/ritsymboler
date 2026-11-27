#!/usr/bin/env python3
"""Builds symbols.js from the compendium PDF "Ritsymboler inomhusinstallation - kompendium.pdf".

Every symbol card in the PDF is a rounded grey box with a number, the drawing, the Swedish name (bold),
the Finnish name (italic) and sometimes a note. The drawings are vectors, so they are copied as SVG paths
with their original geometry.

    python3 -m venv .venv && .venv/bin/pip install pymupdf
    .venv/bin/python tools/extract_symbols.py "path/to/kompendium.pdf"
"""
import json
import os
import re
import sys

import pymupdf

BLUE = 0x1D4E89          # card numbers and section headings
MIN_W, MIN_H, PAD = 60, 34, 4   # smallest viewBox (PDF points) so small symbols aren't blown up
# Wording the game uses instead of the PDF's (applied to the Swedish name, Finnish name and note)
RENAME = {"Sarjakytkin, kruunukytkin": "Kruunukytkin"}


def fmt(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def colour(c):
    if c is None:
        return "none"
    if max(c) < 0.15:
        return "currentColor"
    if min(c) > 0.9:
        return "var(--sym-bg,#fff)"
    return "#%02x%02x%02x" % tuple(int(v * 255) for v in c)


def is_grey(x):  # the card frames
    return bool(x.get("color")) and abs(x["color"][0] - 0.6) < 0.02


def join(spans):
    text = " ".join(s["text"].strip() for s in spans)
    # line breaks after a hyphen: "1-" + "del" -> "1-del", "vatten-" + "och" -> "vatten- och"
    text = re.sub(r"(\w)- (\w+)", lambda m: m.group(1) + ("- " if m.group(2) in ("och", "eller") else "-") + m.group(2), text)
    for old, new in RENAME.items():
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip()


def path_d(items, close):
    parts, cur = [], None

    def move(a):
        if cur is None or abs(cur.x - a.x) > 0.01 or abs(cur.y - a.y) > 0.01:
            parts.append(f"M{fmt(a.x)} {fmt(a.y)}")

    for it in items:
        k = it[0]
        if k == "l":
            move(it[1]); parts.append(f"L{fmt(it[2].x)} {fmt(it[2].y)}"); cur = it[2]
        elif k == "c":
            a, c1, c2, b = it[1:5]
            move(a); parts.append(f"C{fmt(c1.x)} {fmt(c1.y)} {fmt(c2.x)} {fmt(c2.y)} {fmt(b.x)} {fmt(b.y)}"); cur = b
        elif k == "re":
            r = it[1]; parts.append(f"M{fmt(r.x0)} {fmt(r.y0)}H{fmt(r.x1)}V{fmt(r.y1)}H{fmt(r.x0)}Z"); cur = None
        elif k == "qu":
            q = it[1]
            parts.append(f"M{fmt(q.ul.x)} {fmt(q.ul.y)}L{fmt(q.ur.x)} {fmt(q.ur.y)}L{fmt(q.lr.x)} {fmt(q.lr.y)}L{fmt(q.ll.x)} {fmt(q.ll.y)}Z")
            cur = None
    if close:
        parts.append("Z")
    return "".join(parts)


def with_clips(drawings):
    """Pairs every stroke/fill with the shaped clip paths active for it (a list, outermost first).

    get_drawings(extended=True) lists clips and groups with a nesting `level`; a drawing at level L is
    clipped by the open clips below it. Plain rectangle clips are only the drawing's bounds here, so skip them.
    """
    stack, out = [], []
    for x in drawings:
        lvl = x.get("level", 0)
        if x["type"] in ("clip", "group"):
            stack = stack[:lvl] + [x]
            continue
        active = [c for c in stack[:lvl] if c["type"] == "clip" and [i[0] for i in c["items"]] != ["re"]]
        out.append((x, active))
    return out


def path_el(x):
    t = x["type"]
    a = f'<path d="{path_d(x["items"], x.get("closePath"))}" fill="{colour(x.get("fill")) if "f" in t else "none"}"'
    if x.get("even_odd") and "f" in t:
        a += ' fill-rule="evenodd"'
    if "s" in t:
        a += f' stroke="{colour(x.get("color"))}" stroke-width="{fmt(x.get("width") or 1)}"'
        cap = max(x.get("lineCap") or (0,))
        a += {1: ' stroke-linecap="round"', 2: ' stroke-linecap="square"'}.get(cap, "")
        if x.get("lineJoin") == 1:
            a += ' stroke-linejoin="round"'
        m = re.match(r"\[\s*([^\]]*)\]", x.get("dashes") or "")
        if m and m.group(1).strip():
            a += f' stroke-dasharray="{m.group(1).strip()}"'
    return a + "/>"


def text_el(s):
    o = s["origin"]
    attrs = (' font-weight="bold"' if "Bold" in s["font"] else "") + (' font-style="italic"' if "Oblique" in s["font"] else "")
    txt = s["text"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<text x="{fmt(o[0])}" y="{fmt(o[1])}" font-size="{fmt(s["size"])}"{attrs}>{txt}</text>'


def extract(pdf):
    doc = pymupdf.open(pdf)
    cards, sections = [], []
    for page in doc:
        spans = [s for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]
        drawings = with_clips(page.get_drawings(extended=True))
        heads = [s for s in spans if s["color"] == BLUE and round(s["size"]) == 12]
        boxes = [x for x, _ in drawings if is_grey(x) and x["rect"].width > 200 and x["rect"].height < 120]
        for box in boxes:
            R = box["rect"]
            inside = [s for s in spans if R.contains(pymupdf.Rect(s["bbox"]))]
            num = next((s for s in inside if s["color"] == BLUE and s["bbox"][0] < R.x0 + 20), None)
            if not num:
                continue
            title = [s for s in inside if "Bold" in s["font"] and s["color"] == 0x111111 and s["size"] > 9.5]
            tx = min(s["bbox"][0] for s in title)
            right = lambda s: s["bbox"][0] >= tx - 1
            fi = [s for s in inside if right(s) and "Oblique" in s["font"]]
            note = [s for s in inside if right(s) and s["color"] == 0x222222]
            reg = pymupdf.Rect(num["bbox"][2] + 2, R.y0 + 2, tx - 2, R.y1 - 2)
            inreg = lambda r: reg.x0 - 1 <= r.x0 and r.x1 <= reg.x1 + 1 and reg.y0 - 1 <= r.y0 and r.y1 <= reg.y1 + 1
            sym_spans = [s for s in inside if s is not num and s not in title + fi + note and inreg(pymupdf.Rect(s["bbox"]))]
            sym_draw = [(x, clips) for x, clips in drawings if not is_grey(x) and inreg(x["rect"])]
            # a clipped drawing only shows inside its clip, so measure the clip instead
            rects = [clips[-1]["scissor"] if clips else x["rect"] for x, clips in sym_draw] + [pymupdf.Rect(s["bbox"]) for s in sym_spans]
            x0, y0 = min(r.x0 for r in rects), min(r.y0 for r in rects)
            x1, y1 = max(r.x1 for r in rects), max(r.y1 for r in rects)
            w, h = max(x1 - x0 + 2 * PAD, MIN_W), max(y1 - y0 + 2 * PAD, MIN_H)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            above = [h_ for h_ in heads if h_["bbox"][1] < R.y0]
            sec = re.sub(r"^\d+\.\s*", "", above[-1]["text"]) if above else sections[-1]
            if not sections or sections[-1] != sec:
                sections.append(sec)
            n = int(num["text"])
            defs, body, clip_ids = [], [], {}
            for x, clips in sym_draw:
                el = path_el(x)
                for c in reversed(clips):  # innermost clip wraps the drawing first
                    if id(c) not in clip_ids:
                        # ids are unique per symbol; repeats of the same symbol on a page carry identical clips
                        clip_ids[id(c)] = f"s{n}c{len(clip_ids) + 1}"
                        rule = ' clip-rule="evenodd"' if c.get("even_odd") else ""
                        defs.append(f'<clipPath id="{clip_ids[id(c)]}"><path d="{path_d(c["items"], c.get("closePath"))}"{rule}/></clipPath>')
                    el = f'<g clip-path="url(#{clip_ids[id(c)]})">{el}</g>'
                body.append(el)
            cards.append({
                "n": n, "sec": sections.index(sec) + 1,
                "sv": join(title), "fi": join(fi), "note": join(note),
                "vb": " ".join(fmt(v) for v in (cx - w / 2, cy - h / 2, w, h)),
                "svg": (f"<defs>{''.join(defs)}</defs>" if defs else "") + "".join(body + [text_el(s) for s in sym_spans]),
            })
    cards.sort(key=lambda c: c["n"])
    assert [c["n"] for c in cards] == list(range(1, len(cards) + 1)), "card numbers are not 1..N"
    return sections, cards


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sections, cards = extract(sys.argv[1])
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "symbols.js")
    with open(out, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/extract_symbols.py from the compendium PDF. Do not edit by hand.\n")
        f.write("window.SECTIONS = " + json.dumps(sections, ensure_ascii=False) + ";\n")
        f.write("window.SYMBOLS = " + json.dumps(cards, ensure_ascii=False, indent=0) + ";\n")
    print(f"{len(cards)} symbols in {len(sections)} sections -> symbols.js")
