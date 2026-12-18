"""Deck to native PowerPoint. Needs Chrome or Chromium (skips, and says so, when there is none)."""
import io, json, os, re, sys, tempfile, zipfile
from xml.dom import minidom
from studio import docs, render as RN, exporter as EX

n = 0
def check(name, cond):
    global n
    assert cond, "FAIL " + name
    n += 1
    print("PASS", name)

if not RN.available():
    print("SKIP no Chrome or Chromium found (set STUDIO_CHROME)")
    sys.exit(0)

d = tempfile.mkdtemp()
deck = {"meta": {"title": "Pitch & more", "theme": "default", "home": "cover", "output": "deck.html"},
        "cover": {"layout": "cover", "props": {"title": "The big pitch", "subtitle": "Series A", "link_text": "Start", "link_to": "market", "background": {"color": "#073763"}}},
        "sections": [{"tag": "STRATEGY", "name": "Strategy"}],
        "slides": [{"id": "market", "section": "STRATEGY", "label": "Market", "title": "A messy market", "layout": "blocks",
                    "props": {"blocks": [{"type": "cards", "cards": [{"icon": "people", "size": 64, "heading": "Talent leaves", "sub": "Hard to hire"}]},
                                         {"type": "chart", "chart": "bar", "categories": ["Q1", "Q2"], "series": [{"name": "A", "values": [3, 5]}], "prefix": "$", "source": "x"},
                                         {"type": "chart", "chart": "waterfall", "steps": [{"label": "Start", "value": 10, "kind": "total"}, {"label": "Up", "value": 5}], "source": "x"}]}},
                   {"id": "numbers", "section": "STRATEGY", "label": "Numbers", "title": "The numbers", "layout": "blocks",
                    "props": {"blocks": [{"type": "table", "columns": ["Item", "Q1"], "rows": [["One", "1"], ["Two", "2"]]}]}}]}
json.dump(deck, open(os.path.join(d, "deck.json"), "w"))
try:
    r = EX.export(d, "pptx")
except Exception as e:
    print("deck did not render in this environment:", e); raise
data = r.data
z = zipfile.ZipFile(io.BytesIO(data))
names = set(z.namelist())
check("the result is a .pptx with the right name and type", r.filename.endswith(".pptx") and "presentationml" in r.content_type and data[:2] == b"PK")
bad = []
for nm in names:
    if nm.endswith((".xml", ".rels")):
        try: minidom.parseString(z.read(nm))
        except Exception as e: bad.append((nm, str(e)))
check("every XML part is well-formed", not bad)
miss = []
for nm in names:
    if nm.endswith(".rels"):
        base = os.path.dirname(os.path.dirname(nm))
        for m in re.finditer(r'Target="([^"]+)"(?! TargetMode)', z.read(nm).decode()):
            t = m.group(1)
            if t.startswith(("http", "mailto")): continue
            p = os.path.normpath(os.path.join(base, t)) if not t.startswith("/") else t[1:]
            if p not in names: miss.append((nm, t))
check("every relationship points at a part that exists", not miss)
ct = z.read("[Content_Types].xml").decode()
check("every slide and chart part has a content type", all(f'/{nm}"' in ct for nm in names if re.match(r"ppt/(slides/slide|charts/chart)\d+\.xml$", nm)))
slides = sorted(nm for nm in names if re.match(r"ppt/slides/slide\d+\.xml$", nm))
check("one slide per slide in the deck, cover included", len(slides) == 3)
s2 = z.read("ppt/slides/slide2.xml").decode()
s3 = z.read("ppt/slides/slide3.xml").decode()
check("the slide title is the title placeholder", '<p:ph type="title"/>' in s2 and "A messy market" in s2)
check("text is real text, in the theme's fonts", "<a:t>Talent leaves</a:t>" in s2 and "<a:latin " in s2)
check("a bar chart is a native chart with an embedded workbook", any(re.match(r"ppt/charts/chart\d+\.xml$", nm) for nm in names) and any(nm.endswith(".xlsx") for nm in names) and "<c:chart " in s2)
check("a table is a native PowerPoint table", "<a:tbl>" in s3 and "<a:t>One</a:t>" in s3)
check("a chart with no native kind stays a picture and is reported", "<p:pic>" in s2 and any("waterfall" in x for x in r.notes))
check("the title lands in the file properties, escaped", "Pitch &amp; more" in z.read("docProps/core.xml").decode())
check("slide size is 16:9", 'cx="12192000" cy="6858000"' in z.read("ppt/presentation.xml").decode())
check("no script or external fetch is in any slide", not any(b"<script" in z.read(nm) or b"TargetMode=\"External\"" in z.read(nm) and b"image" in z.read(nm) for nm in names if nm.startswith("ppt/slides")))
try:
    EX.export(os.path.join(d, "nope"), "pptx"); check("a non-deck is refused", False)
except EX.ExportError:
    check("a non-item is refused", True)
left = [x for x in os.listdir(tempfile.gettempdir()) if x.startswith("studio-render-")]
check("no browser profile is left behind", left == [])
print(f"all passed ({n})")
