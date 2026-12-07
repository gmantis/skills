#!/usr/bin/env python3
"""Build a self-contained, interactive HTML packing checklist for one trip.

Usage: python build_checklist.py checklist.json -o checklist.html

Spec (JSON) fields:
  title     "Japan 2026"                      page title (required)
  subtitle  "8-22 Dec 2026 - family of 4"     optional
  key       "japan2026"                       localStorage namespace (required, unique per trip)
  country   "japan"                           key in reference/items.json "countries" (optional)
  tags      ["cold","snow","driving"]         optional packs from reference/items.json "tags"
  extra     {"Section": ["item", {"text":..,"note":..}]}   trip-specific items
  remove    ["Quilt", ...]                    base/pack items to drop (case-insensitive)

Private items: if a checklist-personal.json ({"base": {section: [items]}}) exists in the
spec's folder or any parent folder, the nearest one is merged right after the base list.
Keep names, relatives, pets and other household specifics there, not in items.json.

Python 3 stdlib only.
"""
import argparse, html, json, re, sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "reference" / "items.json"


def norm(item):
    return {"text": item, "note": ""} if isinstance(item, str) else {"text": item["text"], "note": item.get("note", "")}


def merge(sections, source, label):
    for name, items in source.items():
        bucket = sections.setdefault(name, [])
        for it in items:
            d = norm(it)
            d["origin"] = label
            bucket.append(d)


def find_personal(start):
    for d in [start, *start.parents]:
        f = d / "checklist-personal.json"
        if f.is_file():
            return f
    return None


