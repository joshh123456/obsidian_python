#!/usr/bin/env python3
"""PyNotes — clone d'Obsidian. Python stdlib uniquement, 100% hors-ligne.
Usage : python pynotes.py [dossier_vault]   (PORT=8765 par défaut)
Les notes sont de vrais fichiers .md dans le dossier du vault."""
import http.server, json, os, sys, shutil, time, mimetypes, webbrowser, urllib.parse as up
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent  # vault = dossier du script
PORT = int(os.environ.get("PORT", 8765))
ROOT.mkdir(parents=True, exist_ok=True)


def safe(p):
    q = (ROOT / p).resolve()
    if q != ROOT and ROOT not in q.parents:
        raise ValueError("chemin invalide")
    return q


def vault():
    notes, folders = {}, []
    for d, ds, fs in os.walk(ROOT):
        ds[:] = [x for x in ds if not x.startswith(".") and x != "__pycache__"]
        rel = os.path.relpath(d, ROOT).replace("\\", "/")
        if rel != ".": folders.append(rel)
        for f in fs:
            if f.endswith(".md"):
                fp = Path(d) / f; s = fp.stat()
                notes[(rel + "/" if rel != "." else "") + f] = {"c": fp.read_text("utf-8", "replace"), "m": s.st_mtime, "ct": s.st_ctime}
    return {"notes": notes, "folders": folders, "root": str(ROOT)}


def hist_dir(p): return ROOT / ".history" / p.replace("/", "__")


class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass

    def out(s, data, ct="application/json", code=200):
        if ct == "application/json": data = json.dumps(data).encode()
        elif isinstance(data, str): data = data.encode()
        s.send_response(code); s.send_header("Content-Type", ct); s.send_header("Content-Length", str(len(data))); s.end_headers(); s.wfile.write(data)

    def do_GET(s):
        u = up.urlparse(s.path); q = up.parse_qs(u.query)
        try:
            if u.path == "/": return s.out(PAGE, "text/html; charset=utf-8")
            if u.path == "/api/vault": return s.out(vault())
            if u.path == "/api/history":
                hd = hist_dir(q["p"][0]); r = []
                if hd.exists():
                    for f in sorted(hd.glob("*.md"), reverse=True)[:25]: r.append({"t": int(f.stem), "c": f.read_text("utf-8")})
                return s.out(r)
            if u.path.startswith("/files/"):
                f = safe(up.unquote(u.path[7:]))
                return s.out(f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            s.out({"error": "404"}, code=404)
        except Exception as e: s.out({"error": str(e)}, code=400)

    def do_POST(s):
        u = up.urlparse(s.path); raw = s.rfile.read(int(s.headers.get("Content-Length", 0)))
        try:
            if u.path == "/api/upload":
                name = Path(up.parse_qs(u.query)["name"][0]).name; d = ROOT / "Attachments"; d.mkdir(exist_ok=True)
                f = d / name; n = 1
                while f.exists(): f = d / f"{Path(name).stem}-{n}{Path(name).suffix}"; n += 1
                f.write_bytes(raw); return s.out({"p": "Attachments/" + f.name})
            d = json.loads(raw or b"{}"); op = u.path.rsplit("/", 1)[-1]
            if op == "save":
                f = safe(d["p"]); f.parent.mkdir(parents=True, exist_ok=True)
                if f.exists():
                    old = f.read_text("utf-8", "replace")
                    if old != d["c"]:  # historique : un instantané au plus toutes les 30 s
                        hd = hist_dir(d["p"]); hd.mkdir(parents=True, exist_ok=True)
                        if time.time() - max((int(x.stem) for x in hd.glob("*.md")), default=0) > 30:
                            (hd / f"{int(time.time())}.md").write_text(old, "utf-8")
                f.write_text(d["c"], "utf-8")
            elif op == "delete":
                f = safe(d["p"]); t = ROOT / ".trash"; t.mkdir(exist_ok=True); shutil.move(str(f), str(t / f"{int(time.time())}_{f.name}"))
            elif op == "move":
                a, b = safe(d["p"]), safe(d["to"])
                if b.exists(): return s.out({"error": "Existe déjà"})
                b.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(a), str(b))
            elif op == "mkdir": safe(d["p"]).mkdir(parents=True, exist_ok=True)
            s.out({"ok": 1})
        except Exception as e: s.out({"error": str(e)}, code=400)


