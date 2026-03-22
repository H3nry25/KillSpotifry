import subprocess
import sys
import json
import re
import os
import time

CARPETA_DESTINO = r"C:\Users\Henry Moreta\Desktop\music"

# ══════════════════════════════════════════════
#   COLORES
# ══════════════════════════════════════════════
R   = "\033[0m"
B   = "\033[1m"
DIM = "\033[2m"
CY  = "\033[96m"
GR  = "\033[92m"
YE  = "\033[93m"
RE  = "\033[91m"
MA  = "\033[95m"
BL  = "\033[94m"
BG  = "\033[100m"

def cls():
    os.system("cls" if os.name == "nt" else "clear")

def separador(char="─", color=CY):
    print(f"  {color}{'─'*52}{R}")

def titulo_seccion(texto, emoji=""):
    print(f"\n  {CY}┌{'─'*50}┐{R}")
    print(f"  {CY}│{R}  {B}{emoji}  {texto:<46}{R}{CY}│{R}")
    print(f"  {CY}└{'─'*50}┘{R}\n")

def banner():
    cls()
    print(f"""
{MA}{B}
  ╔══════════════════════════════════════════════════╗
  ║                                                  ║
  ║    ░██████╗██████╗░░█████╗░████████╗██╗███████╗  ║
  ║    ██╔════╝██╔══██╗██╔══██╗╚══██╔══╝██║██╔════╝  ║
  ║    ╚█████╗░██████╔╝██║  ██║   ██║   ██║█████╗░░  ║
  ║    ░╚═══██╗██╔═══╝ ██║  ██║   ██║   ██║██╔══╝░░  ║
  ║    ██████╔╝██║     ╚█████╔╝   ██║   ██║██║       ║
  ║    ╚═════╝ ╚═╝      ╚════╝    ╚═╝   ╚═╝╚═╝       ║
  ║                                                  ║
  ║        🎵  Spotify Downloader  Pro  🎵           ║
  ╚══════════════════════════════════════════════════╝
{R}{DIM}        Sin cuenta · Sin límites · 100% gratis{R}
""")

def instalar():
    banner()
    print(f"  {BL}⚙  Preparando el programa...{R}\n")
    for p in ["yt-dlp", "requests", "mutagen"]:
        print(f"  {DIM}  instalando {p}...{R}", end="\r")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", p], check=True)
    print(f"  {GR}✔  Todo listo. Cargando menú...{R}")
    time.sleep(1)

# ══════════════════════════════════════════════
#   MENÚ PRINCIPAL
# ══════════════════════════════════════════════
def menu():
    banner()
    print(f"  {B}  ¿Qué quieres descargar hoy?{R}\n")
    opciones = [
        ("1", "🎧", "Playlist completa",        "Pega el link de tu playlist"),
        ("2", "💿", "Álbum completo",            "Pega el link del álbum"),
        ("3", "🎵", "Canción individual",        "Pega el link de la canción"),
        ("4", "🔍", "Buscar por nombre",          "Escribe artista y canción"),
    ]
    for num, emo, nombre, desc in opciones:
        print(f"  {CY}  [{num}]{R}  {emo}  {B}{nombre:<25}{R}  {DIM}{desc}{R}")

    print(f"\n  {DIM}  ──────────────────────────────────────────{R}")
    print(f"  {YE}  [5]{R}  📂  {DIM}Carpeta actual: {B}{CARPETA_DESTINO}{R}")
    print(f"  {RE}  [0]{R}  ❌  Salir\n")
    return input(f"  {MA}{B}  ▶  Opción: {R}").strip()

# ══════════════════════════════════════════════
#   SCRAPING SPOTIFY
# ══════════════════════════════════════════════
def extraer_id(url, tipo):
    match = re.search(rf'{tipo}/([a-zA-Z0-9]+)', url)
    return match.group(1) if match else None

def pedir_link_spotify(tipo_texto, tipo_url):
    print(f"\n  {YE}  Pega el link de {tipo_texto} de Spotify:{R}")
    print(f"  {DIM}  Ej: https://open.spotify.com/{tipo_url}/xxxxxxx{R}\n")
    while True:
        url = input(f"  {CY}  🔗 Link: {R}").strip()
        eid = extraer_id(url, tipo_url)
        if eid:
            return eid
        print(f"  {RE}  ✘ Link inválido, intenta de nuevo{R}")