def build_sections(spec, spec_dir=None):
    lib = json.loads(LIB.read_text(encoding="utf-8"))
    sections = {}
    merge(sections, lib["base"], "")
    personal = find_personal(spec_dir) if spec_dir else None
    if personal:
        merge(sections, json.loads(personal.read_text(encoding="utf-8")).get("base", {}), "")
    for tag in spec.get("tags", []):
        if tag not in lib["tags"]:
            print(f"warning: unknown tag '{tag}' (known: {', '.join(lib['tags'])})", file=sys.stderr)
            continue
        merge(sections, lib["tags"][tag], "")
    country = spec.get("country")
    if country:
        if country.lower() in lib["countries"]:
            merge(sections, lib["countries"][country.lower()], country.title())
        else:
            print(f"warning: no country pack for '{country}' (known: {', '.join(lib['countries'])}); "
                  "base list only. Add one to reference/items.json.", file=sys.stderr)
    merge(sections, spec.get("extra", {}), "Trip")

    removed = {r.lower() for r in spec.get("remove", [])}
    seen, out = set(), []
    for name, items in sections.items():
        kept = []
        for it in items:
            k = re.sub(r"\W+", " ", it["text"].lower()).strip()
            if it["text"].lower() in removed or k in seen:
                continue
            seen.add(k)
            kept.append(it)
        if kept:
            out.append({"name": name, "items": kept})
    return out


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ - Checklist</title>
<style>
:root{--bg:#fafaf8;--card:#fff;--fg:#222;--mute:#767676;--line:#e3e3df;--acc:#1a5fd0;--ok:#2e8b57}
@media(prefers-color-scheme:dark){:root{--bg:#161616;--card:#202020;--fg:#e8e8e8;--mute:#999;--line:#333;--acc:#6aa3ff;--ok:#5fcf8f}}
*{box-sizing:border-box}
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--fg);margin:0;padding:1rem}
main{max-width:860px;margin:0 auto}
h1{font-size:1.5rem;margin:.2rem 0}
.sub{color:var(--mute);margin:0 0 .8rem}
.bar{position:sticky;top:0;background:var(--bg);padding:.5rem 0;z-index:2;border-bottom:1px solid var(--line)}
.track{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin-top:.35rem}
.fill{height:100%;width:0;background:var(--ok);transition:width .2s}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:1rem;margin-top:1rem}
section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.7rem .9rem;break-inside:avoid}
section h2{font-size:1rem;margin:0 0 .4rem;display:flex;justify-content:space-between;align-items:baseline}
section h2 small{color:var(--mute);font-weight:400}
section.done h2 small{color:var(--ok)}
ul{list-style:none;margin:0;padding:0}
li{padding:.28rem 0;border-top:1px solid var(--line)}
li:first-child{border-top:0}
label{display:flex;gap:.55rem;align-items:flex-start;cursor:pointer}
input[type=checkbox]{margin-top:.25rem;accent-color:var(--ok);width:1rem;height:1rem;flex:none}
.t{flex:1}
.note{display:block;color:var(--mute);font-size:.82rem;margin-top:.1rem}
.chk .t .tx{color:var(--mute);text-decoration:line-through}
.badge{font-size:.68rem;background:var(--line);color:var(--mute);border-radius:4px;padding:0 .35rem;margin-left:.4rem;vertical-align:middle}
.add{display:flex;gap:.4rem;margin-top:.5rem}
.add input{flex:1;padding:.3rem .5rem;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
button{padding:.3rem .7rem;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg);cursor:pointer}
.tools{margin-top:1rem;display:flex;gap:.5rem}
.x{color:var(--mute);border:0;background:none;padding:0 .3rem}
@media print{.bar{position:static}.add,.tools,.x{display:none}body{background:#fff;color:#000}.grid{grid-template-columns:1fr 1fr}}
</style></head><body><main>
<h1>__TITLE__</h1><p class="sub">__SUB__</p>
<div class="bar"><span id="prog"></span><div class="track"><div class="fill" id="fill"></div></div></div>
<div class="grid" id="grid"></div>
<div class="tools"><button id="reset">Reset all ticks</button><button onclick="print()">Print</button></div>
<script id="spec" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById("spec").textContent);
const KEY="checklist:"+D.key;
let S={};try{S=JSON.parse(localStorage.getItem(KEY))||{}}catch(e){}
S.checked=S.checked||{};S.custom=S.custom||{};
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const grid=document.getElementById("grid");
const id=(s,t)=>s+"|"+t;
function all(sec){return sec.items.concat((S.custom[sec.name]||[]).map(t=>({text:t,note:"",custom:1})))}
function render(){
  grid.innerHTML="";let n=0,c=0;
  D.sections.forEach(sec=>{
    const el=document.createElement("section"),ul=document.createElement("ul");
    let sn=0,sc=0;
    all(sec).forEach(it=>{
      const k=id(sec.name,it.text),on=!!S.checked[k];sn++;if(on)sc++;
      const li=document.createElement("li"),lb=document.createElement("label");
      if(on)li.className="chk";
      const cb=Object.assign(document.createElement("input"),{type:"checkbox",checked:on});
      cb.onchange=()=>{S.checked[k]=cb.checked;if(!cb.checked)delete S.checked[k];save();render()};
      const t=document.createElement("span");t.className="t";
      const tx=document.createElement("span");tx.className="tx";tx.textContent=it.text;t.append(tx);
      if(it.origin){const b=document.createElement("span");b.className="badge";b.textContent=it.origin;t.append(b)}
      if(it.note){const nn=document.createElement("span");nn.className="note";nn.textContent=it.note;t.append(nn)}
      lb.append(cb,t);li.append(lb);
      if(it.custom){const x=document.createElement("button");x.className="x";x.textContent="\u00d7";x.title="Remove";
        x.onclick=()=>{S.custom[sec.name]=S.custom[sec.name].filter(v=>v!==it.text);delete S.checked[k];save();render()};li.append(x)}
      ul.append(li);
    });
    n+=sn;c+=sc;
    const h=document.createElement("h2");h.innerHTML="<span></span><small></small>";
    h.firstChild.textContent=sec.name;h.lastChild.textContent=sc+" / "+sn;
    if(sc===sn)el.className="done";
    const add=document.createElement("div");add.className="add";
    const inp=Object.assign(document.createElement("input"),{placeholder:"Add item\u2026"});
    const ab=document.createElement("button");ab.textContent="+";
    const go=()=>{const v=inp.value.trim();if(!v)return;(S.custom[sec.name]=S.custom[sec.name]||[]).push(v);save();render()};
    ab.onclick=go;inp.onkeydown=e=>{if(e.key==="Enter")go()};
    add.append(inp,ab);el.append(h,ul,add);grid.append(el);
  });
  document.getElementById("prog").textContent=c+" / "+n+" packed";
  document.getElementById("fill").style.width=(n?100*c/n:0)+"%";
}
document.getElementById("reset").onclick=()=>{if(confirm("Clear all ticks?")){S.checked={};save();render()}};
render();
</script></main></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", default="checklist.html")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    for f in ("title", "key"):
        if f not in spec:
            sys.exit(f"spec is missing required field '{f}'")
    data = {"key": spec["key"], "sections": build_sections(spec, Path(a.spec).resolve().parent)}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = (PAGE.replace("__TITLE__", html.escape(spec["title"]))
                .replace("__SUB__", html.escape(spec.get("subtitle", "")))
                .replace("__DATA__", blob))
    Path(a.out).write_text(page, encoding="utf-8", newline="\n")
    total = sum(len(s["items"]) for s in data["sections"])
    print(f"wrote {a.out}: {len(data['sections'])} sections, {total} items")


if __name__ == "__main__":
    main()