PAGE = r"""<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>PyNotes</title>
<style>
:root{--bg:#1e1e1e;--bg2:#262626;--bg3:#323232;--tx:#dcddde;--mu:#8a8a8f;--ac:#a68cff;--line:#3a3a3a;--hv:#ffffff12;--r:6px;--fs:16px;--sw:260px;--rw:280px}
[data-t=light]{--bg:#fff;--bg2:#f5f5f6;--bg3:#e6e6ea;--tx:#2e3338;--mu:#7b7f86;--ac:#6c4be0;--line:#dcdce0;--hv:#00000010}
*{box-sizing:border-box}html,body{height:100%;margin:0}body{background:var(--bg);color:var(--tx);font:14px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;display:flex;overflow:hidden;position:relative}
button,input,textarea,select{font:inherit;color:inherit}[hidden]{display:none!important}i{font-style:normal;cursor:pointer}
#rail{width:44px;flex:none;background:var(--bg2);border-right:1px solid var(--line);display:flex;flex-direction:column;align-items:center;padding:8px 0;gap:2px}
#rail b,.ib{width:32px;height:32px;display:grid;place-items:center;border-radius:var(--r);cursor:pointer;color:var(--mu);font-weight:400;font-size:16px;transition:.15s;border:0;background:0}
#rail b:hover,#rail b.on,.ib:hover{background:var(--hv);color:var(--tx)}
#side,#right{background:var(--bg2);display:flex;flex-direction:column;min-width:0;transition:transform .2s}
#side{width:var(--sw);flex:none;border-right:1px solid var(--line)}#right{width:var(--rw);flex:none;border-left:1px solid var(--line);overflow:auto;padding:12px}
.rs{width:5px;flex:none;cursor:col-resize;margin:0 -2px;z-index:5;transition:.15s}.rs:hover{background:var(--ac)}
body.hs #side,body.hs #rs1,body.hr #right,body.hr #rs2{display:none}
#sbh{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;color:var(--mu);font-size:12px;text-transform:uppercase;letter-spacing:.05em}#sbh i{margin-left:8px;font-size:15px}#sbh i:hover{color:var(--tx)}
#sbc{flex:1;overflow:auto;padding:0 6px 12px}
.sec{color:var(--mu);font-size:11px;text-transform:uppercase;letter-spacing:.06em;padding:10px 8px 4px}
.row{display:flex;align-items:center;padding:3px 8px;border-radius:var(--r);cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:background .12s}
.row:hover{background:var(--hv)}.row.on{background:var(--hv);color:var(--ac)}.row.over{outline:1px dashed var(--ac)}.row .car{width:14px;color:var(--mu);font-size:10px}.row small{margin-left:auto;color:var(--mu)}
.acts{margin-left:auto;display:none;gap:6px;color:var(--mu)}.row:hover .acts{display:flex}.acts i:hover{color:var(--ac)}
#sq,#gq,#gt{width:calc(100% - 8px);margin:4px;padding:6px 10px;background:var(--bg);border:1px solid var(--line);border-radius:var(--r);outline:0}#sq:focus,#gq:focus{border-color:var(--ac)}
#sr small{display:block;color:var(--mu);white-space:normal;font-size:12px}#sr .row{display:block}
#main{flex:1;min-width:0;display:flex;flex-direction:column}
#tabs{display:flex;background:var(--bg2);border-bottom:1px solid var(--line);overflow-x:auto;min-height:36px;align-items:flex-end}
.tab{padding:6px 10px 6px 14px;border-radius:var(--r) var(--r) 0 0;cursor:pointer;color:var(--mu);display:flex;gap:8px;align-items:center;white-space:nowrap;max-width:200px;border-right:1px solid var(--line)}
.tab.on{background:var(--bg);color:var(--tx);box-shadow:inset 0 2px var(--ac)}.tab i{opacity:.5}.tab i:hover{opacity:1}
#notev,#graphv{flex:1;display:flex;flex-direction:column;min-height:0;position:relative}
#hd{display:flex;gap:6px;align-items:center;padding:6px 12px;border-bottom:1px solid var(--line)}
#ti{flex:1;min-width:0;background:0;border:0;outline:0;font-size:15px;font-weight:600;padding:4px}
.btn{background:var(--bg3);border:0;border-radius:var(--r);padding:4px 10px;cursor:pointer;transition:.15s}.btn:hover{background:var(--ac);color:#fff}
#body{flex:1;display:flex;min-height:0}#body>*{flex:1;overflow:auto;min-width:0}
#ed{resize:none;background:transparent;border:0;outline:0;font-size:var(--fs);line-height:1.7;padding:24px max(24px,calc((100% - var(--mw,780px))/2));tab-size:2}
#pv{padding:24px max(24px,calc((100% - var(--mw,780px))/2));font-size:var(--fs);line-height:1.7}
.edit #pv,.read #ed{display:none}.split #ed{border-right:1px solid var(--line);padding:24px}.split #pv{padding:24px}
#status{padding:3px 12px;color:var(--mu);font-size:12px;border-top:1px solid var(--line);display:flex;justify-content:space-between}
#empty{position:absolute;inset:0;display:grid;place-items:center;color:var(--mu);text-align:center;line-height:2}
#pv h1,#pv h2,#pv h3,#pv h4,#pv h5,#pv h6{line-height:1.25;margin:1.3em 0 .5em}
#ve h1,#ve h2,#ve h3,#ve h4,#ve h5,#ve h6{line-height:1.25;margin:1.3em 0 .5em}#pv h1{font-size:2em}
#ve h1{font-size:2em}#pv h2{font-size:1.6em}
#ve h2{font-size:1.6em}#pv h3{font-size:1.3em}
#ve h3{font-size:1.3em}#pv h4{font-size:1.1em}
#ve h4{font-size:1.1em}#pv h5,#pv h6{font-size:1em;color:var(--mu)}
#ve h5,#ve h6{font-size:1em;color:var(--mu)}
#pv p{margin:.6em 0}
#ve p{margin:.6em 0}#pv code{background:var(--bg3);padding:1px 5px;border-radius:4px;font:.9em ui-monospace,Menlo,Consolas,monospace}
#ve code{background:var(--bg3);padding:1px 5px;border-radius:4px;font:.9em ui-monospace,Menlo,Consolas,monospace}#pv pre{background:var(--bg2);border:1px solid var(--line);border-radius:var(--r);padding:12px;overflow:auto}
#ve pre{background:var(--bg2);border:1px solid var(--line);border-radius:var(--r);padding:12px;overflow:auto}#pv pre code{background:0;padding:0}
#ve pre code{background:0;padding:0}
#pv blockquote{margin:.8em 0;padding:0 14px;border-left:3px solid var(--ac);color:var(--mu)}
#ve blockquote{margin:.8em 0;padding:0 14px;border-left:3px solid var(--ac);color:var(--mu)}#pv table{border-collapse:collapse;margin:1em 0}
#ve table{border-collapse:collapse;margin:1em 0}#pv td,#pv th{border:1px solid var(--line);padding:5px 12px}
#ve td,#ve th{border:1px solid var(--line);padding:5px 12px}#pv th{background:var(--bg2)}
#ve th{background:var(--bg2)}#pv img{max-width:100%;border-radius:var(--r)}
#ve img{max-width:100%;border-radius:var(--r)}#pv hr{border:0;border-top:1px solid var(--line)}
#ve hr{border:0;border-top:1px solid var(--line)}
#pv a{color:var(--ac);cursor:pointer;text-decoration:none}
#ve a{color:var(--ac);cursor:pointer;text-decoration:none}#pv a:hover{text-decoration:underline}
#ve a:hover{text-decoration:underline}#pv a.new{opacity:.6;text-decoration:underline dashed}
#ve a.new{opacity:.6;text-decoration:underline dashed}#pv a.tag{background:var(--hv);padding:0 6px;border-radius:10px;font-size:.9em}
#ve a.tag{background:var(--hv);padding:0 6px;border-radius:10px;font-size:.9em}#pv li{list-style-position:inside}
#ve li{list-style-position:inside}#pv input[type=checkbox]{accent-color:var(--ac)}
#ve input[type=checkbox]{accent-color:var(--ac)}
.k{color:var(--ac)}.s{color:#e8b4a0}.c{color:var(--mu);font-style:italic}.n{color:#9cc3ff}
#right h4{margin:14px 0 6px;font-size:11px;color:var(--mu);text-transform:uppercase;letter-spacing:.06em}#right .it{padding:5px 8px;border-radius:var(--r);cursor:pointer}#right .it:hover{background:var(--hv)}#right .it small{display:block;color:var(--mu);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#right .meta{color:var(--mu);font-size:12px;line-height:1.8}#right .tg{display:inline-block;background:var(--hv);border-radius:10px;padding:0 8px;margin:2px;cursor:pointer;color:var(--ac)}
#gtb{display:flex;gap:6px;padding:8px;border-bottom:1px solid var(--line);align-items:center}#gtb input,#gtb select{width:auto;margin:0;flex:1;max-width:220px;background:var(--bg)}#cv{flex:1;width:100%;min-height:0;touch-action:none;cursor:grab}
#pk{position:fixed;inset:0;background:#0006;display:flex;justify-content:center;align-items:flex-start;padding-top:12vh;z-index:50}
#pkb{width:min(580px,92vw);background:var(--bg2);border:1px solid var(--line);border-radius:10px;box-shadow:0 20px 60px #0008;overflow:hidden;animation:pop .12s}
@keyframes pop{from{transform:scale(.97);opacity:0}}
#pki{width:100%;padding:14px 16px;background:0;border:0;border-bottom:1px solid var(--line);outline:0;font-size:16px}#pkl{list-style:none;margin:0;padding:6px;max-height:50vh;overflow:auto}
#pkl li{padding:7px 10px;border-radius:var(--r);cursor:pointer;display:flex;justify-content:space-between;gap:12px}#pkl li.on{background:var(--ac);color:#fff}#pkl small{opacity:.7}
#toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--bg3);padding:8px 16px;border-radius:20px;z-index:60;box-shadow:0 4px 20px #0006}
@media(max-width:900px){.rs{display:none}#side,#right{position:absolute;top:0;bottom:0;z-index:20;box-shadow:0 0 30px #0008}#side{left:44px;transform:translateX(-130%)}#right{right:0;transform:translateX(110%)}
body.s #side,body.r #right{transform:none}body.hs #side,body.hr #right{display:flex}.split #pv{display:none}}
#cm{position:fixed;z-index:70;min-width:190px;background:var(--bg2);border:1px solid var(--line);border-radius:8px;padding:4px;box-shadow:0 10px 40px #0007;animation:pop .1s}
#cm div{padding:6px 12px;border-radius:5px;cursor:pointer}#cm div:hover{background:var(--ac);color:#fff}#cm .red{color:#e5645a}#cm .red:hover{color:#fff;background:#e5645a}#cm hr{border:0;border-top:1px solid var(--line);margin:4px 0}
#pkt{padding:12px 16px 0;color:var(--mu);font-size:12px}.row.sel{color:var(--ac)}.row.root{font-weight:600}.acts i{padding:0 3px;font-size:15px}@media(hover:none){.acts{display:flex}}
#rail{width:60px;padding:8px 0;gap:2px}#rail b{width:52px;height:auto;padding:7px 0 5px;display:flex;flex-direction:column;gap:3px;font-size:10px;line-height:1;position:relative}#rail b.on{color:var(--ac);background:var(--hv)}#rail b.on::before{content:'';position:absolute;left:-4px;top:8px;bottom:8px;width:3px;border-radius:2px;background:var(--ac)}#rail hr{width:32px;border:0;border-top:1px solid var(--line);margin:6px 0}
#sbh{padding:12px 14px 8px;font-weight:600;font-size:13px;text-transform:none;letter-spacing:0;color:var(--tx)}
#sbtools{display:flex;gap:6px;padding:0 10px 8px}#sbtools button{flex:1;display:flex;align-items:center;justify-content:center;gap:6px;background:var(--bg3);border:0;border-radius:var(--r);padding:6px 8px;cursor:pointer;transition:.15s}#sbtools button:hover{background:var(--ac);color:#fff}#sbtools #nc{flex:none;width:34px;padding:6px 0}
.row{gap:6px;padding:5px 8px}.row svg{flex:none;color:var(--mu)}.row.dir>svg{color:var(--ac)}.row.on svg,.row:hover svg{color:inherit}.row .car{display:flex;width:auto;margin-right:-2px}.nm{flex:1;overflow:hidden;text-overflow:ellipsis}.pth{color:var(--mu);font-size:11px;max-width:45%;overflow:hidden;text-overflow:ellipsis;margin-left:6px}.cnt{margin-left:4px!important;font-size:11px}.fv svg{color:#e0b341}.row.cre{padding-top:3px;padding-bottom:3px}.row.cre input{flex:1;min-width:0;background:var(--bg);border:1px solid var(--ac);border-radius:4px;padding:3px 6px;outline:0}
.sech{display:flex;align-items:center;gap:6px;padding:9px 8px 5px;margin-top:6px;border-top:1px solid var(--line);color:var(--mu);font-size:11px;text-transform:uppercase;letter-spacing:.06em;cursor:pointer}.sech:first-child{border-top:0;margin-top:0}.sech:hover{color:var(--tx)}.sech span{flex:1}.empty2{color:var(--mu);font-size:12px;padding:3px 30px}
.crumbs{display:flex;flex-wrap:wrap;align-items:center;gap:2px;padding:4px 6px 8px;color:var(--mu);font-size:12px}.crumbs span{cursor:pointer;padding:1px 5px;border-radius:4px}.crumbs span:hover{background:var(--hv);color:var(--tx)}
#tb{display:flex;gap:2px;padding:4px 10px;overflow-x:auto;border-bottom:1px solid var(--line);flex:none;align-items:center}.tbb{flex:none;width:30px;height:28px;display:grid;place-items:center;border:0;background:0;border-radius:var(--r);color:var(--mu);cursor:pointer;transition:.12s}.tbb:hover{background:var(--hv);color:var(--tx)}.tsep{flex:none;width:1px;height:18px;background:var(--line);margin:0 4px}
#ed,#pv{font-family:var(--ef,inherit)}#pv mark{background:#f5d54a66;color:inherit;padding:0 2px;border-radius:3px}
#ve mark{background:#f5d54a66;color:inherit;padding:0 2px;border-radius:3px}
#pp{position:fixed;z-index:70;background:var(--bg2);border:1px solid var(--line);border-radius:8px;padding:4px;box-shadow:0 10px 40px #0007;min-width:150px}#pp .pi{padding:6px 12px;border-radius:5px;cursor:pointer;white-space:nowrap}#pp .pi:hover{background:var(--hv)}#pp .pal{display:grid;grid-template-columns:repeat(4,24px);gap:8px;padding:8px}#pp .pal b{width:24px;height:24px;border-radius:50%;cursor:pointer;border:1px solid var(--line)}#pp .tg2{display:grid;grid-template-columns:repeat(8,20px);gap:3px;padding:8px}#pp .tg2 b{width:20px;height:20px;border:1px solid var(--line);border-radius:3px;cursor:pointer}#pp .tg2 b.on{background:var(--ac);border-color:var(--ac)}
#set{position:fixed;inset:0;background:#0006;z-index:55;display:flex;align-items:center;justify-content:center}#setb{width:min(460px,92vw);max-height:86vh;overflow:auto;background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:4px 20px 14px;animation:pop .12s}#setb h3{display:flex;justify-content:space-between;align-items:center}#setb label{display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--line);gap:12px}
.seg{background:var(--bg3);border:0;padding:5px 11px;cursor:pointer}.seg:first-child{border-radius:6px 0 0 6px}.seg:last-child{border-radius:0 6px 6px 0}.seg.on{background:var(--ac);color:#fff}.swc{display:inline-block;width:20px;height:20px;border-radius:50%;margin-left:6px;cursor:pointer;border:2px solid transparent}.swc.on{border-color:var(--tx)}
#zx{display:none;position:fixed;top:10px;right:14px;z-index:30}body.zen #zx{display:grid}body.zen #rail,body.zen #side,body.zen #right,body.zen .rs,body.zen #tabs{display:none}
@media(max-width:900px){#side{left:60px}}
:root[data-t=dark] #ed,:root[data-t=dark] #pv{color:#fff}
#dr{position:fixed;inset:0;background:#0007;z-index:56;display:flex;align-items:center;justify-content:center}#drb{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:12px;width:min(840px,96vw);animation:pop .12s}#drt{display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin-bottom:8px}#drt input[type=color]{width:34px;height:28px;border:0;background:0;padding:0;cursor:pointer}#drt input[type=range]{width:90px}#drt label{display:flex;gap:4px;align-items:center;font-size:13px}#dc{width:100%;height:auto;display:block;background:var(--bg);border:1px dashed var(--line);border-radius:8px;touch-action:none;cursor:crosshair}.tbb.on{background:var(--hv);color:var(--ac)}
#ve{padding:24px max(24px,calc((100% - var(--mw,780px))/2));font-size:var(--fs);line-height:1.7;outline:0;caret-color:var(--ac);font-family:var(--ef,inherit)}:root[data-t=dark] #ve{color:#fff}#ve a{cursor:pointer}#ve pre{white-space:pre-wrap}
#body #ve,#body #ed,#body #pv{display:none}#body.edit #ve,#body.source #ed,#body.read #pv,#body.split #ed,#body.split #pv{display:block}
</style>
<body>
<div id=rail></div>
<div id=side><div id=sbh><span id=sbt>Dossiers</span></div><div id=sbtools><button id=nn title="Nouvelle note"></button><button id=nf title="Nouveau dossier"></button><button id=nc title="Tout replier / déplier"></button></div><div id=sbc></div></div><div class=rs id=rs1></div>
<div id=main><div id=tabs></div>
<div id=notev><div id=hd><i class=ib id=ts title="Panneau gauche">☰</i><input id=ti spellcheck=false><button class=btn id=bmode></button><i class=ib id=fav title="Favori">☆</i><i class=ib id=ti2 title="Panneau droit">ⓘ</i></div>
<div id=tb></div><div id=body class=edit><div id=ve contenteditable=true></div><textarea id=ed spellcheck=false placeholder="Écris en Markdown… [[lien]], #tag, glisse une image ici"></textarea><div id=pv></div></div><div id=status><span id=sst></span><span id=sroot style="opacity:.55;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:0 12px"></span><span id=swc></span></div>
<div id=empty>Aucune note ouverte<br>Ctrl+O ouvrir · Alt+N nouvelle note · Ctrl+P commandes</div></div>
<div id=graphv hidden><div id=gtb><i class=ib id=ts2>☰</i><input id=gq placeholder="Rechercher un nœud…"><select id=gt></select><button class=btn id=gl>Global</button><button class=btn id=gtg>Tags : oui</button><button class=btn id=gz1>＋</button><button class=btn id=gz2>−</button><button class=btn id=gz3>⌂</button></div><canvas id=cv></canvas></div></div>
<div class=rs id=rs2></div><div id=right></div>
<div id=pk hidden><div id=pkb><div id=pkt hidden></div><input id=pki><ul id=pkl></ul></div></div><i class=ib id=zx title="Quitter le mode concentré (Échap)"></i><div id=pp hidden></div><div id=set hidden></div><div id=dr hidden></div><div id=cm hidden></div><div id=toast hidden></div><input type=file id=imp accept=".md,text/markdown,text/plain" multiple hidden><input type=file id=imgin accept="image/*" multiple hidden>
<script>
const $=s=>document.querySelector(s),esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),rx=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
const api=async(u,d)=>(await fetch('/api/'+u,d?{method:'POST',body:JSON.stringify(d)}:undefined)).json();
const st=Object.assign({sec:{},sort:'name',acc:'',font:'sans',width:780,spell:false,zen:false,theme:'dark',fs:16,fav:[],recent:[],tabs:[],active:null,sw:260,rw:280,exp:{},mode:'edit'},JSON.parse(localStorage.ob||'{}'));
const keep=()=>localStorage.ob=JSON.stringify(st);
const IC={folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',folderopen:'<path d="M3 8V6a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v2M3 10h18l-2 8H5z"/>',
file:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',filep:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M12 11v6M9 14h6"/>',
folderp:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M12 10v5M9.5 12.5h5"/>',search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
tag:'<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1"/>',graph:'<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6"/>',
calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',command:'<path d="M9 9V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3z"/>',
sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',sliders:'<path d="M4 6h8M18 6h2M4 12h2M12 12h8M4 18h10M20 18h0"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
zen:'<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',chevR:'<path d="m9 6 6 6-6 6"/>',chevD:'<path d="m6 9 6 6 6-6"/>',star:'<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z"/>',
clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',more:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',collapse:'<path d="m7 11 5-5 5 5M7 18l5-5 5 5"/>',x:'<path d="M6 6l12 12M18 6 6 18"/>',
panel:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',panelr:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
heading:'<path d="M6 4v16M18 4v16M6 12h12"/>',bold:'<path d="M7 5h6a3.5 3.5 0 0 1 0 7H7zM7 12h7a3.5 3.5 0 0 1 0 7H7z"/>',italic:'<path d="M19 4h-9M14 20H5M15 4 9 20"/>',strike:'<path d="M4 12h16M16 6.5A4 4 0 0 0 12 5c-2.5 0-4 1.3-4 3 0 1.2.8 2 2 2.5M8 17.5A4.5 4.5 0 0 0 12 19c2.5 0 4.2-1.3 4.2-3.2"/>',
highlight:'<path d="m9 11-5 5v3h5l5-5M14 6l4 4M12 8l4 4 4-7-1-1z"/>',code:'<path d="m8 8-5 4 5 4M16 8l5 4-5 4M14 5l-4 14"/>',palette:'<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 1.5-2-.5-1 0-2 1.5-2h2a4 4 0 0 0 4-4c0-5-4.5-10-9-10z"/><circle cx="8" cy="11" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16" cy="11" r="1"/>',
size:'<path d="M4 19 9 6l5 13M5.8 15h6.4M16 19l2.5-6 2.5 6M17 17.5h3"/>',link:'<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',wl:'<path d="M9 4H6v16h3M15 4h3v16h-3"/>',
image:'<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="m21 16-5-5-8 8"/>',table:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
list:'<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',listo:'<path d="M10 6h10M10 12h10M10 18h10M4 5l1-1v4M4 14h2l-2 3h2"/>',check:'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
quote:'<path d="M4 6v12M9 8h11M9 12h11M9 16h7"/>',codeblock:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m10 10-2 2 2 2M14 10l2 2-2 2"/>',minus:'<path d="M5 12h14"/>',pen:'<path d="m4 20 4-1 11-11-3-3L5 16z"/>',line:'<path d="M5 19 19 5"/>',arrow:'<path d="M5 19 19 5M10 5h9v9"/>',rect:'<rect x="4" y="6" width="16" height="12" rx="1"/>',ellipse:'<ellipse cx="12" cy="12" rx="9" ry="6"/>',tri:'<path d="M12 4 21 19H3z"/>',eraser:'<path d="m8 20-4-4 10-10 6 6-7 7zM8 20h12M10 10l6 6"/>',undo:'<path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3"/>',trash:'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',shapes:'<rect x="3" y="12" width="9" height="9" rx="1"/><circle cx="16" cy="8" r="5"/>'};
const ic=(n,z=18,f)=>`<svg width=${z} height=${z} viewBox="0 0 24 24" fill=${f?'currentColor':'none'} stroke=currentColor stroke-width=1.8 stroke-linecap=round stroke-linejoin=round>${IC[n]}</svg>`;
function buildRail(){const t=([k,i,l])=>`<b data-s=${k} title="${l}">${ic(i,20)}<span>${l}</span></b>`,a=(id,i,l)=>`<b id=${id} title="${l}">${ic(i,20)}<span>${l}</span></b>`;
 $('#rail').innerHTML=[['notes','file','Notes'],['files','folder','Dossiers'],['search','search','Recherche'],['tags','tag','Tags']].map(t).join('')+'<hr>'+a('r-graph','graph','Graphe')+'<span style="flex:1"></span>'+a('r-pal','command','Palette')+a('r-zen','zen','Focus')+a('r-theme','sun','Thème')+a('r-set','sliders','Réglages');
 $('#ts').innerHTML=$('#ts2').innerHTML=ic('panel');$('#ti2').innerHTML=ic('panelr');$('#zx').innerHTML=ic('zen');$('#nn').innerHTML=ic('filep',16)+'<span>Note</span>';$('#nf').innerHTML=ic('folderp',16)+'<span>Dossier</span>';$('#nc').innerHTML=ic('collapse',16)}buildRail();
let V={notes:{},folders:[]},I={out:{},back:{},tags:{}},view='note',sb='files',curP=null,sq='',tS,tI,cwd='',dirty=null,cre=null,vstale=true,vfm='',vsel=null;
const base=p=>p.split('/').pop().replace(/\.md$/,''),dirOf=p=>p.includes('/')?p.slice(0,p.lastIndexOf('/')):'',mobile=()=>innerWidth<900;
function toast(m){const t=$('#toast');t.textContent=m;t.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(()=>t.hidden=true,2200)}
/* ---------- index : liens, backlinks, tags ---------- */
function resolve(n){n=n.split('|')[0].split('#')[0].trim().toLowerCase();if(!n)return null;for(const p in V.notes){const l=p.toLowerCase().replace(/\.md$/,'');if(l===n||l.split('/').pop()===n)return p}return null}
function tagsOf(c){const t=new Set(),fm=c.match(/^---\n([\s\S]*?)\n---/);if(fm){const m=fm[1].match(/^tags:\s*(.*)$/m);if(m)m[1].replace(/[\[\]]/g,'').split(/[, ]+/).filter(Boolean).forEach(x=>t.add(x.replace(/^#/,'')))}
 c.replace(/```[\s\S]*?```/g,'').replace(/(^|\s)#([^\W\d][\w\/-]*)/g,(m,a,b)=>t.add(b));return[...t]}
function reindex(){I={out:{},back:{},tags:{}};for(const p in V.notes)I.back[p]=[];for(const p in V.notes){const c=V.notes[p].c;I.tags[p]=tagsOf(c);const o=I.out[p]=[];c.replace(/(?<!!)\[\[([^\]]+)\]\]/g,(m,a)=>{const n=a.split('|')[0].split('#')[0].trim(),r=resolve(n);o.push({n,r})});o.forEach(x=>x.r&&x.r!==p&&!I.back[x.r].includes(p)&&I.back[x.r].push(p))}}
async function load(){V=await api('vault');reindex();st.tabs=st.tabs.filter(p=>V.notes[p]);if(!V.notes[st.active])st.active=st.tabs[0]||null;st.fav=st.fav.filter(p=>V.notes[p]);if(cwd&&!V.folders.includes(cwd))cwd=''}
/* ---------- Markdown ---------- */
function hl(c){const re=/(\/\/.*|#.*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|\b(def|class|return|if|elif|else|for|while|function|const|let|var|import|from|export|async|await|new|try|catch|except|in|of|with|as|True|False|None|true|false|null)\b|\b(\d+\.?\d*)\b/g;let o='',l=0,m;while(m=re.exec(c)){o+=esc(c.slice(l,m.index));o+=`<span class="${m[1]?'c':m[2]?'s':m[3]?'k':'n'}">${esc(m[0])}</span>`;l=re.lastIndex}return o+esc(c.slice(l))}
const furl=u=>/^(https?:|mailto:|data:)/.test(u)?u:'/files/'+encodeURI(u);
function inline(s){s=esc(s).replace(/&lt;span style=&quot;(color:#[0-9a-fA-F]{3,8}|font-size:[\d.]+em)&quot;&gt;/g,'<span style="$1">').replace(/&lt;\/span&gt;/g,'</span>').replace(/&lt;(\/?)u&gt;/g,'<$1u>').replace(/==([^=]+)==/g,'<mark>$1</mark>').replace(/!\[([^\]]*)\]\(([^)]+)\)/g,(m,a,u)=>`<img alt="${a}" data-u="${u}" src="${furl(u)}">`).replace(/!\[\[([^\]]+)\]\]/g,(m,a)=>`<img data-w="${a}" src="${furl(a)}">`)
 .replace(/\[\[([^\]]+)\]\]/g,(m,a)=>{const[t,al]=a.split('|');return `<a class="wl ${resolve(t)?'':'new'}" data-n="${t}">${al||t}</a>`})
 .replace(/\[([^\]]+)\]\(([^)]+)\)/g,(m,t,u)=>`<a href="${furl(u)}" target="_blank" rel="noopener">${t}</a>`)
 .replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/(^|[^*\w])\*([^*]+)\*/g,'$1<i style="cursor:auto">$2</i>').replace(/~~(.+?)~~/g,'<s>$1</s>')
 .replace(/(^|\s)#([^\W\d][\w\/-]*)/g,'$1<a class="tag" data-t="$2">#$2</a>');return s}
function md(src){src=src.replace(/^---\n[\s\S]*?\n---\n?/,m=>'\n'.repeat(m.split('\n').length-1));const L=src.split('\n'),o=[];let i=0,m;
 while(i<L.length){const l=L[i];
  if(/^```/.test(l)){const c=[];i++;while(i<L.length&&!/^```/.test(L[i]))c.push(L[i++]);i++;o.push(`<pre><code>${hl(c.join('\n'))}</code></pre>`);continue}
  if(m=l.match(/^(#{1,6})\s+(.*)/)){o.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`);i++;continue}
  if(/^(---+|\*\*\*+)\s*$/.test(l)){o.push('<hr>');i++;continue}
  if(/^>/.test(l)){const c=[];while(i<L.length&&/^>/.test(L[i]))c.push(L[i++].replace(/^>\s?/,''));o.push(`<blockquote>${md(c.join('\n'))}</blockquote>`);continue}
  if(/^\s*\|.*\|\s*$/.test(l)&&/^\s*\|?\s*:?-+/.test(L[i+1]||'')){const row=s=>s.trim().replace(/^\||\|$/g,'').split('|').map(x=>inline(x.trim())),h=row(l),b=[];i+=2;while(i<L.length&&/\|/.test(L[i]))b.push(row(L[i++]));o.push(`<table><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr>${b.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</table>`);continue}
  if(/^\s*([-*+]|\d+\.)\s/.test(l)){const t=/^\s*\d/.test(l)?'ol':'ul';let h='';while(i<L.length&&(m=L[i].match(/^(\s*)([-*+]|\d+\.)\s(\[( |x)\]\s)?(.*)/))){h+=`<li style="margin-left:${Math.floor(m[1].length/2)*20}px">${m[3]?`<input type=checkbox data-l="${i}" ${m[4]==='x'?'checked':''}> `:''}${inline(m[5])}</li>`;i++}o.push(`<${t}>${h}</${t}>`);continue}
  if(!l.trim()){i++;continue}
  const pr=[L[i++]];while(i<L.length&&L[i].trim()&&!/^(#{1,6}\s|```|>|\s*([-*+]|\d+\.)\s|\s*\|)/.test(L[i]))pr.push(L[i++]);o.push(`<p>${inline(pr.join('\n')).replace(/\n/g,'<br>')}</p>`)}
 return o.join('')}
/* ---------- opérations sur les notes ---------- */
const fill=(t,n)=>{const d=new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString();return t.replace(/{{title}}/g,n).replace(/{{date}}/g,d.slice(0,10)).replace(/{{time}}/g,d.slice(11,16))};
function open(p){cwd=dirOf(p);view='note';if(!st.tabs.includes(p))st.tabs.push(p);st.active=p;st.recent=[p,...st.recent.filter(x=>x!==p)].slice(0,15);keep();render()}
function closeTab(p){if(!p)return;const i=st.tabs.indexOf(p);st.tabs.splice(i,1);if(st.active===p)st.active=st.tabs[Math.min(i,st.tabs.length-1)]||null;curP=null;keep();render()}
async function newNote(name,folder,content){if(folder===undefined)folder=cwd;if(!name){let n=0;do name='Sans titre'+(n?' '+n:'');while(V.notes[(folder?folder+'/':'')+name+'.md']&&++n)}
 name=name.replace(/[\\/:*?"<>|]/g,'-').trim();const p=(folder?folder+'/':'')+name+'.md';if(V.notes[p])return open(p);
 const c=content!=null?content:`---\ncreated: ${new Date().toISOString()}\ntags: []\n---\n# ${name}\n\n`;await api('save',{p,c});V.notes[p]={c,m:Date.now()/1e3,ct:Date.now()/1e3};reindex();st.mode='edit';open(p);setTimeout(focusEd,60)}
function openLink(n){const r=resolve(n);r?open(r):newNote(n.split('#')[0].trim(),'')}
async function saveNote(q,c){if(!V.notes[q])return;V.notes[q].c=c;V.notes[q].m=Date.now()/1e3;return api('save',{p:q,c})}
async function mv(p,to){if(p===to||!to)return;await flush();const r=await api('move',{p,to});if(r.error)return toast(r.error);
 const m=x=>x===p?to:x.startsWith(p+'/')?to+x.slice(p.length):x;st.tabs=st.tabs.map(m);st.fav=st.fav.map(m);st.recent=st.recent.map(m);if(st.active)st.active=m(st.active);curP=null;await load();
 if(p.endsWith('.md')&&base(p)!==base(to)){const r2=new RegExp('(\\[\\[\\s*)'+rx(base(p))+'(\\s*[\\]|#])','gi');for(const q in V.notes){const c=V.notes[q].c,c2=c.replace(r2,'$1'+base(to)+'$2');if(c!==c2)await saveNote(q,c2)}reindex()}keep();render()}
async function del(p){await flush();if(!confirm(V.notes[p]?'Supprimer la note « '+base(p)+' » ?':'Supprimer le dossier « '+p+' » et tout son contenu ?'))return;const r=await api('delete',{p});if(r.error)return toast(r.error);toast('Supprimé · récupérable dans .trash');st.tabs=st.tabs.filter(x=>x!==p&&!x.startsWith(p+'/'));if(st.active===p||(st.active||'').startsWith(p+'/'))st.active=st.tabs[0]||null;curP=null;await load();keep();render()}
function touch(p,c){V.notes[p].c=c;$('#sst').textContent='Modification…';$('#swc').textContent=c.split(/\s+/).filter(Boolean).length+' mots';dirty={p,c};clearTimeout(tS);tS=setTimeout(flush,500);clearTimeout(tI);tI=setTimeout(()=>{reindex();renderRight();renderSide()},900)}
function edited(){const p=st.active,c=$('#ed').value;vstale=true;if(mode()!=='edit')$('#pv').innerHTML=md(c);touch(p,c)}
async function flush(){clearTimeout(tS);if(!dirty)return;const d=dirty;dirty=null;await saveNote(d.p,d.c);$('#sst').textContent='Enregistré ✓'}
addEventListener('beforeunload',()=>{if(dirty)fetch('/api/save',{method:'POST',body:JSON.stringify(dirty),keepalive:true})});document.addEventListener('visibilitychange',()=>document.hidden&&flush());
const mode=()=>st.mode;
async function upl(files){for(const f of files){const r=await(await fetch('/api/upload?name='+encodeURIComponent(f.name||'image.png'),{method:'POST',body:f})).json();if(r.p){insMd(f.type.startsWith('image/')?`![[${r.p}]]`:`[${f.name}](${r.p})`)}}}
/* ---------- rendu ---------- */
function render(){document.documentElement.dataset.t=st.theme;const s=document.documentElement.style;s.setProperty('--fs',st.fs+'px');s.setProperty('--sw',st.sw+'px');s.setProperty('--rw',st.rw+'px');s.setProperty('--mw',st.width+'px');s.setProperty('--ef',{sans:'inherit',serif:'Georgia,"Times New Roman",serif',mono:'ui-monospace,Menlo,Consolas,monospace'}[st.font]);st.acc?s.setProperty('--ac',st.acc):s.removeProperty('--ac');$('#ed').spellcheck=$('#ve').spellcheck=!!st.spell;document.body.classList.toggle('zen',!!st.zen);renderSide();renderTabs();renderMain();renderRight()}
function row(p,d=0,o={}){return `<div class="row file ${p===st.active?'on':''}" draggable=true data-p="${esc(p)}" style="padding-left:${d*16+8+(o.tree?16:0)}px">${ic('file',15)}<span class=nm>${esc(base(p))}</span>${o.path&&dirOf(p)?`<small class=pth>${esc(dirOf(p))}</small>`:''}${st.fav.includes(p)?`<span class=fv>${ic('star',12,1)}</span>`:''}<span class=acts><i data-a=menu title="Actions">${ic('more',15)}</i></span></div>`}
const srt=l=>st.sort==='mod'?l.slice().sort((a,b)=>V.notes[b].m-V.notes[a].m):l.slice().sort((a,b)=>base(a).localeCompare(base(b)));
function renderSide(){document.querySelectorAll('#rail b[data-s]').forEach(b=>b.classList.toggle('on',b.dataset.s===sb&&view!=='graph'));$('#sbt').textContent={notes:'Notes',files:'Dossiers',search:'Recherche',tags:'Tags'}[sb];$('#sbtools').hidden=!(sb==='files'||sb==='notes');$('#nc').hidden=sb!=='files';const c=$('#sbc');
 if(sb==='search'){if(!$('#sq')){c.innerHTML='<input id=sq placeholder="Titre, contenu, #tag…" spellcheck=false><div id=sr></div>';$('#sq').oninput=e=>{sq=e.target.value;doSearch()}}$('#sq').value=sq;doSearch();return}
 if(sb==='tags'){const t={};for(const p in I.tags)I.tags[p].forEach(x=>t[x]=(t[x]||0)+1);c.innerHTML=Object.keys(t).sort().map(x=>`<div class=row data-t="${esc(x)}">${ic('tag',14)}<span class=nm>${esc(x)}</span><small>${t[x]}</small></div>`).join('')||'<div class=empty2>Aucun tag</div>';return}
 if(sb==='notes'){const fav=st.fav.filter(p=>V.notes[p]),rec=st.recent.filter(p=>V.notes[p]).slice(0,8),all=srt(Object.keys(V.notes)),
  sec=(k,i,t,l,o)=>`<div class=sech data-sec="${k}">${ic(st.sec[k]===false?'chevR':'chevD',12)}${ic(i,14)}<span>${t}</span><small>${l.length}</small></div>`+(st.sec[k]===false?'':l.map(p=>row(p,0,o)).join('')||'<div class=empty2>Vide</div>');
  c.innerHTML=sec('fav','star','Favoris',fav,{})+sec('rec','clock','Récents',rec,{})+sec('all','file','Toutes les notes',all,{path:1});return}
 const root={d:{},f:[]},add=(path,f)=>{let n=root;const ps=path.split('/'),nm=ps.pop();ps.forEach(s=>n=n.d[s]=n.d[s]||{d:{},f:[]});f?n.f.push(path):n.d[nm]=n.d[nm]||{d:{},f:[]}};V.folders.forEach(f=>add(f,0));Object.keys(V.notes).forEach(p=>add(p,1));
 const cnt=n=>n.f.length+Object.values(n.d).reduce((s,x)=>s+cnt(x),0),vn=V.root?V.root.split(/[\\/]/).pop():'Vault',
 acts=`<span class=acts><i data-a=nn title="Nouvelle note ici">${ic('filep',15)}</i><i data-a=nf title="Nouveau dossier ici">${ic('folderp',15)}</i><i data-a=menu title="Actions">${ic('more',15)}</i></span>`,
 cr=d=>`<div class="row cre" style="padding-left:${d*16+24}px">${ic(cre.t==='note'?'file':'folderp',15)}<input id=cin placeholder="${cre.t==='note'?'Nom de la note…':'Nom du dossier…'}" spellcheck=false></div>`,
 R=(n,pre,d)=>(cre&&cre.parent===pre.slice(0,-1)?cr(d):'')+Object.keys(n.d).sort().map(k=>{const fp=pre+k,o=st.exp[fp]!==false;return `<div class="row dir ${fp===cwd?'sel':''}" draggable=true data-f="${esc(fp)}" style="padding-left:${d*16+6}px"><span class=car>${ic(o?'chevD':'chevR',13)}</span>${ic(o?'folderopen':'folder',16)}<span class=nm>${esc(k)}</span><small class=cnt>${cnt(n.d[k])}</small>${acts}</div>`+(o?R(n.d[k],fp+'/',d+1):'')}).join('')+srt(n.f).map(p=>row(p,d,{tree:1})).join(''),
 crumbs=`<div class=crumbs><span data-c="">${esc(vn)}</span>${cwd?cwd.split('/').map((s,i,a)=>` › <span data-c="${esc(a.slice(0,i+1).join('/'))}">${esc(s)}</span>`).join(''):''}</div>`,nN=Object.keys(V.notes).length;
 c.innerHTML=crumbs+`<div class="row dir root ${cwd===''?'sel':''}" data-f=""><span class=car>${ic('chevD',13)}</span>${ic('folderopen',16)}<span class=nm>${esc(vn)}</span><small class=cnt>${nN}</small>${acts}</div>`+R(root,'',1)+(!nN&&!V.folders.length?'<div class=empty2 style="line-height:1.6;padding:10px 12px">Vault vide.<br>Utilise les boutons Note / Dossier ou fais un clic droit.</div>':`<div class=empty2 style="padding:10px 8px">${nN} notes · ${V.folders.length} dossiers</div>`);
 const ci=$('#cin');if(ci){ci.focus();ci.onkeydown=e=>{e.stopPropagation();if(e.key==='Enter'){const v=ci.value.trim(),x=cre;cre=null;if(!v)return renderSide();x.t==='note'?newNote(v.replace(/\.md$/i,''),x.parent):mkFolder(x.parent,v)}else if(e.key==='Escape'){cre=null;renderSide()}};ci.onblur=()=>{if(cre){cre=null;renderSide()}}}}
function doSearch(){const q=sq.trim().toLowerCase(),r=$('#sr');if(!q){r.innerHTML=st.recent.filter(p=>V.notes[p]).map(p=>`<div class="row file" data-p="${esc(p)}">${esc(base(p))}</div>`).join('');return}
 const tg=/^(#|tag:)/.test(q)?q.replace(/^#|^tag:/,''):null;
 const res=Object.keys(V.notes).map(p=>{const lc=V.notes[p].c.toLowerCase(),t=base(p).toLowerCase(),i=lc.indexOf(q);let s=0;if(tg!==null)s=I.tags[p].some(x=>x.toLowerCase().startsWith(tg))?5:0;else{if(t.includes(q))s+=10+(t===q?10:0);if(i>=0)s+=1+Math.min(5,lc.split(q).length-2)}return{p,s,i}}).filter(x=>x.s).sort((a,b)=>b.s-a.s).slice(0,50);
 r.innerHTML=res.map(x=>`<div class="row file" data-p="${esc(x.p)}">${esc(base(x.p))}<small style="display:none"></small></div>${x.i>=0&&tg===null?`<small style="padding:0 8px 6px">…${esc(V.notes[x.p].c.slice(Math.max(0,x.i-30),x.i+80).replace(/\n/g,' '))}…</small>`:''}`).join('')||'<div class=sec>Aucun résultat</div>'}
function renderTabs(){$('#tabs').innerHTML=st.tabs.map(p=>`<div class="tab ${p===st.active&&view==='note'?'on':''}" data-p="${esc(p)}">${esc(base(p))}<i data-x>×</i></div>`).join('')}
function renderMain(){const g=view==='graph';$('#graphv').hidden=!g;$('#notev').hidden=g;if(g){gstart();return}
 const p=st.active,n=V.notes[p];$('#empty').hidden=!!n;$('#hd').style.visibility=n?'':'hidden';$('#body').style.display=n?'':'none';$('#status').style.visibility=n?'':'hidden';if(!n)return;
 $('#sroot').textContent=V.root||'';$('#body').className=st.mode;$('#tb').style.display=st.mode==='read'?'none':'';$('#bmode').textContent={edit:'✎ Visuel',read:'▤ Lecture',source:'‹› Markdown',split:'◫ Split'}[st.mode];$('#ti').value=base(p);$('#fav').innerHTML=ic('star',17,st.fav.includes(p));
 if(curP!==p){$('#ed').value=n.c;curP=p;vstale=true;$('#sst').textContent='';$('#swc').textContent=n.c.split(/\s+/).filter(Boolean).length+' mots'}$('#pv').innerHTML=md(n.c);if(st.mode==='edit'){if(vstale){vload(n.c);vstale=false}}else if($('#ed').value!==n.c&&document.activeElement!==$('#ed'))$('#ed').value=n.c}
function renderRight(){const p=st.active,n=V.notes[p],r=$('#right');if(!n){r.innerHTML='';return}const t=base(p),bl=I.back[p]||[],cr=(n.c.match(/^created:\s*(.+)$/m)||[])[1]||new Date(n.ct*1e3),fd=x=>new Date(x).toLocaleString('fr-FR');
 const sn=(c,t)=>{const l=c.split('\n').find(x=>x.toLowerCase().includes(t.toLowerCase()));return esc((l||'').trim().slice(0,120))},re=new RegExp('\\b'+rx(t)+'\\b','i');
 const un=Object.keys(V.notes).filter(q=>q!==p&&!bl.includes(q)&&re.test(V.notes[q].c)),out=(I.out[p]||[]);
 r.innerHTML=`<h4 style="margin-top:0">Propriétés</h4><div class=meta>Créée : ${fd(cr)}<br>Modifiée : ${fd(n.m*1e3)}<br>Dossier : ${esc(dirOf(p)||'/')}</div><div>${(I.tags[p]||[]).map(x=>`<span class=tg data-t="${esc(x)}">#${esc(x)}</span>`).join('')}</div>
 <h4>Backlinks (${bl.length})</h4>${bl.map(q=>`<div class=it data-p="${esc(q)}">${esc(base(q))}<small>${sn(V.notes[q].c,'[['+t)||sn(V.notes[q].c,t)}</small></div>`).join('')||'<div class=meta>Aucun</div>'}
 <h4>Mentions non liées (${un.length})</h4>${un.map(q=>`<div class=it data-p="${esc(q)}">${esc(base(q))}<small>${sn(V.notes[q].c,t)}</small><small><u data-lk="${esc(q)}" style="color:var(--ac)">Lier</u></small></div>`).join('')||'<div class=meta>Aucune</div>'}
 <h4>Liens sortants (${out.length})</h4>${out.map(x=>`<div class=it data-n="${esc(x.n)}" style="${x.r?'':'opacity:.6'}">${esc(x.n)}</div>`).join('')||'<div class=meta>Aucun</div>'}`}
/* ---------- événements ---------- */
$('#sbc').onclick=e=>{const a=e.target.closest('[data-a]'),row=e.target.closest('.row'),sh=e.target.closest('.sech'),cr=e.target.closest('[data-c]');if(sh){const k=sh.dataset.sec;st.sec[k]=st.sec[k]===false;keep();renderSide();return}if(cr){cwd=cr.dataset.c;renderSide();return}if(!row){if(sb==='files'){cwd='';renderSide()}return}const p=row.dataset.p,f=row.dataset.f;
 if(row.dataset.t!==undefined){sb='search';sq='#'+row.dataset.t;render();return}
 if(a){e.stopPropagation();if(a.dataset.a==='nn')startCreate('note',f);else if(a.dataset.a==='nf')startCreate('folder',f);else{const b=a.getBoundingClientRect();menu(b.left,b.bottom+4,itemsFor(p,f))}return}
 if(f!==undefined){cwd=f;if(f){st.exp[f]=st.exp[f]===false;keep()}renderSide()}else if(p){st.mode=sb==='notes'?'edit':'read';open(p);if(mobile())document.body.classList.remove('s')}};
$('#sbc').oncontextmenu=e=>{const r=e.target.closest('.row');if(r&&r.dataset.t!==undefined)return;e.preventDefault();menu(e.clientX,e.clientY,itemsFor(r&&r.dataset.p,r?r.dataset.f:''))};
$('#sbc').ondragstart=e=>{const r=e.target.closest('.file,.dir:not(.root)');r&&e.dataTransfer.setData('text/plain',r.dataset.p||r.dataset.f)};
$('#sbc').ondragover=e=>{e.preventDefault();document.querySelectorAll('.over').forEach(x=>x.classList.remove('over'));const d=e.target.closest('.dir');d&&d.classList.add('over')};
$('#sbc').ondrop=e=>{e.preventDefault();const s=e.dataTransfer.getData('text/plain'),d=e.target.closest('.dir');document.querySelectorAll('.over').forEach(x=>x.classList.remove('over'));if(!s||(!V.notes[s]&&!V.folders.includes(s)))return;const f=d?d.dataset.f:'';if(f===s||f.startsWith(s+'/')||f===dirOf(s))return;mv(s,(f?f+'/':'')+s.split('/').pop())};
$('#tabs').onclick=e=>{const t=e.target.closest('.tab');if(!t)return;e.target.dataset.x!==undefined?closeTab(t.dataset.p):open(t.dataset.p)};
$('#right').onclick=e=>{const l=e.target.closest('[data-lk]');if(l){e.stopPropagation();const q=l.dataset.lk,t=base(st.active);saveNote(q,V.notes[q].c.replace(new RegExp('\\b'+rx(t)+'\\b','i'),'[['+t+']]')).then(()=>{reindex();renderRight();toast('Lien créé')});return}
 const i=e.target.closest('[data-p],[data-n],[data-t]');if(!i)return;i.dataset.p?open(i.dataset.p):i.dataset.n?openLink(i.dataset.n):(sb='search',sq='#'+i.dataset.t,document.body.classList.remove('hs'),render())};
$('#pv').onclick=e=>{const a=e.target.closest('a');if(!a)return;if(a.dataset.n!==undefined)openLink(a.dataset.n);else if(a.dataset.t){sb='search';sq='#'+a.dataset.t;render()}};
$('#pv').onchange=e=>{const l=e.target.dataset.l;if(l===undefined)return;const L=$('#ed').value.split('\n');L[+l]=L[+l].replace(/\[( |x)\]/,x=>x==='[ ]'?'[x]':'[ ]');$('#ed').value=L.join('\n');edited()};
$('#ed').oninput=edited;$('#ed').ondragover=e=>e.preventDefault();$('#ed').ondrop=e=>{if(e.dataTransfer.files.length){e.preventDefault();upl(e.dataTransfer.files)}};$('#ed').onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();upl(e.clipboardData.files)}};
$('#ed').onkeydown=e=>{const ed=e.target,c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase(),a=ed.selectionStart,b=ed.selectionEnd;
 const wrap=w=>{ed.setRangeText(w+ed.value.slice(a,b)+w,a,b,'end');if(a===b)ed.selectionStart=ed.selectionEnd=a+w.length;edited()};
 if(c&&k==='b'){e.preventDefault();wrapSel('**')}else if(c&&k==='i'){e.preventDefault();wrapSel('*')}else if(c&&k==='k'){e.preventDefault();linkIns()}else if(c&&e.shiftKey&&k==='h'){e.preventDefault();wrapSel('==')}else if(c&&e.shiftKey&&k==='x'){e.preventDefault();wrapSel('~~')}
 else if(e.key==='Tab'){e.preventDefault();put('  ',a,b)}
 else if(e.altKey&&e.key==='Enter'){e.preventDefault();const ls=ed.value.lastIndexOf('\n',a-1)+1,le=ed.value.indexOf('\n',a),ln=ed.value.slice(ls,le<0?undefined:le),m=[...ln.matchAll(/\[\[([^\]]+)\]\]/g)].find(m=>a-ls>=m.index&&a-ls<=m.index+m[0].length);m?openLink(m[1]):toast('Place le curseur dans un [[lien]]')}
 else if(e.key==='Enter'&&!e.shiftKey){const ls=ed.value.lastIndexOf('\n',a-1)+1,m=ed.value.slice(ls,a).match(/^(\s*)([-*+]|\d+\.)\s(\[.\]\s)?/);if(m){e.preventDefault();if(ed.value.slice(ls,a)===m[0]){put('',ls,a)}else{const n=/\d/.test(m[2])?(parseInt(m[2])+1)+'.':m[2];put('\n'+m[1]+n+' '+(m[3]?'[ ] ':''),a,b)}}}};
$('#ti').onchange=e=>{const p=st.active,n=e.target.value.replace(/[\\/:*?"<>|]/g,'-').trim();n&&n!==base(p)?mv(p,(dirOf(p)?dirOf(p)+'/':'')+n+'.md'):e.target.value=base(p)};
const cycle=()=>{st.mode={edit:'read',read:'source',source:'split',split:'edit'}[st.mode];keep();renderMain()};$('#bmode').onclick=cycle;
function togFav(p){p=p||st.active;st.fav=st.fav.includes(p)?st.fav.filter(x=>x!==p):[...st.fav,p];keep();render()}$('#fav').onclick=()=>togFav();
const panel=s=>{mobile()?document.body.classList.toggle(s):document.body.classList.toggle('h'+s)};$('#ts').onclick=$('#ts2').onclick=()=>panel('s');$('#ti2').onclick=()=>panel('r');
document.querySelectorAll('#rail b[data-s]').forEach(b=>b.onclick=()=>{sb=b.dataset.s;view=view==='graph'?'note':view;document.body.classList.remove('hs');document.body.classList.add('s');render()});
const theme=()=>{st.theme=st.theme==='dark'?'light':'dark';keep();render()};$('#r-theme').onclick=theme;$('#r-pal').onclick=()=>palette();$('#nn').onclick=()=>startCreate('note');$('#nc').onclick=collapseAll;$('#r-set').onclick=settings;$('#r-zen').onclick=zen;$('#zx').onclick=zen;
$('#nf').onclick=()=>startCreate('folder');
const togGraph=()=>{view=view==='graph'?'note':'graph';render()};$('#r-graph').onclick=togGraph;
function rs(id,key,sg){$(id).onpointerdown=e=>{const x0=e.clientX,w0=st[key],mv=ev=>{st[key]=Math.max(160,Math.min(600,w0+sg*(ev.clientX-x0)));document.documentElement.style.setProperty('--'+key,st[key]+'px')},up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up);keep()};addEventListener('pointermove',mv);addEventListener('pointerup',up)}}rs('#rs1','sw',1);rs('#rs2','rw',-1);
/* ---------- gestion de fichiers : menu, renommer, déplacer, créer ---------- */
function menu(x,y,items){const m=$('#cm');m.innerHTML=items.map((it,i)=>it==='-'?'<hr>':`<div data-i=${i} class="${it.red?'red':''}">${esc(it.label)}</div>`).join('');m.hidden=false;m.style.left=Math.max(4,Math.min(x,innerWidth-m.offsetWidth-8))+'px';m.style.top=Math.max(4,Math.min(y,innerHeight-m.offsetHeight-8))+'px';m.onclick=e=>{const d=e.target.closest('[data-i]');if(d){m.hidden=true;items[+d.dataset.i].fn()}}}
document.addEventListener('click',e=>{if(!e.target.closest('#cm'))$('#cm').hidden=true;if(!e.target.closest('#pp'))$('#pp').hidden=true},true);
function itemsFor(p,f){if(p)return[{label:'Ouvrir',fn:()=>open(p)},{label:st.fav.includes(p)?'Retirer des favoris':'Ajouter aux favoris',fn:()=>togFav(p)},'-',{label:'Renommer  (F2)',fn:()=>renameItem(p)},{label:'Déplacer vers…',fn:()=>moveItem(p)},{label:'Dupliquer',fn:()=>newNote(base(p)+' copie',dirOf(p),V.notes[p].c)},{label:'Archiver',fn:()=>mv(p,'Archive/'+p.split('/').pop())},'-',{label:'Supprimer',red:1,fn:()=>del(p)}];
 const L=[{label:'Nouvelle note'+(f?' ici':''),fn:()=>startCreate('note',f||'')},{label:'Nouveau dossier'+(f?' ici':''),fn:()=>newFolder(f||'')}];if(f)L.push('-',{label:'Renommer',fn:()=>renameItem(f)},{label:'Déplacer vers…',fn:()=>moveItem(f)},'-',{label:'Supprimer le dossier',red:1,fn:()=>del(f)});return L}
function ask(t,def,cb){const o=$('#pk'),inp=$('#pki');$('#pkt').textContent=t;$('#pkt').hidden=false;$('#pkl').innerHTML='';$('#pkl').onclick=null;o.hidden=false;inp.value=def||'';inp.placeholder='';inp.oninput=null;const close=()=>o.hidden=true;
 inp.onkeydown=e=>{if(e.key==='Enter'){const v=inp.value.trim();close();v&&cb(v)}else if(e.key==='Escape')close()};o.onclick=e=>e.target===o&&close();inp.focus();inp.select()}
function newFolder(parent=''){startCreate('folder',parent)}
function renameItem(o){const isN=!!V.notes[o],old=isN?base(o):o.split('/').pop();ask('Renommer « '+old+' »',old,nv=>{nv=nv.replace(/\.md$/i,'').replace(/[\\/:*?"<>|]/g,'-');if(nv&&nv!==old)mv(o,(dirOf(o)?dirOf(o)+'/':'')+nv+(isN?'.md':''))});}
function moveItem(o){const isF=!V.notes[o],nm=o.split('/').pop();pick('Déplacer « '+nm+' » vers quel dossier ?',q=>{const w=words(q),t=q.trim(),r=[{label:'/ (racine)',f:''},...V.folders.slice().sort().map(f=>({label:f,f}))].filter(x=>!(isF&&(x.f===o||x.f.startsWith(o+'/')))&&x.f!==dirOf(o)&&w.every(k=>x.label.toLowerCase().includes(k))).map(x=>({label:x.label,hint:'dossier',fn:()=>mv(o,(x.f?x.f+'/':'')+nm)}));
 if(t&&!V.folders.includes(t))r.push({label:'Créer le dossier « '+t+' » et déplacer',hint:'Entrée',fn:async()=>{await api('mkdir',{p:t});await mv(o,t+'/'+nm)}});return r})}
/* ---------- création inline, zen, réglages ---------- */
function startCreate(t,parent){if(parent===undefined)parent=cwd;sb='files';view='note';if(parent)st.exp[parent]=true;cre={t,parent};document.body.classList.remove('hs');if(mobile())document.body.classList.add('s');render()}
async function mkFolder(parent,n){n=n.replace(/[\\:*?"<>|]/g,'-').replace(/^\/+|\/+$/g,'');if(!n)return;const p=(parent?parent+'/':'')+n,r=await api('mkdir',{p});if(r.error)return toast(r.error);if(parent)st.exp[parent]=true;cwd=p;await load();render()}
function collapseAll(){const any=V.folders.some(f=>st.exp[f]!==false);V.folders.forEach(f=>st.exp[f]=!any);keep();renderSide()}
function zen(){st.zen=!st.zen;keep();render()}
function settings(){const o=$('#set'),seg=(k,l)=>`<span>${l.map(([v,t])=>`<button class="seg ${st[k]===v?'on':''}" data-k=${k} data-v=${v}>${t}</button>`).join('')}</span>`;o.hidden=false;
 o.innerHTML=`<div id=setb><h3>Paramètres<i id=sx>${ic('x')}</i></h3><label>Thème${seg('theme',[['dark','Sombre'],['light','Clair']])}</label>
 <label>Couleur d’accent<span>${['','#7c5cff','#3b82f6','#06b6d4','#f59e0b','#ef4444','#ec4899'].map(c=>`<b class="swc ${(st.acc||'')===c?'on':''}" data-acc="${c}" style="background:${c||'#a68cff'}"></b>`).join('')}</span></label>
 <label>Police${seg('font',[['sans','Sans'],['serif','Serif'],['mono','Mono']])}</label><label>Taille du texte<input type=range min=12 max=24 value=${st.fs} data-r=fs></label>
 <label>Largeur du texte<input type=range min=500 max=1200 step=20 value=${st.width} data-r=width></label><label>Tri des notes${seg('sort',[['name','Nom'],['mod','Récentes']])}</label>
 <label>Correction orthographique<input type=checkbox ${st.spell?'checked':''} data-ck=spell></label></div>`}
$('#set').onclick=e=>{if(e.target.id==='set'||e.target.closest('#sx')){$('#set').hidden=true;return}const b=e.target.closest('[data-k]'),a=e.target.closest('[data-acc]');if(b)st[b.dataset.k]=b.dataset.v;else if(a)st.acc=a.dataset.acc;else return;keep();render();settings()};
$('#set').oninput=e=>{const t=e.target;if(t.dataset.r)st[t.dataset.r]=+t.value;else if(t.dataset.ck)st[t.dataset.ck]=t.checked;else return;keep();render()};
/* ---------- éditeur : barre de mise en forme ---------- */
const E=()=>$('#ed');
function put(t,a,b){const e=E();e.focus();e.setSelectionRange(a,b);if(!document.execCommand('insertText',false,t)){e.setRangeText(t,a,b,'end');edited()}}
function wrapSel(l,r){if(r===undefined)r=l;const e=E(),v=e.value,a=e.selectionStart,b=e.selectionEnd,t=v.slice(a,b);
 if(a>=l.length&&v.slice(a-l.length,a)===l&&v.slice(b,b+r.length)===r){put(t,a-l.length,b+r.length);e.setSelectionRange(a-l.length,a-l.length+t.length);return}
 put(l+t+r,a,b);e.setSelectionRange(a+l.length,a+l.length+t.length)}
function linePre(pre){const e=E(),v=e.value,a=e.selectionStart,b=e.selectionEnd,ls=a?v.lastIndexOf('\n',a-1)+1:0;let le=v.indexOf('\n',b);if(le<0)le=v.length;
 const L=v.slice(ls,le).split('\n'),ol=pre==='1. ',re=/^(#{1,6}\s|[-*+]\s\[.\]\s|[-*+]\s|\d+\.\s|>\s)/,all=pre&&L.every(l=>ol?/^\d+\.\s/.test(l):l.startsWith(pre));
 const out=L.map((l,i)=>all?l.replace(ol?/^\d+\.\s/:pre,''):(pre?(ol?(i+1)+'. ':pre):'')+l.replace(re,'')).join('\n');put(out,ls,le);e.setSelectionRange(ls,ls+out.length)}
function blockIns(t){const e=E(),v=e.value,a=e.selectionStart,b=e.selectionEnd;put((a&&v[a-1]!=='\n'?'\n':'')+t+'\n',a,b)}
function linkIns(){const e=E(),a=e.selectionStart,z=e.selectionEnd,t=e.value.slice(a,z);ask('Adresse du lien','https://',u=>put(`[${t||u}](${u})`,a,z))}
function stripSpan(){const e=E(),a=e.selectionStart,z=e.selectionEnd;put(e.value.slice(a,z).replace(/<\/?span[^>]*>/g,''),a,z)}
function pop(b,h,fn){const p=$('#pp'),r=b.getBoundingClientRect();p.innerHTML=h;p.hidden=false;p.style.left=Math.max(4,Math.min(r.left,innerWidth-p.offsetWidth-8))+'px';p.style.top=(r.bottom+4)+'px';p.onmouseover=null;p.onclick=e=>{const d=e.target.closest('[data-v]');if(d){p.hidden=true;fn(d.dataset.v)}}}
const pis=l=>l.map(([v,t])=>`<div class=pi data-v="${v}">${t}</div>`).join('');
function tbSrc(k,b){const e=E(),a=e.selectionStart,z=e.selectionEnd;switch(k){
 case 'h':pop(b,pis([['1','Titre 1'],['2','Titre 2'],['3','Titre 3'],['4','Titre 4'],['0','Texte normal']]),v=>linePre(v==='0'?'':'#'.repeat(+v)+' '));break;
 case 'bold':wrapSel('**');break;case 'italic':wrapSel('*');break;case 'strike':wrapSel('~~');break;case 'mark':wrapSel('==');break;case 'code':wrapSel('`');break;
 case 'color':pop(b,`<div class=pal>${['#ffffff','#8a8a8f','#000000','#e5645a','#f0a050','#e0c040','#4aa3df','#4fc3c8','#7c5cff','#d86aa8','#c084fc','#fda4af'].map(c=>`<b data-v="${c}" style="background:${c}"></b>`).join('')}</div>`+pis([['x','Retirer la couleur']]),v=>v==='x'?stripSpan():wrapSel(`<span style="color:${v}">`,'</span>'));break;
 case 'size':pop(b,pis([['.85em','Petit'],['x','Normal'],['1.3em','Grand'],['1.7em','Très grand'],['2.2em','Énorme']]),v=>v==='x'?stripSpan():wrapSel(`<span style="font-size:${v}">`,'</span>'));break;
 case 'link':linkIns();break;case 'wl':wrapSel('[[',']]');break;
 case 'img':pop(b,pis([['up','Depuis l’ordinateur…'],['url','Depuis une adresse (URL)…']]),v=>v==='up'?$('#imgin').click():ask('Adresse de l’image','https://',u=>put(`![](${u})`,a,z)));break;
 case 'table':pop(b,`<div class=tg2>${Array.from({length:48},(_,i)=>`<b data-v="${(i/8|0)+1},${i%8+1}"></b>`).join('')}</div><div id=tgl class=pi style="text-align:center">Tableau</div>`,v=>{const[r,c]=v.split(',').map(Number),h='|'+Array.from({length:c},(_,i)=>' Colonne '+(i+1)+' |').join(''),br='|'+'  |'.repeat(c);blockIns([h,'|'+' --- |'.repeat(c),...Array(r).fill(br)].join('\n'))});
  $('#pp').onmouseover=ev=>{const d=ev.target.closest('.tg2 b');if(!d)return;const[r,c]=d.dataset.v.split(',').map(Number);$('#pp').querySelectorAll('.tg2 b').forEach(x=>{const[y,w]=x.dataset.v.split(',').map(Number);x.classList.toggle('on',y<=r&&w<=c)});$('#tgl').textContent=r+' ligne(s) × '+c+' colonne(s)'};break;
 case 'draw':drawing();break;case 'ul':linePre('- ');break;case 'ol':linePre('1. ');break;case 'todo':linePre('- [ ] ');break;case 'quote':linePre('> ');break;case 'cb':wrapSel('```\n','\n```');break;case 'hr':blockIns('\n---\n');break}}
const TBS=[['h','heading','Titre'],'-',['bold','bold','Gras (Ctrl+B)'],['italic','italic','Italique (Ctrl+I)'],['strike','strike','Barré (Ctrl+Maj+X)'],['mark','highlight','Surligner (Ctrl+Maj+H)'],['code','code','Code'],'-',['color','palette','Couleur du texte'],['size','size','Taille du texte'],'-',['link','link','Lien (Ctrl+K)'],['wl','wl','Lien vers une note [[ ]]'],['img','image','Image'],['table','table','Tableau'],['draw','shapes','Dessin : formes, lignes, flèches'],'-',['ul','list','Liste à puces'],['ol','listo','Liste numérotée'],['todo','check','Cases à cocher'],['quote','quote','Citation'],['cb','codeblock','Bloc de code'],['hr','minus','Séparateur']];
$('#tb').innerHTML=TBS.map(x=>x==='-'?'<span class=tsep></span>':`<button class=tbb data-tb=${x[0]} title="${x[2]}">${ic(x[1],17)}</button>`).join('');
$('#tb').onmousedown=$('#pp').onmousedown=e=>e.preventDefault();$('#tb').onclick=e=>{const b=e.target.closest('[data-tb]');if(b)tbAct(b.dataset.tb,b)};$('#imgin').onchange=e=>{upl(e.target.files);e.target.value=''};
function shp(c,t,x0,y0,x1,y1,fl){c.beginPath();if(t==='line'||t==='arrow'){c.moveTo(x0,y0);c.lineTo(x1,y1);if(t==='arrow'){const a=Math.atan2(y1-y0,x1-x0),h=14+c.lineWidth*2;c.moveTo(x1,y1);c.lineTo(x1-h*Math.cos(a-.45),y1-h*Math.sin(a-.45));c.moveTo(x1,y1);c.lineTo(x1-h*Math.cos(a+.45),y1-h*Math.sin(a+.45))}}else if(t==='rect')c.rect(x0,y0,x1-x0,y1-y0);else if(t==='ellipse')c.ellipse((x0+x1)/2,(y0+y1)/2,Math.abs(x1-x0)/2,Math.abs(y1-y0)/2,0,0,7);else{c.moveTo((x0+x1)/2,y0);c.lineTo(x1,y1);c.lineTo(x0,y1);c.closePath()}if(fl&&!/line|arrow/.test(t))c.fill();c.stroke()}
function drawing(){const e=E(),a=e.selectionStart,z=e.selectionEnd,o=$('#dr'),T=[['pen','Crayon'],['line','Ligne'],['arrow','Flèche'],['rect','Rectangle'],['ellipse','Ellipse'],['tri','Triangle'],['eraser','Gomme']];o.hidden=false;
 o.innerHTML=`<div id=drb><div id=drt>${T.map(([k,l])=>`<button class="tbb ${k==='pen'?'on':''}" data-t=${k} title="${l}">${ic(k,18)}</button>`).join('')}<span class=tsep></span><input type=color id=dcol value=${st.theme==='dark'?'#ffffff':'#2e3338'} title="Couleur"><input type=range id=dw min=1 max=20 value=3 title="Épaisseur"><label><input type=checkbox id=dfill>Rempli</label><span class=tsep></span><button class=tbb id=dun title="Annuler le dernier trait">${ic('undo',18)}</button><button class=tbb id=dcl title="Tout effacer">${ic('trash',18)}</button><span style="flex:1"></span><button class=btn id=dcancel>Fermer</button><button class=btn id=dok>Insérer dans la note</button></div><canvas id=dc width=1200 height=640></canvas></div>`;
 const cv=$('#dc'),c=cv.getContext('2d'),snap=()=>c.getImageData(0,0,cv.width,cv.height),H=[snap()];let tool='pen',s0=null,lp=null,base=null;
 const pt=ev=>{const r=cv.getBoundingClientRect();return[(ev.clientX-r.left)*cv.width/r.width,(ev.clientY-r.top)*cv.height/r.height]},sty=()=>{c.lineCap=c.lineJoin='round';c.strokeStyle=c.fillStyle=$('#dcol').value;c.lineWidth=$('#dw').value*(tool==='eraser'?4:1.5);c.globalCompositeOperation=tool==='eraser'?'destination-out':'source-over'};
 cv.onpointerdown=ev=>{cv.setPointerCapture(ev.pointerId);s0=lp=pt(ev);base=snap();sty();if(tool==='pen'||tool==='eraser'){c.beginPath();c.moveTo(s0[0],s0[1]);c.lineTo(s0[0]+.1,s0[1]);c.stroke()}};
 cv.onpointermove=ev=>{if(!s0)return;const p=pt(ev);sty();if(tool==='pen'||tool==='eraser'){c.beginPath();c.moveTo(lp[0],lp[1]);c.lineTo(p[0],p[1]);c.stroke();lp=p}else{c.putImageData(base,0,0);shp(c,tool,s0[0],s0[1],p[0],p[1],$('#dfill').checked)}};
 cv.onpointerup=()=>{if(s0){s0=null;H.push(snap())}};
 $('#drt').onclick=ev=>{const b=ev.target.closest('button');if(!b)return;if(b.dataset.t){tool=b.dataset.t;document.querySelectorAll('#drt [data-t]').forEach(x=>x.classList.toggle('on',x===b))}else if(b.id==='dun'){if(H.length>1){H.pop();c.putImageData(H[H.length-1],0,0)}}else if(b.id==='dcl'){c.clearRect(0,0,cv.width,cv.height);H.push(snap())}else if(b.id==='dcancel')o.hidden=true;
  else if(b.id==='dok'){if(H.length<2)return toast('Dessin vide');cv.toBlob(async bl=>{const r=await(await fetch('/api/upload?name=dessin-'+Date.now()+'.png',{method:'POST',body:bl})).json();o.hidden=true;if(r.p){insMd('![['+r.p+']]');toast('Dessin inséré')}},'image/png')}}}
/* ---------- éditeur visuel (WYSIWYG) : HTML <-> Markdown ---------- */
const wrapI=(m,x)=>x.trim()?x.replace(/^(\s*)([\s\S]*?)(\s*)$/,'$1'+m+'$2'+m+'$3'):x,rgb2hex=c=>{const m=(c||'').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);return m?'#'+[1,2,3].map(i=>(+m[i]).toString(16).padStart(2,'0')).join(''):c};
function inl(n){let o='';for(const c of n.childNodes){if(c.nodeType===3){o+=c.data.replace(/\u00a0/g,' ').replace(/\u200b/g,'');continue}if(c.nodeType!==1)continue;const t=c.tagName,i=()=>inl(c);let x;
 if(t==='BR'){o+='\n';continue}else if(t==='B'||t==='STRONG')x=wrapI('**',i());else if(t==='I'||t==='EM')x=wrapI('*',i());else if(t==='S'||t==='STRIKE'||t==='DEL')x=wrapI('~~',i());
 else if(t==='U')x='<u>'+i()+'</u>';else if(t==='MARK')x=wrapI('==',i());else if(t==='CODE')x='`'+c.textContent+'`';
 else if(t==='A'){const tx=i();x=c.classList.contains('wl')?'[['+c.dataset.n+(tx&&tx!==c.dataset.n?'|'+tx:'')+']]':c.dataset.t?'#'+c.dataset.t:'['+tx+']('+(c.getAttribute('href')||'').replace(/^\/files\//,'')+')'}
 else if(t==='IMG')x=c.dataset.w?'![['+c.dataset.w+']]':'!['+(c.getAttribute('alt')||'')+']('+(c.dataset.u||(c.getAttribute('src')||'').replace(/^\/files\//,''))+')';
 else if(t==='INPUT')x='';
 else if(t==='SPAN'||t==='FONT'){let y=i();const q=c.style,col=q.color||(t==='FONT'?c.getAttribute('color'):''),bg=q.backgroundColor;if(/^[\d.]+em$/.test(q.fontSize))y=`<span style="font-size:${q.fontSize}">${y}</span>`;if(col)y=`<span style="color:${rgb2hex(col)}">${y}</span>`;
  if(bg&&bg!=='transparent')y=wrapI('==',y);if(+q.fontWeight>=600||q.fontWeight==='bold')y=wrapI('**',y);if(q.fontStyle==='italic')y=wrapI('*',y);if(/line-through/.test(q.textDecorationLine||q.textDecoration))y=wrapI('~~',y);x=y}
 else x=i();o+=x}return o}
function lst(el,d){const ol=el.tagName==='OL';let n=0;return[...el.children].filter(c=>c.tagName==='LI').map(li=>{n++;const cb=li.querySelector(':scope>input[type=checkbox]'),sub=[],d2=document.createElement('div');for(const c of li.childNodes){if(c.nodeType===1&&/^(UL|OL)$/.test(c.tagName))sub.push(lst(c,d+1));else if(c!==cb)d2.appendChild(c.cloneNode(true))}
 return '  '.repeat(d)+(ol?n+'. ':'- ')+(cb?(cb.checked?'[x] ':'[ ] '):'')+inl(d2).trim().replace(/\n/g,' ')+(sub.length?'\n'+sub.join('\n'):'')}).join('\n')}
function tbl(t){const R=[...t.rows].map(r=>[...r.cells].map(c=>inl(c).trim().replace(/\|/g,'\\|').replace(/\n/g,' ')));if(!R.length)return'';const n=Math.max(...R.map(r=>r.length)),row=r=>'| '+Array.from({length:n},(_,i)=>r[i]||'').join(' | ')+' |';return[row(R[0]),'|'+' --- |'.repeat(n),...R.slice(1).map(row)].join('\n')}
function blks(root){const out=[];let buf=[];const fl=()=>{if(!buf.length)return;const d=document.createElement('div');buf.forEach(n=>d.appendChild(n.cloneNode(true)));const x=inl(d).trim();if(x)out.push(x);buf=[]};
 for(const c of root.childNodes){const t=c.nodeType===1?c.tagName:'';if(!/^(H[1-6]|P|DIV|UL|OL|BLOCKQUOTE|PRE|TABLE|HR)$/.test(t)){buf.push(c);continue}fl();
  if(/^H\d$/.test(t))out.push('#'.repeat(+t[1])+' '+inl(c).trim());else if(t==='UL'||t==='OL')out.push(lst(c,0));else if(t==='BLOCKQUOTE')out.push(blks(c).split('\n').map(l=>'> '+l).join('\n'));
  else if(t==='PRE')out.push('```\n'+c.textContent.replace(/\n$/,'')+'\n```');else if(t==='TABLE')out.push(tbl(c));else if(t==='HR')out.push('---');
  else if(c.querySelector('ul,ol,table,pre,blockquote,h1,h2,h3,h4,h5,h6,p,div')){const x=blks(c);x&&out.push(x)}else{const x=inl(c).trim();if(x)out.push(x)}}fl();return out.join('\n\n')}
function vload(c){const m=c.match(/^---\n[\s\S]*?\n---\n?/);vfm=m?m[0]:'';const v=$('#ve');v.innerHTML=md(c.slice(vfm.length));if(!v.lastElementChild||v.lastElementChild.tagName!=='P')v.insertAdjacentHTML('beforeend','<p><br></p>')}
function vsync(){const p=st.active;if(p&&V.notes[p])touch(p,vfm+blks($('#ve')).trimEnd()+'\n')}
function focusEd(){if(st.mode==='edit'){const v=$('#ve'),r=document.createRange(),q=getSelection();v.focus();r.selectNodeContents(v);r.collapse(false);q.removeAllRanges();q.addRange(r)}else if(st.mode!=='read')$('#ed').focus()}
function saveSel(){const q=getSelection();vsel=q.rangeCount&&$('#ve').contains(q.anchorNode)?q.getRangeAt(0).cloneRange():null}
function insHtml(h){const v=$('#ve'),q=getSelection();v.focus();if(vsel){q.removeAllRanges();q.addRange(vsel)}else if(!v.contains(q.anchorNode)){const r=document.createRange();r.selectNodeContents(v);r.collapse(false);q.removeAllRanges();q.addRange(r)}vsel=null;document.execCommand('insertHTML',false,h)}
function insMd(t){if(st.mode==='edit')insHtml(inline(t)+'<br>');else{const e=E();put(t+'\n',e.selectionStart,e.selectionEnd)}}
function tbAct(k,b){st.mode==='edit'?tbVis(k,b):tbSrc(k,b)}
function tbVis(k,b){saveSel();const X=(c,v)=>document.execCommand(c,false,v),tx=getSelection().toString(),fr=()=>{const q=getSelection(),d=document.createElement('div');if(q.rangeCount)d.appendChild(q.getRangeAt(0).cloneContents());return d.innerHTML};
 $('#ve').focus();if(vsel){const q=getSelection();q.removeAllRanges();q.addRange(vsel)}
 switch(k){
 case 'h':pop(b,pis([['1','Titre 1'],['2','Titre 2'],['3','Titre 3'],['4','Titre 4'],['0','Texte normal']]),v=>X('formatBlock',v==='0'?'p':'h'+v));break;
 case 'bold':X('bold');break;case 'italic':X('italic');break;case 'strike':X('strikeThrough');break;
 case 'mark':X('styleWithCSS',true);X('hiliteColor','rgba(245,213,74,.4)');X('styleWithCSS',false);break;
 case 'code':insHtml(`<code>${esc(tx||'code')}</code>`);break;
 case 'color':pop(b,`<div class=pal>${['#ffffff','#8a8a8f','#000000','#e5645a','#f0a050','#e0c040','#4aa3df','#4fc3c8','#7c5cff','#d86aa8','#c084fc','#fda4af'].map(c=>`<b data-v="${c}" style="background:${c}"></b>`).join('')}</div>`+pis([['x','Retirer la mise en forme']]),v=>{if(v==='x')X('removeFormat');else{X('styleWithCSS',true);X('foreColor',v);X('styleWithCSS',false)}});break;
 case 'size':pop(b,pis([['.85em','Petit'],['x','Normal'],['1.3em','Grand'],['1.7em','Très grand'],['2.2em','Énorme']]),v=>v==='x'?X('removeFormat'):insHtml(`<span style="font-size:${v}">${fr()||'Texte'}</span>`));break;
 case 'link':ask('Adresse du lien','https://',u=>insHtml(`<a href="${esc(u)}">${esc(tx||u)}</a>`));break;
 case 'wl':{const wl=n=>`<a class="wl${resolve(n)?'':' new'}" data-n="${esc(n)}">${esc(tx||n)}</a>&nbsp;`;pick('Lier vers une note…',q=>{const w=words(q),t=q.trim(),l=Object.keys(V.notes).filter(p=>w.every(x=>p.toLowerCase().includes(x))).slice(0,30).map(p=>({label:base(p),hint:dirOf(p),fn:()=>insHtml(wl(base(p)))}));if(t&&!resolve(t))l.push({label:'Créer « '+t+' »',hint:'nouvelle note',fn:()=>insHtml(wl(t))});return l});break}
 case 'img':pop(b,pis([['up','Depuis l’ordinateur…'],['url','Depuis une adresse (URL)…']]),v=>v==='up'?$('#imgin').click():ask('Adresse de l’image','https://',u=>insHtml(`<img src="${esc(u)}" data-u="${esc(u)}" alt="">`)));break;
 case 'table':pop(b,`<div class=tg2>${Array.from({length:48},(_,i)=>`<b data-v="${(i/8|0)+1},${i%8+1}"></b>`).join('')}</div><div id=tgl class=pi style="text-align:center">Tableau</div>`,v=>{const[r,c]=v.split(',').map(Number);insHtml(`<table><tr>${Array.from({length:c},(_,i)=>`<th>Colonne ${i+1}</th>`).join('')}</tr>${('<tr>'+'<td><br></td>'.repeat(c)+'</tr>').repeat(r)}</table><p><br></p>`)});
  $('#pp').onmouseover=ev=>{const d=ev.target.closest('.tg2 b');if(!d)return;const[r,c]=d.dataset.v.split(',').map(Number);$('#pp').querySelectorAll('.tg2 b').forEach(x=>{const[y,w]=x.dataset.v.split(',').map(Number);x.classList.toggle('on',y<=r&&w<=c)});$('#tgl').textContent=r+' ligne(s) × '+c+' colonne(s)'};break;
 case 'draw':drawing();break;case 'ul':X('insertUnorderedList');break;case 'ol':X('insertOrderedList');break;
 case 'todo':insHtml('<ul><li><input type="checkbox">&nbsp;</li></ul>');break;
 case 'quote':{const a=getSelection().anchorNode,el=a&&(a.nodeType===3?a.parentElement:a);X('formatBlock',el&&el.closest('blockquote')?'p':'blockquote');break}
 case 'cb':insHtml(`<pre><code>${esc(tx||'code')}</code></pre><p><br></p>`);break;case 'hr':X('insertHorizontalRule');break}}
(function(){const V_=$('#ve');document.execCommand('defaultParagraphSeparator',false,'p');
 V_.addEventListener('input',e=>{vsync();if(e.inputType==='insertText'&&e.data===']'){const q=getSelection(),n=q.anchorNode;if(!n||n.nodeType!==3)return;const t=n.data.slice(0,q.anchorOffset),m=t.match(/\[\[([^\]\[]+)\]\]$/);if(!m)return;const r=document.createRange();r.setStart(n,t.length-m[0].length);r.setEnd(n,t.length);q.removeAllRanges();q.addRange(r);const nm=m[1].split('|')[0].trim();document.execCommand('insertHTML',false,`<a class="wl${resolve(nm)?'':' new'}" data-n="${esc(nm)}">${esc(m[1].split('|')[1]||nm)}</a>&nbsp;`)}});
 V_.onchange=vsync;
 V_.addEventListener('keydown',e=>{const q=getSelection(),c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase(),X=(a,v)=>document.execCommand(a,false,v);
  if(c&&k==='k'){e.preventDefault();tbVis('link',$('#tb'));return}if(c&&e.shiftKey&&k==='h'){e.preventDefault();tbVis('mark');return}if(c&&e.shiftKey&&k==='x'){e.preventDefault();X('strikeThrough');return}
  const a=q.anchorNode&&(q.anchorNode.nodeType===3?q.anchorNode.parentElement:q.anchorNode);
  if(e.key==='Tab'&&a){const td=a.closest('td,th'),li=a.closest('li');if(td){e.preventDefault();const cs=[...td.closest('table').querySelectorAll('td,th')],i=cs.indexOf(td)+(e.shiftKey?-1:1);if(cs[i]){const r=document.createRange();r.selectNodeContents(cs[i]);r.collapse(false);q.removeAllRanges();q.addRange(r)}}else if(li){e.preventDefault();X(e.shiftKey?'outdent':'indent')}return}
  if(e.key===' '&&q.isCollapsed&&q.anchorNode){let b=q.anchorNode;while(b&&b.parentNode!==V_)b=b.parentNode;if(!b||b.nodeType!==1)return;const t=b.textContent,R={'#':'h1','##':'h2','###':'h3','####':'h4','-':'ul','*':'ul','1.':'ol','>':'bq','[]':'td'},kk=/^\d+\.$/.test(t)?'1.':t,r0=document.createRange();r0.selectNodeContents(b);r0.setEnd(q.anchorNode,q.anchorOffset);
   if(R[kk]&&r0.toString().length===t.length){e.preventDefault();b.innerHTML='<br>';const r=document.createRange();r.setStart(b,0);r.collapse(true);q.removeAllRanges();q.addRange(r);const z=R[kk];if(z[0]==='h')X('formatBlock',z);else if(z==='bq')X('formatBlock','blockquote');else{X(z==='ol'?'insertOrderedList':'insertUnorderedList');if(z==='td')X('insertHTML','<input type="checkbox">&nbsp;')}}}});
 V_.onclick=e=>{const a=e.target.closest('a');if(!a||!getSelection().isCollapsed)return;if(a.classList.contains('wl'))openLink(a.dataset.n);else if(a.dataset.t){sb='search';sq='#'+a.dataset.t;render()}else if(e.ctrlKey||e.metaKey)window.open(a.href,'_blank')};
 V_.onpaste=e=>{const d=e.clipboardData;e.preventDefault();if(d.files.length)return upl(d.files);const t=d.getData('text/plain');document.execCommand('insertHTML',false,/\n/.test(t.trim())?md(t):esc(t))};
 V_.ondragover=e=>e.preventDefault();V_.ondrop=e=>{if(e.dataTransfer.files.length){e.preventDefault();upl(e.dataTransfer.files)}}})();
/* ---------- palette / quick switcher ---------- */
function pick(ph,get){const o=$('#pk'),inp=$('#pki'),ul=$('#pkl');let items=[],sel=0;o.hidden=false;$('#pkt').hidden=true;inp.value='';inp.placeholder=ph;
 const close=()=>o.hidden=true,draw=()=>{items=get(inp.value);sel=Math.max(0,Math.min(sel,items.length-1));ul.innerHTML=items.map((x,i)=>`<li class="${i===sel?'on':''}" data-i=${i}><span>${esc(x.label)}</span><small>${esc(x.hint||'')}</small></li>`).join('');const s=ul.querySelector('.on');s&&s.scrollIntoView({block:'nearest'})},go=i=>{const it=items[i];if(it){close();it.fn()}};
 inp.oninput=()=>{sel=0;draw()};inp.onkeydown=e=>{const n=items.length||1;if(e.key==='ArrowDown'){sel=(sel+1)%n;draw();e.preventDefault()}else if(e.key==='ArrowUp'){sel=(sel-1+n)%n;draw();e.preventDefault()}else if(e.key==='Enter')go(sel);else if(e.key==='Escape')close()};
 ul.onclick=e=>{const li=e.target.closest('li');li&&go(+li.dataset.i)};o.onclick=e=>e.target===o&&close();draw();inp.focus()}
const words=q=>q.toLowerCase().split(/\s+/).filter(Boolean);
function switcher(){pick('Ouvrir une note…',q=>{const w=words(q),all=Object.keys(V.notes),rk=p=>{const i=st.recent.indexOf(p);return i<0?99:i};let l=all.filter(p=>w.every(x=>p.toLowerCase().includes(x))).sort((a,b)=>rk(a)-rk(b)||a.localeCompare(b)).slice(0,30).map(p=>({label:base(p),hint:dirOf(p),fn:()=>open(p)}));
 if(q.trim()&&!all.some(p=>base(p).toLowerCase()===q.trim().toLowerCase()))l.push({label:'Créer « '+q.trim()+' »',hint:'Entrée',fn:()=>newNote(q.trim(),'')});return l})}
function tplPick(cb){const t=Object.keys(V.notes).filter(p=>p.startsWith('Templates/'));if(!t.length)return toast('Aucun template (dossier Templates/)');pick('Choisir un template…',q=>t.filter(p=>base(p).toLowerCase().includes(q.toLowerCase())).map(p=>({label:base(p),fn:()=>cb(V.notes[p].c)})))}
function cmds(){const p=st.active,has=!!V.notes[p];const c=[
 {label:'Nouvelle note',hint:'Alt+N',fn:()=>newNote()},{label:'Nouveau dossier',fn:()=>newFolder(cwd)},{label:'Paramètres',fn:settings},{label:'Insérer un dessin (formes, lignes, flèches)',fn:()=>st.active&&drawing()},{label:'Mode concentré',hint:'Ctrl+.',fn:zen},{label:'Nouvelle note depuis un template',fn:()=>tplPick(t=>newNote(null,undefined,fill(t,'Sans titre')))},
 {label:'Quick switcher',hint:'Ctrl+O',fn:switcher},{label:'Rechercher dans le vault',hint:'Ctrl+Maj+F',fn:()=>{sb='search';view='note';document.body.classList.remove('hs');render();$('#sq').focus()}},
 {label:'Afficher le graphe / retour à la note',hint:'Ctrl+G',fn:togGraph},{label:'Mode édition / split / lecture',hint:'Ctrl+E',fn:cycle},
 {label:'Basculer thème clair / sombre',fn:theme},{label:'Police +',fn:()=>{st.fs=Math.min(26,st.fs+1);keep();render()}},{label:'Police −',fn:()=>{st.fs=Math.max(11,st.fs-1);keep();render()}},
 {label:'Afficher / masquer le panneau gauche',fn:()=>panel('s')},{label:'Afficher / masquer le panneau droit',fn:()=>panel('r')},{label:'Importer des fichiers Markdown',fn:()=>$('#imp').click()}];
 if(has)c.push({label:'Insérer un template',fn:()=>tplPick(t=>{$('#ed').setRangeText(fill(t,base(p)),$('#ed').selectionStart,$('#ed').selectionEnd,'end');edited();renderMain()})},
 {label:st.fav.includes(p)?'Retirer des favoris':'Ajouter aux favoris',fn:()=>togFav()},{label:'Archiver la note',fn:()=>mv(p,'Archive/'+p.split('/').pop())},{label:'Renommer la note',hint:'F2',fn:()=>renameItem(p)},{label:'Déplacer la note vers…',fn:()=>moveItem(p)},
 {label:'Historique des modifications',fn:async()=>{const h=await api('history?p='+encodeURIComponent(p));if(!h.length)return toast('Pas encore d’historique');pick('Restaurer une version…',q=>h.map(x=>({label:new Date(x.t*1e3).toLocaleString('fr-FR'),hint:x.c.split(/\s+/).length+' mots',fn:async()=>{await saveNote(p,x.c);curP=null;reindex();render();toast('Version restaurée')}})))}},
 {label:'Exporter la note (.md)',fn:()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([V.notes[p].c],{type:'text/markdown'}));a.download=base(p)+'.md';a.click()}},
 {label:'Supprimer la note',fn:()=>del(p)},{label:'Fermer l’onglet',hint:'Alt+W',fn:()=>closeTab(p)});return c}
function palette(){pick('Commande…',q=>{const w=words(q);return cmds().filter(c=>w.every(x=>c.label.toLowerCase().includes(x)))})}
$('#imp').onchange=async e=>{for(const f of e.target.files)await newNote(f.name.replace(/\.md$/i,''),'',await f.text());e.target.value='';toast('Import terminé')};
addEventListener('keydown',e=>{const c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase();if(c&&k==='p'){e.preventDefault();palette()}else if(c&&k==='o'){e.preventDefault();switcher()}else if(c&&e.shiftKey&&k==='f'){e.preventDefault();sb='search';view='note';render();$('#sq').focus()}else if(c&&k==='g'){e.preventDefault();togGraph()}else if(c&&k==='e'){e.preventDefault();cycle()}else if(e.altKey&&k==='n'){e.preventDefault();newNote()}else if(e.altKey&&k==='w'){e.preventDefault();closeTab(st.active)}else if(c&&k==='.'){e.preventDefault();zen()}else if(c&&k==='s'){e.preventDefault();flush().then(()=>toast('Enregistré ✓'))}else if(e.key==='F2'&&st.active&&view==='note'){e.preventDefault();renameItem(st.active)}else if(e.key==='Delete'&&st.active&&view==='note'&&!document.activeElement.isContentEditable&&!/INPUT|TEXTAREA|SELECT|BUTTON/.test(document.activeElement.tagName))del(st.active);if(e.key==='Escape'){$('#cm').hidden=true;$('#pp').hidden=true;$('#set').hidden=true;$('#dr').hidden=true;if(st.zen&&!['pki','cin'].includes(e.target.id))zen()}});
/* ---------- graphe ---------- */
const GS={z:1,x:0,y:0,pos:{},local:false,q:'',tag:'',al:1,run:false,tags:true};let GD={nodes:[],edges:[],N:new Map()},gdrag=null,ghov=null;const cv=$('#cv'),nm=n=>n.tg?n.id:n.gh?n.id.slice(1):base(n.id);
function gbuild(){const N=new Map(),E=[],add=(id,gh,tg)=>{if(!N.has(id))N.set(id,{id,gh,tg,deg:0,o:GS.pos[id]=GS.pos[id]||{x:(Math.random()-.5)*300,y:(Math.random()-.5)*300,vx:0,vy:0}})};
 for(const p in V.notes){if(GS.tag&&!I.tags[p].includes(GS.tag))continue;add(p);I.out[p].forEach(l=>{if(GS.tag&&(!l.r||!I.tags[l.r].includes(GS.tag)))return;const t=l.r||'?'+l.n;if(t!==p){add(t,!l.r);E.push([p,t])}})}
 if(GS.tags)for(const p of [...N.keys()])if(V.notes[p])I.tags[p].forEach(t=>{add('#'+t,false,true);E.push([p,'#'+t])});
 let nodes=[...N.values()],edges=E;if(GS.local&&N.has(st.active)){const k=new Set([st.active]);for(let d=0;d<2;d++){const cur=new Set(k);edges.forEach(([a,b])=>{if(cur.has(a))k.add(b);if(cur.has(b))k.add(a)})}nodes=nodes.filter(n=>k.has(n.id));edges=edges.filter(([a,b])=>k.has(a)&&k.has(b))}
 edges.forEach(([a,b])=>{N.get(a).deg++;N.get(b).deg++});GD={nodes,edges,N};GS.al=1}
function gstart(){const tags=new Set();Object.values(I.tags).forEach(t=>t.forEach(x=>tags.add(x)));$('#gt').innerHTML='<option value="">Tous les tags</option>'+[...tags].sort().map(t=>`<option ${t===GS.tag?'selected':''}>${esc(t)}</option>`).join('');$('#gl').textContent=GS.local?'Local':'Global';gbuild();if(!GS.run){GS.run=true;requestAnimationFrame(gloop)}}
$('#gq').oninput=e=>GS.q=e.target.value;$('#gt').onchange=e=>{GS.tag=e.target.value;gbuild()};$('#gtg').onclick=()=>{GS.tags=!GS.tags;$('#gtg').textContent=GS.tags?'Tags : oui':'Tags : non';gbuild()};$('#gl').onclick=()=>{GS.local=!GS.local;$('#gl').textContent=GS.local?'Local':'Global';gbuild()};
$('#gz1').onclick=()=>GS.z=Math.min(4,GS.z*1.25);$('#gz2').onclick=()=>GS.z=Math.max(.15,GS.z/1.25);$('#gz3').onclick=()=>{GS.z=1;GS.x=GS.y=0};
function gstep(){const{nodes,edges,N}=GD;for(let i=0;i<nodes.length;i++){const a=nodes[i].o;for(let j=i+1;j<nodes.length;j++){const b=nodes[j].o;let dx=a.x-b.x,dy=a.y-b.y;const d=dx*dx+dy*dy+.01;if(d<90000){const s=Math.sqrt(d),f=2200/d*GS.al;dx/=s;dy/=s;a.vx+=dx*f;a.vy+=dy*f;b.vx-=dx*f;b.vy-=dy*f}}}
 edges.forEach(([x,y])=>{const a=N.get(x).o,b=N.get(y).o,dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1,f=(d-80)*.02*GS.al;a.vx+=dx/d*f;a.vy+=dy/d*f;b.vx-=dx/d*f;b.vy-=dy/d*f});
 nodes.forEach(n=>{const o=n.o;if(gdrag&&gdrag.n===n)return;o.vx=(o.vx-o.x*.01*GS.al)*.8;o.vy=(o.vy-o.y*.01*GS.al)*.8;o.x+=o.vx;o.y+=o.vy});GS.al*=.985}
function gloop(){if(view!=='graph'){GS.run=false;return}if(GS.al>.03||gdrag)gstep();gdraw();requestAnimationFrame(gloop)}
function gdraw(){const w=cv.clientWidth,h=cv.clientHeight,dp=devicePixelRatio||1;if(cv.width!==w*dp||cv.height!==h*dp){cv.width=w*dp;cv.height=h*dp}const c=cv.getContext('2d'),cs=getComputedStyle(document.documentElement),g=x=>cs.getPropertyValue(x).trim();
 c.setTransform(dp,0,0,dp,0,0);c.clearRect(0,0,w,h);c.translate(w/2+GS.x,h/2+GS.y);c.scale(GS.z,GS.z);const q=GS.q.toLowerCase(),hit=n=>!q||nm(n).toLowerCase().includes(q);
 c.lineWidth=1.4/GS.z;c.globalAlpha=.6;c.strokeStyle=g('--mu');c.beginPath();GD.edges.forEach(([a,b])=>{const p=GD.N.get(a).o,r=GD.N.get(b).o;c.moveTo(p.x,p.y);c.lineTo(r.x,r.y)});c.stroke();c.font='12px sans-serif';
 GD.nodes.forEach(n=>{const r=4+Math.sqrt(n.deg)*2;c.globalAlpha=hit(n)?(n.gh?.55:1):.15;c.fillStyle=n===ghov||n.id===st.active?g('--ac'):n.tg?'#e0a370':g('--mu');c.beginPath();c.arc(n.o.x,n.o.y,r,0,7);c.fill();if(GS.z>.7||n===ghov||(q&&hit(n))){c.fillStyle=g('--tx');c.fillText(nm(n),n.o.x+r+3,n.o.y+4)}});c.globalAlpha=1}
const gpt=e=>{const b=cv.getBoundingClientRect();return{x:(e.clientX-b.left-b.width/2-GS.x)/GS.z,y:(e.clientY-b.top-b.height/2-GS.y)/GS.z}},gfind=e=>{const p=gpt(e);return GD.nodes.find(n=>Math.hypot(n.o.x-p.x,n.o.y-p.y)<8+Math.sqrt(n.deg)*2)};
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);gdrag={n:gfind(e),sx:e.clientX,sy:e.clientY,mv:0,ox:GS.x,oy:GS.y}};
cv.onpointermove=e=>{if(!gdrag){const n=gfind(e);ghov=n||null;cv.style.cursor=n?'pointer':'grab';return}const dx=e.clientX-gdrag.sx,dy=e.clientY-gdrag.sy;gdrag.mv=Math.max(gdrag.mv,Math.hypot(dx,dy));
 if(gdrag.n){if(gdrag.mv>3){Object.assign(gdrag.n.o,gpt(e),{vx:0,vy:0});GS.al=Math.max(GS.al,.3)}}else{GS.x=gdrag.ox+dx;GS.y=gdrag.oy+dy}};
cv.onpointerup=()=>{const g=gdrag;gdrag=null;if(g&&g.n&&g.mv<4)g.n.tg?(sb='search',sq=g.n.id,view='note',render()):g.n.gh?newNote(g.n.id.slice(1),''):open(g.n.id)};
cv.onwheel=e=>{e.preventDefault();const k=e.deltaY<0?1.1:.9,b=cv.getBoundingClientRect(),mx=e.clientX-b.left-b.width/2,my=e.clientY-b.top-b.height/2,z=Math.min(4,Math.max(.15,GS.z*k)),r=z/GS.z;GS.x=mx-(mx-GS.x)*r;GS.y=my-(my-GS.y)*r;GS.z=z};
/* ---------- démarrage ---------- */
load().then(()=>{if(!st.active&&Object.keys(V.notes).length)open(Object.keys(V.notes)[0]);else render();if(mobile())document.body.classList.add('hr')});
</script></html>"""

if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"PyNotes → http://127.0.0.1:{PORT}   (vault : {ROOT})")
    try: webbrowser.open(f"http://127.0.0.1:{PORT}")
    except Exception: pass
    try: srv.serve_forever()
    except KeyboardInterrupt: print("\nBye")
