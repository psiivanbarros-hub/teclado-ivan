"""Grava as falas fixas do professor com a mesma voz de IA do aplicativo.

  python3 ferramentas/gerar_vozes.py --listar   mostra as falas e a duração estimada, sem custo
  python3 ferramentas/gerar_vozes.py            grava o que falta em voz/ e atualiza voz/indice.json

Pode ser interrompido e repetido: falas já gravadas não são cobradas de novo.
Usa a função voz-professor e a chave pública que já estão no aplicativo. Com ffmpeg, grava MP3. Sem ele, WAV."""
import base64, hashlib, json, pathlib, re, shutil, subprocess, sys, time, urllib.request, wave

RAIZ = pathlib.Path(__file__).resolve().parent.parent
VOZ = RAIZ / "voz"; INDICE = VOZ / "indice.json"
html = (RAIZ / "index.html").read_text("utf-8")
falas = json.loads(re.search(r"/\*FALAS_INICIO\*/(.*?)/\*FALAS_FIM\*/", html, re.S).group(1))
acordes = falas.pop("_acordes")
textos = [t.replace("{acorde}", a) for lista in falas.values() for t in lista
          for a in (acordes.values() if "{acorde}" in t else [""])]
indice = json.loads(INDICE.read_text("utf-8")) if INDICE.exists() else {}
indice = {t: a for t, a in indice.items() if t in textos and (VOZ / a).exists()}
faltam = [t for t in textos if t not in indice]
print(f"{len(textos)} falas, {len(faltam)} por gravar, cerca de {sum(map(len, faltam)) / 14 / 60:.1f} minutos de áudio.")
if "--listar" in sys.argv:
    print("\n".join(textos)); sys.exit()

url = re.search(r'const SUPA_URL="([^"]+)"', html).group(1) + "/functions/v1/voz-professor"
chave = re.search(r'const SUPA_ANON="([^"]+)"', html).group(1)
seguidas = 0
for n, texto in enumerate(faltam, 1):
    try:
        req = urllib.request.Request(url, json.dumps({"text": texto}).encode(), {
            "Content-Type": "application/json", "apikey": chave, "Authorization": "Bearer " + chave})
        with urllib.request.urlopen(req, timeout=90) as r: pcm = base64.b64decode(json.load(r)["audio"])
        segundos = len(pcm) / 48000
        if not 0.4 < segundos < 40: raise ValueError(f"duração estranha, {segundos:.1f} s")
    except Exception as e:
        seguidas += 1; print(f"{n}/{len(faltam)} falhou: {e}")
        if seguidas == 3: sys.exit("Três falhas seguidas. Parei para não insistir. Rode de novo mais tarde.")
        time.sleep(20); continue
    seguidas = 0
    base = VOZ / hashlib.sha1(texto.encode()).hexdigest()[:12]; wav = base.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    final = wav
    if shutil.which("ffmpeg"):
        final = base.with_suffix(".mp3")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", "loudnorm=I=-18:TP=-2", "-ar", "24000", "-b:a", "56k", final], check=True)
        wav.unlink()
    indice[texto] = final.name
    INDICE.write_text(json.dumps(indice, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{n}/{len(faltam)} {segundos:.1f} s  {texto[:60]}"); time.sleep(4)
print(f"Prontas: {len(indice)} de {len(textos)}.")