def obtener_canciones_playlist(pid):
    import requests
    print(f"\n  {BL}  🔍 Leyendo playlist...{R}", flush=True)
    r = requests.get(f"https://open.spotify.com/embed/playlist/{pid}",
        headers={"User-Agent": "Mozilla/5.0 Chrome/124.0.0.0"}, timeout=15)
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)
    if not match: return []
    data = json.loads(match.group(1))
    canciones = []
    try:
        for item in data["props"]["pageProps"]["state"]["data"]["entity"]["trackList"]:
            t, a, img = item.get("title",""), item.get("subtitle",""), item.get("imageUrl","")
            if t: canciones.append({"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img})
    except: pass
    return canciones

def obtener_canciones_album(aid):
    import requests
    print(f"\n  {BL}  🔍 Leyendo álbum...{R}", flush=True)
    r = requests.get(f"https://open.spotify.com/embed/album/{aid}",
        headers={"User-Agent": "Mozilla/5.0 Chrome/124.0.0.0"}, timeout=15)
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)
    if not match: return []
    data = json.loads(match.group(1))
    canciones = []
    try:
        entity = data["props"]["pageProps"]["state"]["data"]["entity"]
        album_img = ""
        try:
            album_img = entity["coverArt"]["sources"][0]["url"]
        except: pass
        for item in entity.get("trackList", entity.get("tracks", {}).get("items", [])):
            # distintos formatos según versión del embed
            t = item.get("title", "") or item.get("name", "")
            a = item.get("subtitle", "") or ", ".join(art.get("name","") for art in item.get("artists",[]))
            img = item.get("imageUrl", "") or album_img
            if t: canciones.append({"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img})
    except: pass

    # fallback: buscar tracks en cualquier parte del JSON
    if not canciones:
        try:
            texto = match.group(1)
            titulos  = re.findall(r'"title"\s*:\s*"([^"]{2,80})"', texto)
            artistas = re.findall(r'"subtitle"\s*:\s*"([^"]{2,80})"', texto)
            imagenes = re.findall(r'"url"\s*:\s*"(https://i\.scdn\.co/[^"]+)"', texto)
            img_album = imagenes[0] if imagenes else ""
            for t, a in zip(titulos, artistas):
                canciones.append({"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img_album})
            canciones = list({c["query"]: c for c in canciones}.values())
        except: pass
    return canciones

def obtener_cancion_track(tid):
    import requests
    print(f"\n  {BL}  🔍 Leyendo canción...{R}", flush=True)
    r = requests.get(f"https://open.spotify.com/embed/track/{tid}",
        headers={"User-Agent": "Mozilla/5.0 Chrome/124.0.0.0"}, timeout=15)
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)
    if not match: return []
    data = json.loads(match.group(1))
    try:
        e = data["props"]["pageProps"]["state"]["data"]["entity"]
        t = e.get("name","")
        a = ", ".join(x.get("name","") for x in e.get("artists",[]))
        imgs = e.get("album",{}).get("images",[])
        img = imgs[0].get("url","") if imgs else ""
        if t: return [{"query": f"{a} - {t}", "titulo": t, "artista": a, "imagen": img}]
    except: pass
    return []

# ══════════════════════════════════════════════
#   CARÁTULAS
# ══════════════════════════════════════════════
def buscar_itunes(a, t):
    import requests
    try:
        r = requests.get("https://itunes.apple.com/search", timeout=6,
            params={"term": f"{a} {t}", "media": "music", "limit": 1})
        res = r.json().get("results", [])
        if res:
            u = res[0].get("artworkUrl100","")
            return u.replace("100x100bb","600x600bb") if u else ""
    except: pass
    return ""

def buscar_deezer(a, t):
    import requests
    try:
        r = requests.get("https://api.deezer.com/search", timeout=6,
            params={"q": f"{a} {t}", "limit": 1})
        tracks = r.json().get("data",[])
        if tracks:
            alb = tracks[0].get("album",{})
            return alb.get("cover_xl", alb.get("cover_big",""))
    except: pass
    return ""

def buscar_musicbrainz(a, t):
    import requests
    try:
        r = requests.get("https://musicbrainz.org/ws/2/recording/", timeout=6,
            params={"query": f'artist:"{a}" AND recording:"{t}"', "fmt": "json", "limit": 1},
            headers={"User-Agent": "SpotiDown/2.0"})
        recs = r.json().get("recordings",[])
        if recs:
            rels = recs[0].get("releases",[])
            if rels:
                mbid = rels[0].get("id","")
                if mbid:
                    ir = requests.get(f"https://coverartarchive.org/release/{mbid}/front-500",
                        timeout=6, allow_redirects=True)
                    if ir.status_code == 200 and ir.headers.get("Content-Type","").startswith("image"):
                        return ir.content
    except: pass
    return ""

def obtener_imagen(imagen_url, artista, titulo):
    import requests
    for fn, arg in [
        (lambda: requests.get(imagen_url, timeout=8).content if imagen_url else None, None),
        (lambda: requests.get(buscar_itunes(artista, titulo), timeout=8).content if buscar_itunes(artista, titulo) else None, None),
        (lambda: requests.get(buscar_deezer(artista, titulo), timeout=8).content if buscar_deezer(artista, titulo) else None, None),
        (lambda: buscar_musicbrainz(artista, titulo) if True else None, None),
    ]:
        try:
            result = fn()
            if result and isinstance(result, bytes) and len(result) > 1000:
                return result
        except: pass
    return None

def poner_caratula(mp3_path, img_bytes, artista, titulo):
    from mutagen.mp3 import MP3
    from mutagen.id3 import ID3, APIC, TIT2, TPE1, error as E
    try:
        audio = MP3(mp3_path, ID3=ID3)
        try: audio.add_tags()
        except E: pass
        audio.tags["APIC"] = APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=img_bytes)
        audio.tags["TIT2"] = TIT2(encoding=3, text=titulo)
        audio.tags["TPE1"] = TPE1(encoding=3, text=artista)
        audio.save(v2_version=3)
        return True
    except: return False

def tiene_caratula(mp3_path):
    try:
        from mutagen.mp3 import MP3
        from mutagen.id3 import ID3
        audio = MP3(mp3_path, ID3=ID3)
        return any(k.startswith("APIC") for k in (audio.tags.keys() if audio.tags else []))
    except: return False

def sanitizar(n):
    n = re.sub(r'[\\/*?:"<>|]', "", n)
    return re.sub(r'\s+', ' ', n).strip()

# ══════════════════════════════════════════════
#   DESCARGA PRINCIPAL
# ══════════════════════════════════════════════
def descargar(canciones, carpeta):
    os.makedirs(carpeta, exist_ok=True)
    total = len(canciones)
    registro = []

    print(f"\n  {CY}╔══════════════════════════════════════════════════╗{R}")
    print(f"  {CY}║{R}  {B}🎶 Iniciando descarga de {total} canción{'es' if total>1 else '':<22}{R}{CY}║{R}")
    print(f"  {CY}╚══════════════════════════════════════════════════╝{R}\n")

    for i, c in enumerate(canciones, 1):
        pct   = int(i / total * 30)
        barra = f"{GR}{'█'*pct}{DIM}{'░'*(30-pct)}{R}"
        pct_n = int(i / total * 100)
        print(f"  {barra} {B}{pct_n:>3}%{R}")
        print(f"  {CY}  [{i}/{total}]{R} {B}{c['query']}{R}")

        nombre_base  = sanitizar(c['query'])
        mp3_esperado = os.path.join(carpeta, f"{nombre_base}.mp3")
        salida       = os.path.join(carpeta, f"{nombre_base}.%(ext)s")

        cmd = ["yt-dlp", f"ytsearch1:{c['query']}", "--extract-audio",
               "--audio-format", "mp3", "--audio-quality", "0",
               "--output", salida, "--no-playlist", "--quiet",
               "--no-warnings", "--sleep-interval", "1"]

        try:
            subprocess.run(cmd, check=True)
            mp3_path = mp3_esperado if os.path.exists(mp3_esperado) else None
            if not mp3_path:
                archivos = [os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.endswith(".mp3")]
                if archivos:
                    mp3_path = max(archivos, key=os.path.getmtime)

            if mp3_path:
                img = obtener_imagen(c["imagen"], c["artista"], c["titulo"])
                if img:
                    ok = poner_caratula(mp3_path, img, c["artista"], c["titulo"])
                    if ok:
                        print(f"  {GR}  ✔ Descargada  🖼️  Con carátula{R}\n")
                    else:
                        print(f"  {GR}  ✔ Descargada  {YE}⏳ carátula pendiente{R}\n")
                else:
                    print(f"  {GR}  ✔ Descargada  {YE}⚠  Sin carátula{R}\n")
                registro.append({"path": mp3_path, **c})
            else:
                print(f"  {GR}  ✔ Descargada{R}\n")
        except subprocess.CalledProcessError:
            print(f"  {RE}  ✘ Error al descargar{R}\n")
        except Exception as e:
            print(f"  {RE}  ✘ {e}{R}\n")

    # ── Pase final ────────────────────────────
    print(f"\n  {BL}  🔎 Revisando carátulas faltantes...{R}")
    sin = [r for r in registro if os.path.exists(r["path"]) and not tiene_caratula(r["path"])]
    arregladas = 0
    for r in sin:
        img = obtener_imagen(r["imagen"], r["artista"], r["titulo"])
        if img and poner_caratula(r["path"], img, r["artista"], r["titulo"]):
            arregladas += 1

    con  = len(registro) - len(sin) + arregladas
    nope = len(sin) - arregladas

    print(f"""
  {CY}╔══════════════════════════════════════╗{R}
  {CY}║{R}  {B}📊  RESUMEN FINAL{R}                    {CY}║{R}
  {CY}╠══════════════════════════════════════╣{R}
  {CY}║{R}   🎵  Descargadas   {GR}{B}{len(registro):<4}{R}               {CY}║{R}
  {CY}║{R}   🖼️   Con carátula  {GR}{B}{con:<4}{R}               {CY}║{R}
  {CY}║{R}   ⚠️   Sin carátula  {YE}{B}{nope:<4}{R}               {CY}║{R}
  {CY}╠══════════════════════════════════════╣{R}
  {CY}║{R}   📁  {DIM}{carpeta[:34]:<34}{R}  {CY}║{R}
  {CY}╚══════════════════════════════════════╝{R}
""")

# ══════════════════════════════════════════════
#   FLUJOS
# ══════════════════════════════════════════════
def flujo_playlist(carpeta):
    titulo_seccion("PLAYLIST COMPLETA", "🎧")
    pid = pedir_link_spotify("la playlist", "playlist")
    c   = obtener_canciones_playlist(pid)
    if c:
        print(f"  {GR}  ✔ {len(c)} canciones detectadas{R}")
        descargar(c, carpeta)
    else:
        print(f"  {RE}  ✘ No se pudo leer. ¿La playlist es pública?{R}")

def flujo_album(carpeta):
    titulo_seccion("ÁLBUM COMPLETO", "💿")
    aid = pedir_link_spotify("el álbum", "album")
    c   = obtener_canciones_album(aid)
    if c:
        print(f"  {GR}  ✔ {len(c)} canciones en el álbum{R}")
        descargar(c, carpeta)
    else:
        print(f"  {RE}  ✘ No se pudo leer. ¿El álbum es público?{R}")

def flujo_track(carpeta):
    titulo_seccion("CANCIÓN INDIVIDUAL", "🎵")
    tid = pedir_link_spotify("la canción", "track")
    c   = obtener_cancion_track(tid)
    if c:
        print(f"  {GR}  ✔ Canción: {B}{c[0]['query']}{R}")
        descargar(c, carpeta)
    else:
        print(f"  {RE}  ✘ No se pudo leer la canción{R}")

def flujo_busqueda(carpeta):
    titulo_seccion("BUSCAR POR NOMBRE", "🔍")
    print(f"  {YE}  Escribe el nombre de la canción:{R}")
    print(f"  {DIM}  Ej: Bad Bunny Tití Me Preguntó{R}\n")
    q = input(f"  {CY}  🔍 Buscar: {R}").strip()
    if q:
        descargar([{"query": q, "titulo": q, "artista": "", "imagen": ""}], carpeta)

# ══════════════════════════════════════════════
#   MAIN
# ══════════════════════════════════════════════
def main():
    global CARPETA_DESTINO
    instalar()

    while True:
        op = menu()
        if op == "1":
            flujo_playlist(CARPETA_DESTINO)
        elif op == "2":
            flujo_album(CARPETA_DESTINO)
        elif op == "3":
            flujo_track(CARPETA_DESTINO)
        elif op == "4":
            flujo_busqueda(CARPETA_DESTINO)
        elif op == "5":
            print(f"\n  {YE}  Nueva carpeta (Enter = mantener actual):{R}")
            nueva = input(f"  {CY}  📂 Ruta: {R}").strip()
            if nueva:
                CARPETA_DESTINO = nueva
                print(f"  {GR}  ✔ Carpeta cambiada a: {B}{CARPETA_DESTINO}{R}")
            time.sleep(1)
            continue
        elif op == "0":
            cls()
            print(f"\n  {MA}{B}  👋  ¡Hasta luego! Que disfrutes la música 🎵{R}\n")
            break
        else:
            print(f"  {RE}  ✘ Opción inválida{R}")
            time.sleep(1)
            continue

        print(f"\n  {DIM}  Presiona Enter para volver al menú...{R}")
        input()

if __name__ == "__main__":
    main()