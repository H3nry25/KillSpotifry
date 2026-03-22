import json, re, os, subprocess, threading, uuid, zipfile, queue
from pathlib import Path
from flask import Flask, render_template, request, jsonify, Response, send_from_directory

app = Flask(__name__)

DOWNLOAD_BASE = Path("/tmp/spotidl")
DOWNLOAD_BASE.mkdir(exist_ok=True)

# jobs[job_id] = { queue, done, zip_path, count }
jobs = {}


# ─── SPOTIFY SCRAPING ────────────────────────────────────────────────────────

def extraer_id(url, tipo):
    m = re.search(rf'{tipo}/([a-zA-Z0-9]+)', url)
    return m.group(1) if m else None

def _parse_embed(url):
    import requests as req
    r = req.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.DOTALL)
    return json.loads(m.group(1)) if m else {}

def obtener_playlist(pid):
    data = _parse_embed(f"https://open.spotify.com/embed/playlist/{pid}")
    out = []
    try:
        for item in data["props"]["pageProps"]["state"]["data"]["entity"]["trackList"]:
            t, a, img = item.get("title",""), item.get("subtitle",""), item.get("imageUrl","")
            if t: out.append({"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img})
    except: pass
    return out

def obtener_album(aid):
    data = _parse_embed(f"https://open.spotify.com/embed/album/{aid}")
    out = []
    try:
        entity = data["props"]["pageProps"]["state"]["data"]["entity"]
        album_img = ""
        try: album_img = entity["coverArt"]["sources"][0]["url"]
        except: pass
        for item in entity.get("trackList", []):
            t = item.get("title","")
            a = item.get("subtitle","")
            img = item.get("imageUrl","") or album_img
            if t: out.append({"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img})
    except: pass
    return out

def obtener_track(tid):
    data = _parse_embed(f"https://open.spotify.com/embed/track/{tid}")
    try:
        e = data["props"]["pageProps"]["state"]["data"]["entity"]
        t = e.get("name","")
        a = ", ".join(x.get("name","") for x in e.get("artists",[]))
        imgs = e.get("album",{}).get("images",[])
        img = imgs[0].get("url","") if imgs else ""
        if t: return [{"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img}]
    except: pass
    return []


# ─── CARÁTULAS ───────────────────────────────────────────────────────────────

def buscar_itunes(artista, titulo):
    import requests as req
    try:
        r = req.get("https://itunes.apple.com/search", timeout=6,
            params={"term": f"{artista} {titulo}", "media": "music", "limit": 1})
        res = r.json().get("results", [])
        if res:
            u = res[0].get("artworkUrl100","")
            return u.replace("100x100bb","600x600bb") if u else ""
    except: pass
    return ""

def obtener_imagen(imagen_url, artista, titulo):
    import requests as req
    for url in [imagen_url, buscar_itunes(artista, titulo)]:
        if not url: continue
        try:
            r = req.get(url, timeout=8)
            if r.status_code == 200 and len(r.content) > 1000:
                return r.content
        except: pass
    return None

def poner_caratula(path, img_bytes, artista, titulo):
    try:
        from mutagen.mp3 import MP3
        from mutagen.id3 import ID3, APIC, TIT2, TPE1, error as E
        audio = MP3(path, ID3=ID3)
        try: audio.add_tags()
        except E: pass
        audio.tags["APIC"] = APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=img_bytes)
        audio.tags["TIT2"] = TIT2(encoding=3, text=titulo)
        audio.tags["TPE1"] = TPE1(encoding=3, text=artista)
        audio.save(v2_version=3)
        return True
    except: return False


# ─── WORKER DE DESCARGA ──────────────────────────────────────────────────────

def sanitizar(n):
    n = re.sub(r'[\\/*?:"<>|]', "", n)
    return re.sub(r'\s+', ' ', n).strip()[:100]

def worker(job_id, canciones, carpeta):
    q = jobs[job_id]["queue"]
    total = len(canciones)
    ok_count = 0

    def push(event, data):
        q.put(f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n")

    for i, c in enumerate(canciones, 1):
        push("progress", {"i": i, "total": total, "pct": int(i/total*100), "song": c["query"]})

        nombre = sanitizar(c["query"])
        mp3_ok  = os.path.join(carpeta, f"{nombre}.mp3")
        salida  = os.path.join(carpeta, f"{nombre}.%(ext)s")

        cmd = ["yt-dlp", f"ytsearch1:{c['query']}", "--extract-audio",
               "--audio-format", "mp3", "--audio-quality", "0",
               "--output", salida, "--no-playlist", "--quiet", "--no-warnings"]
        try:
            subprocess.run(cmd, check=True, timeout=180)
            mp3_path = mp3_ok if os.path.exists(mp3_ok) else None
            if not mp3_path:
                lista = [os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.endswith(".mp3")]
                mp3_path = max(lista, key=os.path.getmtime) if lista else None

            if mp3_path:
                img = obtener_imagen(c["imagen"], c["artista"], c["titulo"])
                cover = poner_caratula(mp3_path, img, c["artista"], c["titulo"]) if img else False
                ok_count += 1
                push("song_ok", {"song": c["query"], "cover": cover})
            else:
                push("song_err", {"song": c["query"]})
        except Exception as e:
            push("song_err", {"song": c["query"], "msg": str(e)})

    # Empacar ZIP
    zip_path = str(DOWNLOAD_BASE / f"{job_id}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in Path(carpeta).glob("*.mp3"):
            zf.write(f, f.name)

    jobs[job_id].update({"done": True, "zip_path": zip_path, "count": ok_count})
    push("done", {"count": ok_count, "job_id": job_id})
    q.put(None)


# ─── RUTAS ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/fetch", methods=["POST"])
def api_fetch():
    d    = request.json
    tipo = d.get("tipo")
    url  = d.get("url","").strip()

    try:
        if tipo == "playlist":
            pid = extraer_id(url, "playlist")
            if not pid: return jsonify({"error":"Link inválido"}), 400
            songs = obtener_playlist(pid)
        elif tipo == "album":
            aid = extraer_id(url, "album")
            if not aid: return jsonify({"error":"Link inválido"}), 400
            songs = obtener_album(aid)
        elif tipo == "track":
            tid = extraer_id(url, "track")
            if not tid: return jsonify({"error":"Link inválido"}), 400
            songs = obtener_track(tid)
        elif tipo == "search":
            q = d.get("query","").strip()
            if not q: return jsonify({"error":"Escribe algo para buscar"}), 400
            songs = [{"query": q, "titulo": q, "artista": "", "imagen": ""}]
        else:
            return jsonify({"error":"Tipo inválido"}), 400

        if not songs:
            return jsonify({"error":"No se encontraron canciones. ¿El contenido es público?"}), 404

        return jsonify({"songs": songs, "total": len(songs)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/start", methods=["POST"])
def api_start():
    songs = request.json.get("songs", [])
    if not songs:
        return jsonify({"error":"Sin canciones"}), 400

    job_id  = str(uuid.uuid4())
    carpeta = str(DOWNLOAD_BASE / job_id)
    os.makedirs(carpeta, exist_ok=True)

    jobs[job_id] = {"queue": queue.Queue(), "done": False, "zip_path": None, "count": 0}
    threading.Thread(target=worker, args=(job_id, songs, carpeta), daemon=True).start()

    return jsonify({"job_id": job_id})


@app.route("/api/stream/<job_id>")
def api_stream(job_id):
    if job_id not in jobs:
        return jsonify({"error":"Job no encontrado"}), 404

    def gen():
        q = jobs[job_id]["queue"]
        while True:
            item = q.get()
            if item is None:
                break
            yield item

    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@app.route("/api/zip/<job_id>")
def api_zip(job_id):
    j = jobs.get(job_id)
    if not j or not j["done"]:
        return jsonify({"error":"No listo aún"}), 404
    zp = j["zip_path"]
    if not zp or not os.path.exists(zp):
        return jsonify({"error":"Archivo no encontrado"}), 404
    return send_from_directory(str(DOWNLOAD_BASE), f"{job_id}.zip",
                               as_attachment=True, download_name="music.zip")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)