"""Testes do motor de treino com um teclado MIDI simulado, sem rede.
Uso: pip install playwright && playwright install chromium && python tests/teste_motor.py"""
import functools, http.server, pathlib, sys, threading
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
class Mudo(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Mudo, directory=str(RAIZ)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/"
MIDI = '''const inp={state:"connected",name:"MIDI simulado"};
navigator.requestMIDIAccess=async()=>({inputs:new Map([[1,inp]]),outputs:new Map()});
window.on=n=>inp.onmidimessage({data:[0x90,n,70]});window.off=n=>inp.onmidimessage({data:[0x80,n,0]});
window.ch=a=>{a.forEach(on);a.forEach(off)};window.aula=async()=>{professorSay=async()=>{};startGuidedLesson();while(!document.querySelector("#feedback").textContent.startsWith("Contagem do professor: 1"))await zz(5)};window.zz=ms=>new Promise(r=>setTimeout(r,ms));
if(!localStorage.tecladoIvanVoz)localStorage.tecladoIvanVoz="off";'''
falhas = []
def confere(nome, obtido, esperado):
    ok = obtido == esperado
    print("ok   " if ok else "FALHA", nome, "" if ok else f"\n   obtido   {obtido}\n   esperado {esperado}")
    if not ok: falhas.append(nome)

with sync_playwright() as p:
    b = p.chromium.launch()
    def nova(antes=""):
        c = b.new_context(viewport={"width":1440,"height":900}, service_workers="block")
        c.add_init_script(MIDI + antes)
        c.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort())
        pg = c.new_page(); pg.on("pageerror", lambda e: (falhas.append("erro JS"), print("ERRO JS", e)))
        pg.goto(URL); pg.evaluate("connect()"); pg.wait_for_timeout(150); return pg

    pg = nova()
    for i in range(4):
        r = pg.evaluate('''i=>{const ex=exercises[i];beginTraining("exercicio",ex.title,exerciseChords(ex));return ex.notes.map(([n,f],k)=>{step=k;renderSeq();renderNow();
          const t=[...document.querySelectorAll(".target-key")];const verdes=[1,2,3,4,5].filter(d=>document.querySelector("#finger"+d+" .finger-shape").classList.contains("active"));
          return t.length===1&&+t[0].dataset.midi===60+n&&t[0].querySelector(".finger").textContent===String(f)&&verdes.join()===String(f)&&document.querySelector("#handNote"+f).textContent===names[n%12]&&document.querySelector("#handList").innerText.includes("Dedo "+f+",")})}''', i)
        confere(f"exercício {i+1}: tecla, dedo e mão iguais em todas as notas", all(r), True)
    confere("orientação do exercício cita o dedo certo", pg.evaluate('''()=>{const ex=exercises[1];beginTraining("exercicio",ex.title,exerciseChords(ex));return document.querySelector("#feedback").textContent.includes("o dedo 2 da mão direita")}'''), True)
    confere("acorde D mostra o dedo 3 na tecla preta", pg.evaluate('''()=>{beginTraining("musica","x",buildChords(["D"]));return [...document.querySelectorAll(".target-key .finger")].map(e=>e.textContent+getComputedStyle(e).display).sort()}'''), ["1flex","3flex","5flex"])

    for bpm in (60, 72, 84, 96):
        for dur, estilo in ((.4, "solto"), (1.15, "ligado")):
            pg = nova()
            r = pg.evaluate('''async([i,bpm,dur])=>{const ex=exercises[i];beginTraining("exercicio",ex.title,exerciseChords(ex));const b=60000/bpm,t0=performance.now();
              for(let k=0;k<ex.notes.length;k++){await zz(Math.max(0,t0+k*b-performance.now()));const n=60+ex.notes[k][0];on(n);setTimeout(()=>off(n),b*dur)}await zz(b*1.3);return [midiHits,midiWrong,rounds]}''', [0, bpm, dur])
            confere(f"cinco dedos perfeito, {bpm} por minuto, {estilo}", r, [9, 0, 1])
    pg = nova()
    confere("acordes perfeitos rápidos, troca ligada", pg.evaluate('''async()=>{let prev=[];for(let k=0;k<8;k++){const t=targetMidis(chords[step]);t.forEach(on);prev.filter(n=>!t.includes(n)).forEach(off);prev=t;await zz(500)}return [midiHits,midiWrong,rounds]}'''), [8, 0, 2])
    pg = nova()
    confere("nota errada conta uma vez e o acorde fecha ao soltar", pg.evaluate('''()=>{on(60);on(64);on(65);on(67);const antes=midiHits;off(65);return [antes,midiHits,midiWrong]}'''), [0, 1, 1])
    pg = nova()
    confere("acorde repetido exige tocar de novo", pg.evaluate('''async()=>{beginTraining("musica","x",buildChords(["C","C"]));[60,64,67].forEach(on);off(60);off(64);off(67);const a=midiHits;await zz(350);ch([60,64,67]);return [a,midiHits,midiWrong]}'''), [1, 2, 0])
    confere("confirmação visual dura 1 segundo", pg.evaluate('''async()=>{beginTraining("musica","x",buildChords(["C","F"]));ch([60,64,67]);const v=()=>[document.querySelector("#target").textContent,document.querySelector("#hitBanner").style.display];await zz(800);const a=v();await zz(400);return [a,v()]}'''), [["C","block"],["F","none"]])

    pg = nova()
    confere("som do exemplo igual ao desenho", pg.evaluate('''async()=>{const ouvido=[];playChord=m=>ouvido.push(m.join());runDemo();await zz(10800);return ouvido}'''), ["60,64,67","69,72,76","65,69,72","67,71,74"])
    pg = nova()
    confere("uma só demonstração por vez", pg.evaluate('''async()=>{let n=0;playChord=()=>n++;runDemo();await zz(900);runDemo();await zz(3000);return n}'''), 3)
    confere("tocar durante o exemplo não pontua", pg.evaluate('''()=>{ch([60,64,67]);ch([61]);return [midiHits,midiWrong]}'''), [0, 0])

    pg = nova()
    confere("música não conclui missão", pg.evaluate('''async()=>{beginTraining("musica","Porque Ele Vive",buildChords(["C","F","G"]));for(let k=0;k<6;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);return [localStorage.tecladoIvanMissoesFeitas||null,!!document.querySelector("#missionDoneOverlay"),rounds]}'''), [None, False, 2])
    confere("missão conclui com 2 voltas", pg.evaluate('''async()=>{beginTraining("missao","Missão 1, os 4 acordes",buildChords(["C","Am","F","G"]));for(let k=0;k<8;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);return [localStorage.tecladoIvanMissoesFeitas,document.querySelector("#missionDoneOverlay").style.display]}'''), ["[0]", "flex"])

    pg = nova()
    pg.evaluate('document.querySelector("#missionSelect").value=7;document.querySelector("#missionStart").click()'); pg.reload(); pg.wait_for_timeout(200)
    confere("recarregar mantém a missão", pg.evaluate('[document.querySelector("#trainTitle").textContent,currentMissionIdx,chords.map(c=>c.name).join()]'), ["Missão 8, tom de Sol", 7, "G,C,D,Em"])

    pg = nova()
    r = pg.evaluate('''async()=>{await aula();await zz(650*4+400);const antes=midiHits;ch([60,64,67]);return [antes,midiHits,profile.chords.C.timeTotal]}''')
    confere("hesitação não inclui a aula", [r[0], r[1], r[2] < 1500], [0, 1, True])
    pg = nova()
    r = pg.evaluate('''async()=>{await aula();await zz(650*4-80);ch([60,64,67]);await zz(300);return [midiHits,midiWrong,chords[step].name]}''')
    confere("entrar no tempo 1, levemente adiantado, conta", r, [1, 0, "Am"])
    pg = nova('if(!localStorage.tecladoIvanPerfil)localStorage.tecladoIvanPerfil=JSON.stringify({chords:{C:{hits:3,wrong:2,timeTotal:50000}}});')
    confere("médias antigas recomeçam e acertos ficam", pg.evaluate("[profile.chords.C.hits,profile.chords.C.wrong,profile.chords.C.timeTotal]"), [3, 2, 0])
    pg = nova()
    confere("todas as missões abrem", pg.evaluate('''async()=>{const bs=[...document.querySelectorAll("#aba-modulos .item button")];for(const x of bs){x.click();await zz(5)}stopLesson();return bs.length}'''), 30)
    confere("todas as músicas abrem", pg.evaluate('''async()=>{let n=0;for(const x of document.querySelectorAll(".musica-item")){x.click();document.querySelector("#menuTrain").click();n++}stopLesson();return n}'''), 50)
    confere("ouvir pelo piano usa a posição do desenho", pg.evaluate('''async()=>{const o=new Set();playChord=m=>m.forEach(x=>o.add(x));beginTraining("musica","x",buildChords(["Am"]));playSong();await zz(400);stopLesson();return [...o].sort()}'''), [57, 69, 72, 76])
    # Voz do professor, com gravações de mentira (1 segundo de silêncio)
    import base64, io, json, re, wave
    buf = io.BytesIO(); w = wave.open(buf, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0"*24000); w.close()
    falas = json.loads(re.search(r"/\*FALAS_INICIO\*/(.*?)/\*FALAS_FIM\*/", (RAIZ/"index.html").read_text("utf-8"), re.S).group(1))
    acordes = falas.pop("_acordes"); textos = [t.replace("{acorde}", a) for l in falas.values() for t in l for a in (acordes.values() if "{acorde}" in t else [""])]
    confere("falas sem travessão e sem repetição", [any(c in t for t in textos for c in "\u2013\u2014"), len(textos) == len(set(textos))], [False, True])
    def com_voz(gravadas, vivo):
        c = b.new_context(viewport={"width":1440,"height":900}, service_workers="block"); vivos = []
        c.add_init_script(MIDI.replace('"off"', '"on"') + """window.sons=[];window.ativos=0;window.maxAtivos=0;window.robo=0;if(window.speechSynthesis)speechSynthesis.speak=()=>robo++;
          window.Audio=class{constructor(u){this.u=u}play(){sons.push(document.querySelector("#professorSay").textContent);ativos++;maxAtivos=Math.max(maxAtivos,ativos);this.on=true;this.t=setTimeout(()=>{this.fim();this.onended&&this.onended()},300);return Promise.resolve()}fim(){if(this.on){this.on=false;ativos--}}pause(){clearTimeout(this.t);this.fim()}};""")
        def rota(r):
            u = r.request.url
            if u.endswith("/voz/indice.json"): r.fulfill(json={t: "teste.wav" for t in textos} if gravadas else {})
            elif u.endswith("/voz/teste.wav"): r.fulfill(body=buf.getvalue(), content_type="audio/wav")
            elif "voz-professor" in u:
                vivos.append(u); r.fulfill(json={"audio": base64.b64encode(b"\0\0"*2400).decode()}, headers={"access-control-allow-origin":"*"}) if vivo else r.abort()
            elif "127.0.0.1" in u: r.continue_()
            else: r.abort()
        c.route("**/*", rota); pg = c.new_page(); pg.on("pageerror", lambda e: (falhas.append("erro JS"), print("ERRO JS", e)))
        pg.goto(URL); pg.evaluate("connect()"); pg.wait_for_timeout(500); return pg, vivos
    AULA = """async()=>{playChord=()=>{};startGuidedLesson();while(!document.querySelector("#feedback").textContent.startsWith("Contagem do professor: 4"))await zz(20);await zz(650);
      const antes=sons.length;for(let k=0;k<4;k++){ch(targetMidis(chords[step]));if(k<3)await zz(2600)}const durante=sons.length-antes;await zz(3200);return [antes,durante,sons.length-antes,FALAS.voltaBoa.includes(sons.at(-1)),maxAtivos,robo]}"""
    pg, vivos = com_voz(True, False)
    confere("aula: 2 falas antes, silêncio tocando, 1 comentário no fim, uma voz por vez, sem robô", pg.evaluate(AULA), [2, 0, 1, True, 1, 0])
    confere("com gravações, nenhuma chamada paga", len(vivos), 0)
    confere("erro no F vira um único ajuste sobre o F", pg.evaluate("""async()=>{beginTraining("musica","x",buildChords(["C","F"]));window.guidedLesson=true;sons.length=0;ch([60,64,67]);await zz(500);ch([66]);ch([65,69,72]);await zz(3000);return sons}"""), ["Volta completa. O ponto de atenção foi o Fá maior. Encoste os dedos nas teclas antes de apertar."])
    confere("tocar interrompe a fala", pg.evaluate("""async()=>{studentTurn();professorSay(phrase(FALAS.suaVez));await zz(100);const a=ativos;on(60);const b=ativos;off(60);return [a,b]}"""), [1, 0])
    confere("quem emenda a volta seguinte não é interrompido", pg.evaluate("""async()=>{beginTraining("musica","x",buildChords(["C","F"]));window.guidedLesson=true;sons.length=0;for(let k=0;k<6;k++){ch(targetMidis(chords[step]));await zz(1800)}const n=sons.length;return n}"""), 0)
    pg, vivos = com_voz(False, True)
    confere("sem gravação, usa a voz de IA ao vivo", [pg.evaluate("""async()=>{await professorSay("Teste.");return [sons.length,robo]}"""), len(vivos)], [[1, 0], 1])
    pg, vivos = com_voz(False, False)
    confere("sem IA, mostra só o texto e a aula segue", pg.evaluate("""async()=>{let a=0;playChord=()=>a++;startGuidedLesson();await zz(5500);return [sons.length,robo,a>0,FALAS.abertura.includes(document.querySelector("#professorSay").textContent)]}"""), [0, 0, True, True])
    if len(sys.argv) > 1:
        pg = nova(); pg.evaluate('()=>{const ex=exercises[2];beginTraining("exercicio",ex.title,exerciseChords(ex));step=4;renderSeq();renderNow()}'); pg.screenshot(path=sys.argv[1], full_page=True)
    b.close()
print("\nTudo certo." if not falhas else f"\n{len(falhas)} falha(s)."); sys.exit(bool(falhas))
