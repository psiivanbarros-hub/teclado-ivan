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
if(!localStorage.tecladoIvanSegurar)localStorage.tecladoIvanSegurar="off";
if(!localStorage.tecladoIvanUltimo){localStorage.tecladoIvanUltimo="missao";localStorage.tecladoIvanMissao="Missão 1, os 4 acordes";}
navigator.requestMIDIAccess=async()=>({inputs:new Map([[1,inp]]),outputs:new Map()});
window.inp=inp;window.on=n=>onv(n,70);window.onv=(n,v)=>inp.onmidimessage({data:[0x90,n,v],timeStamp:performance.now()});window.onAt=(n,ts)=>inp.onmidimessage({data:[0x90,n,70],timeStamp:ts});window.off=n=>inp.onmidimessage({data:[0x80,n,0],timeStamp:performance.now()});
window.ch=a=>{a.forEach(on);a.forEach(off)};window.comecaAula=async()=>{professorSay=async()=>{};startGuidedLesson();while(!document.querySelector("#feedback").textContent.startsWith("Contagem do professor: 1"))await zz(5)};window.zz=ms=>new Promise(r=>setTimeout(r,ms));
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
        pg.goto(URL); pg.evaluate("connect();beatMs=()=>650"); pg.wait_for_timeout(150); return pg

    pg = nova()
    for i in range(4):
        r = pg.evaluate('''i=>{const ex=exercises[i];beginTraining("exercicio",ex.title,exerciseChords(ex));return ex.notes.map(([n,f],k)=>{step=k;renderSeq();renderNow();
          const t=[...document.querySelectorAll(".target-key")];const verdes=(handNow=handGoal,drawHand(handNow),[1,2,3,4,5].filter(d=>document.querySelector("#unha"+d).classList.contains("on")));
          return t.length===1&&+t[0].dataset.midi===60+n&&t[0].dataset.finger===String(f)&&document.querySelector("#nomes .alvo").textContent===names[n%12]&&verdes.join()===String(f)&&document.querySelector("#handList").innerText.includes("Dedo "+f+",")})}''', i)
        confere(f"exercício {i+1}: tecla, dedo e mão iguais em todas as notas", all(r), True)
    confere("orientação do exercício cita o dedo certo", pg.evaluate('''()=>{const ex=exercises[1];beginTraining("exercicio",ex.title,exerciseChords(ex));return document.querySelector("#feedback").textContent.includes("o dedo 2 da mão direita")}'''), True)
    confere("acorde D mostra o dedo 3 na tecla preta", pg.evaluate('''()=>{beginTraining("musica","x",buildChords(["D"]));return [...document.querySelectorAll(".target-key")].map(e=>e.dataset.midi+":"+e.dataset.finger)}'''), ["62:1","66:3","69:5"])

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
    confere("no exemplo, as teclas do desenho descem e soltam", pg.evaluate('''async()=>{const v=()=>[...document.querySelectorAll(".pressed-right")].map(k=>k.dataset.midi).join();runDemo();await zz(300);const a=v();stopLesson();studentTurn();return [a,v()]}'''), ["60,64,67",""])
    confere("uma só demonstração por vez", pg.evaluate('''async()=>{let n=0;playChord=()=>n++;runDemo();await zz(900);runDemo();await zz(3000);return n}'''), 3)
    confere("nota errada durante o exemplo não pontua, e o primeiro acorde passa a vez", pg.evaluate('''()=>{runDemo();ch([61]);const a=[midiHits,midiWrong,teaching];ch([60,64,67]);return [a,midiHits,midiWrong,teaching]}'''), [[0, 0, True], 1, 0, False])

    pg = nova()
    confere("música não conclui missão", pg.evaluate('''async()=>{beginTraining("musica","Porque Ele Vive",buildChords(["C","F","G"]));for(let k=0;k<6;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);return [localStorage.tecladoIvanMissoesFeitas||null,document.body.dataset.estado,rounds]}'''), [None, "fim", 2])
    confere("missão conclui com 2 voltas", pg.evaluate('''async()=>{beginTraining("missao","Missão 1, os 4 acordes",buildChords(["C","Am","F","G"]));for(let k=0;k<8;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);return [localStorage.tecladoIvanMissoesFeitas,document.body.dataset.estado]}'''), ["[0]", "concluida"])

    pg = nova()
    pg.evaluate('document.querySelector("#missionSelect").value=7;document.querySelector("#missionStart").click()'); pg.reload(); pg.wait_for_timeout(200)
    confere("recarregar mantém a missão", pg.evaluate('[document.querySelector("#trainTitle").textContent,currentMissionIdx,chords.map(c=>c.name).join()]'), ["Missão 8, tom de Sol", 7, "G,C,D,Em"])

    pg = nova()
    r = pg.evaluate('''async()=>{await comecaAula();await zz(650*4+400);const antes=midiHits;ch([60,64,67]);return [antes,midiHits,profile.chords.C.timeTotal]}''')
    confere("hesitação não inclui a aula", [r[0], r[1], r[2] < 1500], [0, 1, True])
    pg = nova()
    r = pg.evaluate('''async()=>{await comecaAula();await zz(650*4-80);ch([60,64,67]);await zz(300);return [midiHits,midiWrong,chords[step].name]}''')
    confere("entrar no tempo 1, levemente adiantado, conta", r, [1, 0, "Am"])
    pg = nova('if(!localStorage.tecladoIvanPerfil)localStorage.tecladoIvanPerfil=JSON.stringify({chords:{C:{hits:3,wrong:2,timeTotal:50000}}});')
    confere("médias antigas recomeçam e acertos ficam", pg.evaluate("[profile.chords.C.hits,profile.chords.C.wrong,profile.chords.C.timeTotal]"), [3, 2, 0])
    pg = nova()
    confere("todas as missões abrem", pg.evaluate('''async()=>{const bs=[...document.querySelectorAll("#aba-modulos .item button")];for(const x of bs){x.click();await zz(5)}stopLesson();return bs.length}'''), 30)
    confere("missão 3 abre com as duas mãos e a 1 com a direita", pg.evaluate("()=>{openMission(2);const a=[training.mao,chords[0].midis.join()];openMission(0);return [...a,training.mao]}"), ["J","48,60,64,67","D"])
    confere("todas as músicas abrem", pg.evaluate('''async()=>{let n=0;for(const x of document.querySelectorAll(".musica-item")){x.click();document.querySelector("#menuTrain").click();n++}stopLesson();return n}'''), 70)
    confere("ouvir pelo piano usa a posição do desenho", pg.evaluate('''async()=>{const o=new Set();playChord=m=>m.forEach(x=>o.add(x));beginTraining("musica","x",buildChords(["Am"]));playSong();await zz(400);stopLesson();return [...o].sort()}'''), [57, 69, 72, 76])
    # Primeiras músicas: notas e tempos iguais às fontes, tocadas do começo ao fim sem erro
    fontes = {l.split("|")[0].strip(): l.split("|")[1].split() for l in (RAIZ/"tests/fontes_melodias.md").read_text("utf-8").splitlines() if l.count("|") == 1}
    pg = nova()
    obtido = pg.evaluate("""()=>Object.fromEntries(TRILHA.filter(t=>t.notas).map(t=>[t.titulo,melody(t).map(c=>"C.D.EF.G.A.B"[c.midis[0]%12]+(c.midis[0]>71?"'":"")+c.beats+(c.rest?"+"+c.rest:""))]))""")
    confere("melodias iguais às fontes, nota por nota", obtido, fontes)
    confere("são 17 melodias e 3 lições de acordes", pg.evaluate("[TRILHA.filter(t=>t.notas).length,TRILHA.length,new Set(TRILHA.map(t=>t.id)).size]"), [17, 20, 20])
    confere("frases fecham compassos inteiros", pg.evaluate("TRILHA.filter(t=>t.notas).every(t=>{const s=melody(t).reduce((a,c)=>a+c.beats+c.rest,0),k=t.compasso||4;return s%k===0||(s-(t.antes||0))%k===0})"), True)
    confere("tecla e dedo certos em todas as notas das melodias", pg.evaluate("""()=>TRILHA.filter(t=>t.notas&&!t.baixo).every(t=>{beginTraining("x","x",melody(t));return chords.every((c,k)=>{step=k;renderSeq();const a=[...document.querySelectorAll(".target-key")];const ok=a.length===1&&+a[0].dataset.midi===c.midis[0]&&+a[0].dataset.finger===c.finger;const [mao]=handTarget();return ok&&Math.abs(mao.x[c.finger-1]-keyX(c.midis[0]))<.01&&(c.finger===5||Math.abs(mao.x[0]-keyX(60))<.01)})})"""), True)
    TOCA = """const tocaTudo=async()=>{for(const c of chords.slice()){c.midis.forEach(on);c.midis.forEach(off);await zz(3)}await zz(60)};const tela=()=>[midiWrong,document.body.dataset.estado,document.querySelector("#mainBtn").textContent];"""
    pg = nova()
    confere("todas as melodias: direita, esquerda e juntas concluem em sequência", pg.evaluate("""async()=>{"""+TOCA+"""const ruins=[];
      for(let i=0;i<17;i++){ midiHits=0; openStep(i); for(const [m,b] of [["D","Agora a mão esquerda"],["E","Agora as duas mãos"],["J","Próxima lição"]]){ if(training.mao!==m||training.idx!==i) ruins.push([i,m,"abriu errado"]); const antes=midiHits; await tocaTudo(); const r=tela(); if(midiHits-antes!==chords.length||r.join()!==[0,"concluida",b].join()) ruins.push([i,m,...r]); document.querySelector("#mainBtn").click(); } if(training.idx!==i+1||training.mao!=="D") ruins.push([i,"não avançou"]); }
      return [ruins,Object.keys(profile.licoes).length,[...new Set(Object.values(profile.licoes))]]}"""), [[], 17, ["DEJ"]])
    confere("tecla, dedo e mão certos em cada nota da esquerda e das duas", pg.evaluate("""()=>{const ruins=[];TRILHA.filter(t=>t.notas&&!t.baixo).forEach((t,i)=>{for(const m of ["E","J"]){openStep(i,m);const base=melody(t);chords.forEach((c,k)=>{step=k;renderSeq();const e=[...document.querySelectorAll(".target-key")].map(x=>x.dataset.midi+":"+x.dataset.finger).join(),n=base[k].midis[0],f=base[k].finger,certo=(m==="E"?[[n-12,6-f]]:[[n-12,6-f],[n,f]]).map(x=>x.join(":")).join();
      const h=handTarget(),mao=h.every(x=>Math.abs(x.x[x.on[0]-1]-keyX(x.lado==="E"?n-12:n))<.01&&Math.abs(x.base-keyX(x.lado==="E"?55:60))<.01);if(e!==certo||!mao)ruins.push([t.id,m,k,e,certo])})}});return ruins.slice(0,3)}"""), [])
    confere("acordes na esquerda e nas duas mãos", pg.evaluate("""()=>{const v=m=>{beginTraining("musica","x",buildChords(["C","Am","F","G","D"]),{mao:m});return chords.map((c,k)=>{step=k;renderSeq();return [...document.querySelectorAll(".target-key")].map(e=>e.dataset.midi+":"+e.dataset.finger).join(" ")})};return [v("E"),v("J")]}"""),
      [["48:5 52:3 55:1","57:5 60:3 64:1","53:5 57:3 60:1","55:5 59:3 62:1","50:5 54:3 57:1"],["48:5 60:1 64:3 67:5","57:5 69:1 72:3 76:5","53:5 65:1 69:3 72:5","55:5 67:1 71:3 74:5","50:5 62:1 66:3 69:5"]])
    confere("esquerda na região errada avisa e não conta erro", pg.evaluate("""()=>{const v=(list,ns)=>{beginTraining("musica","x",list,{mao:"E"});midiHits=midiWrong=0;ns.forEach(on);const l=document.querySelector("#linha").textContent;ns.forEach(off);return [midiHits,midiWrong,l.includes("uma oitava abaixo")]};return [v(melody(TRILHA[0]),[64]),v(buildChords(["C"]),[60,64,67]),v(buildChords(["C"]),[48,52,55])]}"""), [[0, 0, True], [0, 0, True], [1, 0, False]])
    confere("nas duas mãos, uma sozinha não passa e o app diz qual faltou", pg.evaluate("""()=>{openStep(0,"J");midiHits=midiWrong=0;const l=()=>document.querySelector("#linha").textContent;on(64);off(64);const a=[midiHits,l()];on(52);off(52);const b=[midiHits,l()];on(52);on(64);off(52);off(64);return [a,b,midiHits,midiWrong]}"""),
      [[0, "Faltou a mão esquerda, dedo 3 no Mi. As duas descem juntas."], [0, "Faltou a mão direita, dedo 3 no Mi. As duas descem juntas."], 1, 0])
    confere("pular leva à próxima lição e a escolha da mão só aparece antes da aula", pg.evaluate("""async()=>{"""+TOCA+"""const ve=q=>getComputedStyle(document.querySelector(q)).display!=="none";openStep(1);const a=[ve("#maos"),ve("#pular")];setState("aula");a.push(ve("#maos"));await tocaTudo();a.push(ve("#pular"));document.querySelector("#pular").click();a.push(training.idx,training.mao);document.querySelector('#maos [data-mao="E"]').click();a.push(training.idx,training.mao,chords[0].midis[0]);return a}"""), [True, False, False, True, 2, "D", 2, "E", 52])
    confere("contagem segue o compasso da música", pg.evaluate("""()=>{openStep(10);setCount(3);const a=document.querySelectorAll("#linha b").length;openStep(0);setCount(3);return [a,document.querySelectorAll("#linha b").length]}"""), [3, 4])
    # Frase difícil
    ERRA = """const erraNa=async(linha)=>{let e=0;for(const c of chords.slice()){if((c.line||0)===linha&&e<2){on(70);off(70);e++}c.midis.forEach(on);c.midis.forEach(off);await zz(3)}await zz(60)};const bt=()=>[document.querySelector("#mainBtn").textContent,getComputedStyle(document.querySelector("#pular")).display==="none"?"":document.querySelector("#pular").textContent];const segue=()=>document.querySelector("#mainBtn").click();"""
    pg = nova()
    confere("dois erros na frase 2 oferecem só ela, mais devagar", pg.evaluate("""async()=>{"""+TOCA+ERRA+"""openStep(3);await erraNa(1);const a=bt(),h=document.querySelector("#historia").textContent.includes("A frase 2 pediu mais atenção");segue();return [a,h,training.kind,document.querySelector("#trainTitle").textContent,chords.map(c=>c.name).join(" "),document.querySelector("#bpmMark").textContent,document.body.dataset.estado]}"""),
      [["Repetir só a frase 2", "Seguir para a mão esquerda"], True, "trecho", "Ode à Alegria, frase 2", "Dó Dó Ré Mi Mi Ré Ré", "58", "pronto"])
    confere("duas voltas limpas firmam a frase e voltam para a música inteira", pg.evaluate("""async()=>{"""+TOCA+ERRA+"""await tocaTudo();const a=[document.body.dataset.estado,document.querySelector("#missionProgress").textContent];await tocaTudo();const b=[document.body.dataset.estado,...bt()],r=profile.revisar;segue();return [a,b,r.length,r[0].firmes,training.kind,training.idx,training.mao,document.querySelector("#bpmMark").textContent]}"""),
      [["fim", "Voltas limpas: 1 de 2"], ["concluida", "Tocar a música inteira", "Seguir para a mão esquerda"], 1, 1, "passo", 3, "D", "72"])
    confere("quatro voltas com erro encerram sem insistir", pg.evaluate("""async()=>{"""+TOCA+ERRA+"""openSpot({id:"ode",mao:"D",linha:1});const v=[];for(let k=0;k<4;k++){await erraNa(0);v.push(document.body.dataset.estado)}return [v,profile.revisar[0].firmes]}"""), [["fim", "fim", "fim", "concluida"], 0])
    confere("um erro só não pede treino", pg.evaluate("""async()=>{"""+TOCA+ERRA+"""openStep(0);on(70);off(70);await tocaTudo();return bt()}"""), ["Agora a mão esquerda", "Pular para a próxima lição"])
    confere("nos acordes, treina só a troca difícil", pg.evaluate("""async()=>{"""+ERRA+"""openMission(0);for(let k=0;k<8;k++){if(step===2){on(66);off(66)}ch(targetMidis(chords[step]));await zz(350)}await zz(1100);const a=bt();segue();const b=[training.title,chords.map(c=>c.name).join()];for(let k=0;k<4;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);const c=bt();segue();return [a,b,c,training.kind,currentMissionIdx]}"""),
      [["Treinar só esta troca", "Seguir para a próxima lição"], ["De Am para F", "Am,F"], ["Tocar a missão inteira", "Seguir para a próxima lição"], "missao", 0])
    # Revisão do dia
    pg = nova("if(!localStorage.tecladoIvanPerfil){localStorage.tecladoIvanPerfil=JSON.stringify({chords:{},wrongNotes:{},velocities:[],licoes:{ode:'D'},revisar:[{id:'ode',mao:'D',linha:1,dia:'2026-01-01',firmes:1},{id:'acordes',mao:'D',troca:['C','F'],dia:'2026-01-02',firmes:0}]});localStorage.tecladoIvanUltimo='passo';localStorage.tecladoIvanLicao='ode D'}")
    confere("dia novo abre com a revisão", pg.evaluate("""()=>{"""+ERRA+"""return [document.querySelector("#trainTitle").textContent,training.kind,training.item.linha,bt()]}"""), ["Revisão do dia", "trecho", 1, ["Começar a aula", "Ir direto para a lição"]])
    confere("revisão passa pelos pedaços, tira o que firmou em dois dias e abre a lição", pg.evaluate("""async()=>{"""+TOCA+ERRA+"""await tocaTudo();await tocaTudo();const a=[bt()[0],profile.revisar.length];segue();const b=training.title;for(let k=0;k<4;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);const c=bt()[0];segue();return [a,b,c,training.kind,TRILHA[training.idx].id,training.mao]}"""),
      [["Continuar a revisão", 1], "De C para F", "Ir para a lição de hoje", "passo", "ode", "E"])
    pg.reload(); pg.wait_for_timeout(200)
    confere("revisão não volta no mesmo dia", pg.evaluate("training.kind"), "passo")
    # Tocar sem parar
    F = "localStorage.tecladoIvanSemParar='on';localStorage.tecladoIvanSegurar='on';localStorage.tecladoIvanUltimo='passo';"
    SOLTA = """const corre=async(i,mao,pula,atraso)=>{beatMs=()=>500;openStep(i,mao);professorSay=async()=>{};sayWhenQuiet=()=>{};runDemo=(d)=>d();startGuidedLesson();while(!flow)await zz(4);const t0=flow.next,cs=[];for(let k=0;k<(training.goal||1);k++)cs.push(...chords);let t=0;const ant=[];
      for(const [k,c] of cs.entries()){const n=c.midis||targetMidis(c),d=stepBeats(c)*500;if(!pula.includes(k)){const at=t0+t+atraso(k);await zz(Math.max(0,at-performance.now()));n.forEach(on);setTimeout(()=>n.forEach(off),d*.35)}t+=d}await zz(Math.max(0,t0+t+250-performance.now()));return cs.length};"""
    for i, mao, nome in ((13, "D", "Ode original"), (12, "J", "Jingle Bells com as duas mãos"), (19, "J", "acordes com as duas mãos")):
        pg = nova(F)
        r = pg.evaluate("async([i,m])=>{"+SOLTA+"const n=await corre(i,m,[],k=>[-60,40,90][k%3]);return [document.querySelector('#historia').textContent.includes('com '+n+' de '+n),midiWrong,document.body.dataset.estado,doneHands(TRILHA[i])]}", [i, mao])
        confere(f"sem parar: {nome}, um pouco adiantado ou atrasado, conta tudo", r, [True, 0, "concluida", [mao]])
    pg = nova(F)
    confere("sem parar: nota perdida não trava, fica marcada e vira frase difícil", pg.evaluate("async()=>{"+SOLTA+ERRA+"await corre(3,'D',[8,10],()=>0);return [document.querySelector('#historia').textContent.includes('com 28 de 30'),bt()[0],document.querySelectorAll('.nota.faltou').length]}"), [True, "Repetir só a frase 2", 2])
    confere("sem parar: nota errada conta e a música segue", pg.evaluate("async()=>{midiWrong=0;openStep(0);runDemo=d=>d();professorSay=async()=>{};startGuidedLesson();while(!flow||flow.k<1)await zz(4);on(70);off(70);const a=[midiWrong,step];await zz(700);const b=step;pauseLesson();return [a,b>a[1],flow]}"), [[1, 1], True, None])
    confere("sem parar: tocar solto antes da aula ainda espera por você", pg.evaluate("()=>{openStep(0);on(64);return [flow,!!press]}"), [None, True])
    # Missões
    MIS = """const tocaMissao=async()=>{let n=0;while(document.body.dataset.estado!=="concluida"&&n++<200){if(teaching){await zz(5);continue}const c=chords[step],m=c.livre?[c.hands.at(-1).midis[n%5]]:targetMidis(c);m.forEach(x=>onv(x,c.forca==="leve"?40:80));m.forEach(off);if(step===0)while(viewHold!==null)await zz(20);else await zz(!chords[0].finger&&!chords[0].bloco?330:3)}};"""
    pg = nova(); pg.evaluate("beatMs=()=>20")
    confere("as 30 missões vão do começo ao fim sem erro", pg.evaluate("""async()=>{"""+MIS+"""const ruins=[];playChord=()=>{};for(let i=0;i<30;i++){midiWrong=0;openMission(i);const semOuvido=training.ouvido;setState("aula");studentTurn();if(training.eco)earTurn(0);await tocaMissao();if(document.body.dataset.estado!=="concluida"||midiWrong)ruins.push([i+1,document.body.dataset.estado,midiWrong,step])}return ruins}"""), [])
    confere("dedos, ordem e distância entre as mãos em todas as missões", pg.evaluate("""()=>{const ruins=[];for(let i=0;i<30;i++){openMission(i);chords.forEach((c,k)=>{step=k;renderSeq();const hs=allHands(c),x=handTarget();
      hs.forEach(h=>{const s=h.lado==="E"?-1:1;if(h.segue||c.livre)return;if(new Set(h.dedos).size!==h.dedos.length||h.dedos.length!==h.midis.length)ruins.push([i+1,k,"dedos"]);for(let j=1;j<h.dedos.length;j++)if(h.midis[j]<=h.midis[j-1]||(h.dedos[j]-h.dedos[j-1])*s<=0)ruins.push([i+1,k,"ordem"]);if(h.dedos.length>1&&h.midis.at(-1)-h.midis[0]>12)ruins.push([i+1,k,"abertura"]);if(h.midis.some(m=>m<view.lo||m>view.hi))ruins.push([i+1,k,"fora da tela"])});
      if(x.length===2&&x[0].x[0]>=x[1].x[0]-W*.5)ruins.push([i+1,k,"mãos se cobrem",c.name])})}return ruins.slice(0,6)}"""), [])
    confere("notas de cada acorde batem com a fórmula", pg.evaluate("""()=>{const F={"":[0,4,7],m:[0,3,7],"7M":[0,4,7,11],m7:[0,3,7,10],"7":[0,4,7,10],sus:[0,5,7],"9":[0,2,4,7]},R={C:0,D:2,E:4,F:5,G:7,A:9,B:11,Bb:10};const quer=n=>{const [,r,q]=n.split("/")[0].match(/^([A-G]b?)(.*)$/);return F[q].map(x=>(R[r]+x)%12).sort().join()};
      const ruins=Object.entries(chordMap).filter(([n,p])=>[...p].sort().join()!==quer(n)).map(x=>x[0]);[PERTO,COMSETIMA].forEach(T=>Object.entries(T).forEach(([n,t])=>{if([...new Set(teclas(t).map(x=>x[0]%12))].sort().join()!==quer(n))ruins.push(n)}));
      [...Object.entries(FUNDO),...Object.entries(FUNDAMENTAL)].forEach(([n,m])=>{if(m%12!==R[n.match(/^[A-G]b?/)[0]])ruins.push("baixo "+n)});return ruins}"""), [])
    confere("inversões não aceitam a posição antiga, e isso não conta erro", pg.evaluate("""()=>{openMission(12);step=1;renderSeq();midiHits=midiWrong=0;[69,72,76].forEach(n=>on(n));const l=document.querySelector("#linha").textContent;[69,72,76].forEach(off);const a=[midiHits,midiWrong,l.includes("outra altura")];[60,64,69].forEach(n=>on(n));[60,64,69].forEach(off);return [a,midiHits]}"""), [[0, 0, True], 1])
    confere("cifra sem desenho: a ajuda só volta depois de três erros", pg.evaluate("""()=>{openMission(10);const v=()=>document.querySelectorAll(".target-key").length;const a=v();for(let k=0;k<3;k++){on(61);off(61)}return [a,v(),document.querySelector(".segredo .nt")!==null]}"""), [0, 3, True])
    confere("memória: a cifra some só depois da primeira volta", pg.evaluate("""async()=>{openMission(21);const v=()=>[...document.querySelectorAll("[data-nome]")].map(e=>e.textContent).join(" ");const a=v();for(let k=0;k<4;k++){ch(targetMidis(chords[step]));await zz(330)}await zz(1100);on(48);const b=v();off(48);return [a,b]}"""), ["C Am F G", "? ? ? ?"])
    confere("ouvido: o professor toca, o nome fica escondido e o acerto revela", pg.evaluate("""async()=>{const o=[];playChord=m=>o.push(m.join());openMission(19);professorSay=async()=>{};startGuidedLesson();await zz(500);const v=()=>[...document.querySelectorAll("[data-nome]")].map(e=>e.textContent).slice(0,3).join(" ");const a=[o[0],v()];ch([60,64,67]);await zz(2000);const b=[o[1],v()];ch([65,69,72]);await zz(1200);return [a,b,v()]}"""), [["60,64,67", "C ? ?"], ["65,69,72", "C ? ?"], "C F ?"])
    confere("força: leve e forte iguais recebem orientação", pg.evaluate("""async()=>{"""+MIS.replace("?40:80","?80:80")+"""openMission(8);await tocaMissao();const a=document.querySelector("#historia").textContent.includes("quase iguais");return a}"""), True)
    confere("improviso aceita qualquer nota da escala e recusa as outras", pg.evaluate("""()=>{openMission(25);step=1;renderSeq();studentTurn();step=1;renderSeq();midiHits=midiWrong=0;on(69);off(69);on(62);off(62);on(66);off(66);return [midiHits,midiWrong]}"""), [2, 1])
    confere("partitura: cada nota na linha ou espaço certo", pg.evaluate("""()=>{openMission(27);const y={60:110,62:103,64:96,65:89,67:82};return chords.every((c,k)=>{const h=c.hands.find(x=>x.lado==="D"&&!x.segue);return +document.querySelectorAll(".partitura .nota")[k].querySelector(".fig text").getAttribute("y")===y[h.midis[0]]})}"""), True)
    confere("partitura: uma barra de compasso a cada 4 tempos", pg.evaluate("""()=>{openMission(27);return [document.querySelectorAll(".partitura .barra").length+document.querySelectorAll(".partitura .pausa line").length]}"""), [15])
    confere("frase difícil de uma missão volta só com aquele pedaço", pg.evaluate("""()=>{openSpot({id:"m14",mao:"D",linha:1});return [training.title,chords.length,training.exato,targetMidis(chords[0]).join()]}"""), ["Dedilhado simples, frase 2", 8, True, "41,60"])
    for i, nome in ((8, "acompanhamento"), (9, "melodia com baixo"), (14, "dedilhado"), (18, "fundamental e quinta"), (23, "baixo que desce")):
        pg = nova("localStorage.tecladoIvanSegurar='on';")
        confere(f"no tempo, cada mão segurando até tocar de novo: {nome}", pg.evaluate("""async i=>{beatMs=()=>500;openMission(i);training.goal=1;setState("aula");studentTurn();const cs=chords.slice(),solta={E:[],D:[]};let t=performance.now()+50;
          for(const [k,c] of cs.entries()){await zz(Math.max(0,t-performance.now()));for(const h of handsOf(c)){solta[h.lado].forEach(off);h.midis.forEach(n=>on(n));solta[h.lado]=h.midis}const d=stepBeats(c)*500;const prox=cs[k+1];if(prox)for(const h of handsOf(prox)){const m=solta[h.lado].slice();setTimeout(()=>{m.forEach(off)},d-60);solta[h.lado]=[]}t+=d}await zz(2700);return [midiHits===cs.length,midiWrong,document.body.dataset.estado]}""", i), [True, 0, "concluida"])
    for w, h in ((1280, 680), (1440, 820), (1920, 1000)):
        c = b.new_context(viewport={"width":w,"height":h}, service_workers="block"); c.add_init_script(MIDI)
        c.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort()); g = c.new_page(); g.goto(URL); g.wait_for_timeout(200)
        confere(f"30 missões cabem em {w} por {h}", g.evaluate("""()=>[...Array(30).keys()].flatMap(i=>{openMission(i);return ["pronto","aula"].filter(e=>{setState(e);setLine("A nota é essa, mas em outra altura. Siga a tecla verde.","hint");const f=document.querySelector(".folha");return document.documentElement.scrollHeight>innerHeight||f.scrollHeight>f.clientHeight+1}).map(e=>[i+1,e])})"""), [])
    pg = nova("if(!localStorage.tecladoIvanPerfil){localStorage.tecladoIvanPerfil=JSON.stringify({chords:{},wrongNotes:{},velocities:[],passos:[0,2,5]});localStorage.tecladoIvanUltimo='passo'}")
    confere("lições feitas antes continuam marcadas", pg.evaluate("[profile.licoes,profile.passos||null]"), [{"clair":"D","santos":"D","dois":"D"}, None])
    pg.evaluate("openStep(3,'E')"); pg.reload(); pg.wait_for_timeout(200)
    confere("reabrir volta para a mesma lição e a mesma mão", pg.evaluate("[TRILHA[training.idx].id,training.mao]"), ["ode", "E"])
    pg = nova("localStorage.tecladoIvanUltimo='passo';")
    confere("quem chega começa pela lição 1", pg.evaluate('document.querySelector("#trainTitle").textContent'), "Maria Tinha um Carneirinho")
    confere("espaço começa e para", pg.evaluate("""async()=>{const k=()=>dispatchEvent(new KeyboardEvent("keydown",{code:"Space",key:" "}));k();await zz(50);const a=document.body.dataset.estado;k();return [a,document.body.dataset.estado,teaching]}"""), ["aula", "pronto", False])
    confere("Ré no Fá maior orienta sem parar", pg.evaluate("""()=>{openStep(19);step=2;renderSeq();on(65);on(69);on(74);return document.querySelector("#linha").textContent}"""), "Ré não entra no Fá maior. Procure Dó com o dedo 5.")
    confere("volta mostrada depois da primeira e na segunda", pg.evaluate("""async()=>{openStep(19);const toca=async n=>{for(let k=0;k<n;k++){ch(targetMidis(chords[step]));await zz(350)}await zz(1100);return document.querySelector("#missionProgress").textContent};const a=await toca(4);const b=await toca(1);return [a,b]}"""), ["Volta 1 de 2", "Volta 2 de 2"])
    for w, h in ((1280, 680), (1440, 820), (1728, 1000), (1920, 1000)):
        c = b.new_context(viewport={"width":w,"height":h}, service_workers="block"); c.add_init_script(MIDI)
        c.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort()); g = c.new_page(); g.goto(URL); g.wait_for_timeout(200)
        confere(f"aula cabe em {w} por {h}, sem rolar", g.evaluate("""()=>[[0,"D"],[8,"E"],[12,"J"],[15,"J"],[16,"D"],[16,"E"],[16,"J"],[19,"D"],[19,"J"]].every(([i,m])=>{openStep(i,m);return ["pronto","aula"].every(e=>{setState(e);setLine("Volta completa. O ponto de atenção foi o Fá maior. Encoste os dedos nas teclas antes de apertar.","prof");const f=document.querySelector(".folha");return document.documentElement.scrollHeight<=innerHeight&&f.scrollHeight<=f.clientHeight+1})})"""), True)
    # O relógio da barra
    TT = "localStorage.tecladoIvanSegurar='on';localStorage.tecladoIvanUltimo='passo';"
    CHEIO = """const cheio=i=>[...document.querySelectorAll("#seq [data-p]")[i].querySelectorAll("i")].map(m=>+m.style.getPropertyValue("--cheio"));"""
    pg = nova(TT)
    r = pg.evaluate("""async()=>{"""+CHEIO+"""const ruins=[];for(const bpm of [60,72,96])for(const [li,k] of [[13,13],[13,0],[13,12],[13,14],[0,24]]){beatMs=()=>60000/bpm;openStep(li);step=k;renderSeq();studentTurn();step=k;renderSeq();const c=chords[k],L=c.beats,b=beatMs(),n=c.midis[0];const t=performance.now();on(n);
      for(const f of [.1,.5,.9]){await zz(Math.max(0,t+f*L*b-performance.now()));await new Promise(requestAnimationFrame);const real=(performance.now()-t)/b,soma=cheio(k).reduce((a,v,j)=>a+v*Math.min(1,L-j),0);if(Math.abs(real-soma)*b>45||step!==k)ruins.push([bpm,L,f,Math.round((real-soma)*b),step])}
      while(step===k&&performance.now()-t<L*b+500)await zz(2);const fim=performance.now()-t-L*b;if(Math.abs(fim)>45)ruins.push([bpm,L,"fim",Math.round(fim)]);off(n)}return ruins}""")
    confere("a barra anda junto com o dedo e a nota só muda com ela cheia, em 3 andamentos", r, [])
    pg = nova(TT)
    confere("aperto durante a fala do professor começa na hora", pg.evaluate("""async()=>{professorSay=()=>new Promise(()=>{});startGuidedLesson();await zz(300);const t=performance.now();on(64);const d=press?performance.now()-t:9999;return [!!press,d<60,document.querySelector("#missionProgress").textContent]}"""), [True, True, "Frase 1 de 4"])
    pg = nova(TT)
    confere("o app mostra quando a vez é do professor", pg.evaluate("""async()=>{playChord=()=>{};professorSay=async()=>{};startGuidedLesson();await zz(200);return document.querySelector("#missionProgress").textContent}"""), "Professor tocando")
    pg = nova(TT)
    confere("tecla apertada no fim da contagem e segurada vale", pg.evaluate("""async()=>{professorSay=async()=>{};runDemo=d=>{studentTurn();d()};startGuidedLesson();while(!document.querySelector("#feedback").textContent.endsWith("professor: 4"))await zz(4);await zz(100);on(64);const a=!!press;await zz(900);off(64);return [a,step]}"""), [True, 1])
    pg = nova(TT)
    confere("notas iguais seguidas: avisa para soltar, e soltar e tocar resolve", pg.evaluate("""async()=>{openStep(0);step=4;studentTurn();step=4;renderSeq();on(64);await zz(1300);const a=[step,document.querySelector("#linha").textContent];off(64);await zz(30);on(64);const b=!!press;return [a,b]}"""), [[5, "Solte e toque Mi de novo."], True])
    pg = nova(TT)
    confere("atraso na entrega do toque é descontado da barra", pg.evaluate("""async()=>{openStep(0);const t=performance.now();while(performance.now()-t<200);onAt(64,t);return Math.round((performance.now()-press.at)/50)*50}"""), 200)
    pg = nova(TT)
    confere("conferir o tempo: mede quanto segurou e o atraso dos toques", pg.evaluate("""async()=>{clockOpen();on(60);await zz(1667);off(60);const a=document.querySelector("#clockResult").textContent;clockNext();const c=clock;while(!c.t0)await zz(5);const t0=c.t0;for(let k=0;k<8;k++){await zz(Math.max(0,t0+k*833.33+40-performance.now()));on(60);await zz(60);off(60)}await zz(1300);return [/^Você segurou 1,(6|7)/.test(a),a.includes("Está certo"),Math.abs(lag-40)<15,midiHits,diary.length>10]}"""), [True, True, True, 0, True])
    pg = nova(TT+"localStorage.tecladoIvanVoz='on';")
    confere("voz de IA demorada não prende a aula", pg.evaluate("""async()=>{liveVoiceBlob=()=>new Promise(()=>{});const t=performance.now();await professorSay(FALAS.abertura[0]);return performance.now()-t<5000}"""), True)
    # Versão 57: Noite Feliz, relógio único e erros corrigidos
    TT = "localStorage.tecladoIvanSegurar='on';localStorage.tecladoIvanUltimo='passo';"
    pg = nova(TT); N = "const N=TRILHA.findIndex(t=>t.id==='noite');"
    confere("Noite Feliz: dedos crescem com as teclas dentro de cada posição e a mão alcança", pg.evaluate("""()=>{"""+N+"""const ruins=[];["D","E","J"].forEach(m=>{openStep(N,m);chords.forEach((c,k)=>{step=k;renderSeq();const x=handTarget();allHands(c).filter(h=>!h.segue).forEach((h,j)=>{const g=x.find(z=>z.lado===h.lado);if(Math.abs(g.x[h.dedos[0]-1]-keyX(h.midis[0]))>.01)ruins.push([m,k,"dedo fora da tecla"]);if(h.midis[0]<view.lo||h.midis[0]>view.hi)ruins.push([m,k,"fora da tela"])});
      if(m==="D"&&k){const a=chords[k-1],d=c.midis[0]-a.midis[0],f=c.finger-a.finger;if(c.line===a.line&&k<39&&d*f<0)ruins.push([m,k,"cruza"]);if(d===0&&f&&c.line===a.line)ruins.push([m,k,"troca"])}
      if(m==="J"&&x[0].x[0]>=x[1].x[0]-W*.5)ruins.push([m,k,"mãos se cobrem"])})});return ruins}"""), [])
    confere("Noite Feliz: 24 compassos, um baixo no tempo 1 de cada um", pg.evaluate("""()=>{"""+N+"""openStep(N,"J");const t=chords.reduce((a,c)=>a+stepBeats(c),0),g=chords.filter(c=>handsOf(c).some(h=>h.lado==="E"));return [t,chords.length,g.length,g.every(c=>c.tempo===0),g.map(c=>c.cifra).join("")]}"""), [72, 46, 23, True, "CCCCGGCCFFCCFFCCGGCCCGC"])
    confere("Noite Feliz: Ré grave não vale no lugar do Ré agudo", pg.evaluate("""()=>{"""+N+"""openStep(N);step=8;renderSeq();midiHits=midiWrong=0;on(62);const a=[!!press,midiWrong,document.querySelector("#linha").textContent.includes("outra altura")];off(62);on(74);const b=!!press;off(74);return [a,b]}"""), [[False, 0, True], True])
    confere("Noite Feliz nas músicas: três tempos, acorde por compasso", pg.evaluate("""()=>{openSong("Noite Feliz",["C","F","G"]);const a=[training.compasso,chords.length,chords.every(c=>beatsOf(c)===3),document.querySelectorAll("#seq [data-p]")[0].querySelectorAll("i").length];openSong("Porque Ele Vive",["C","F","G"]);return [a,training.compasso,beatsOf(chords[0])]}"""), [[3, 24, True, 3], 4, 4])
    pg = nova(TT)
    confere("exemplo do professor respeita o tempo de cada nota em todas as missões e lições", pg.evaluate("""async()=>{const ruins=[];beatMs=()=>100;const mede=async nome=>{const h=[];playChord=(m,ms)=>h.push([performance.now(),ms]);const fim=await new Promise(r=>runDemo(()=>r(performance.now()))),cut=chords.findIndex(c=>(c.line||0)>1),n=cut>0?cut:chords.length;let t=0;for(let k=0;k<n;k++){if(Math.abs(h[k][0]-h[0][0]-t)>30||h[k][1]!==beatsOf(chords[k])*100)ruins.push([nome,k]);t+=stepBeats(chords[k])*100}if(Math.abs(fim-h[0][0]-t)>30)ruins.push([nome,"fim"])};
      for(let i=0;i<30;i++){openMission(i);if(!training.ouvido)await mede("missão "+(i+1))}for(let i=0;i<TRILHA.length;i++){openStep(i);await mede(TRILHA[i].id)}return ruins.slice(0,5)}"""), [])
    pg = nova(TT)
    confere("contagem termina antes da primeira nota, mesmo no meio do compasso", pg.evaluate("""async()=>{beatMs=()=>150;const o=[];for(const id of ["maria","santos","cuco","noite"]){openStep(TRILHA.findIndex(t=>t.id===id));let h=[];beep=f=>h.push(f===880?1:0);countIn(false);while(document.querySelector("#feedback").textContent!=="Sua vez, Ivan.")await zz(2);o.push(h.join(""));document.querySelector("#feedback").textContent=""}return o}"""), ["1000", "10001", "100", "100"])
    pg = nova(TT+"localStorage.tecladoIvanSemParar='on';")
    confere("metrônomo cai junto com a música sem parar, com o tempo 1 no lugar", pg.evaluate("""async()=>{beatMs=()=>200;metroOn=true;const o=[];for(const [id,forte] of [["santos",3],["noite",0]]){const h=[];beep=f=>h.push([performance.now(),f]);openStep(TRILHA.findIndex(t=>t.id===id));runDemo=d=>d();professorSay=async()=>{};startGuidedLesson();while(!flow)await zz(2);const t0=flow.next;await zz(t0-performance.now()-90);h.length=0;await zz(200*8+20);
      const c=h.slice();o.push(c.length>=8&&c.every((x,k)=>Math.abs(x[0]-t0-k*200)<30)&&c.findIndex(x=>x[1]===1046)===forte);pauseLesson()}return o}"""), [True, True])
    pg = nova(TT)
    confere("trecho mais lento muda o metrônomo junto", pg.evaluate("""async()=>{metroOn=true;beatMs=()=>60000/96*(training.lento||1);openSpot({id:"ode",mao:"D",linha:0});const h=[];beep=()=>h.push(performance.now());metroStart();await zz(2500);return Math.abs((h.at(-1)-h[0])/(h.length-1)-781)<25}"""), True)
    pg = nova(TT+"if(!localStorage.tecladoIvanPerfil)localStorage.tecladoIvanPerfil=JSON.stringify({revisar:[{id:'noiteFeliz',mao:'D',linha:9,dia:'2026-01-01'},{id:'ode',mao:'D',linha:40,dia:'2026-01-01'},{id:'m99',mao:'D',linha:0,dia:'2026-01-01'}]});")
    confere("revisão guardada de lição que mudou não trava a abertura", pg.evaluate("[training.kind,profile.revisar.length,document.querySelectorAll('.musica-item.ativa').length]"), ["passo", 0, 1])
    confere("nuvem e aparelho somam as lições, sem apagar treino", pg.evaluate("""()=>{const m=mergeProfile({licoes:{ode:"DE",maria:"D"},chords:{C:{hits:9,wrong:1}},wrongNotes:{Ré:2},velocities:[],revisar:[{id:"ode"}]},{licoes:{ode:"J",clair:"D"},chords:{C:{hits:2,wrong:0},F:{hits:1,wrong:0}},wrongNotes:{Ré:5},velocities:[70],revisar:[]},true);return [m.licoes,m.chords.C.hits,m.chords.F.hits,m.wrongNotes["Ré"],m.velocities,m.revisar.length]}"""), [{"ode":"DEJ","maria":"D","clair":"D"}, 9, 1, 5, [70], 1])
    pg = nova(TT)
    confere("sinais do teclado que não são notas são ignorados", pg.evaluate("""()=>{let n=0;const r=renderNow;renderNow=()=>{n++;r()};for(let k=0;k<50;k++){inp.onmidimessage({data:[0xF8],timeStamp:0});inp.onmidimessage({data:[0xFE],timeStamp:0})}inp.onmidimessage({data:[0xB0,64,127],timeStamp:0});return n}"""), 0)
    confere("cabo desligado no meio da nota não deixa tecla presa", pg.evaluate("""async()=>{openStep(0);let ac;const inputs=new Map([[1,inp]]);navigator.requestMIDIAccess=async()=>ac={inputs,outputs:new Map()};await connect();on(64);const a=[held.size,!!press];inp.state="disconnected";ac.onstatechange();const b=[held.size,!!press];inp.state="connected";ac.onstatechange();on(64);const c=!!press;off(64);return [a,b,c]}"""), [[1, True], [0, False], True])
    confere("mudar de aba para a aula", pg.evaluate("""async()=>{openStep(0);professorSay=async()=>{};startGuidedLesson();await zz(200);document.querySelector('[data-aba="musicas"]').click();return [document.body.dataset.estado,teaching]}"""), ["pronto", False])
    pg = nova()
    confere("tecla solta não apaga a conclusão, e a primeira nota recomeça", pg.evaluate("""async()=>{openStep(0);for(const c of chords.slice()){ch(c.midis);await zz(3)}await zz(1200);const e=()=>document.body.dataset.estado,a=e();ch([64]);const b=e();await zz(1600);ch([71]);const c=e();midiWrong;ch([64]);return [a,b,c,e()]}"""), ["concluida", "concluida", "concluida", "aula"])
    pg = nova(TT)
    pg.click("#abreAjustes"); pg.click("#dlgAjustes [data-fecha]"); pg.wait_for_timeout(80); pg.evaluate("professorSay=async()=>{}"); pg.keyboard.press("Space"); pg.wait_for_timeout(80)
    confere("barra de espaço começa a aula depois de fechar os ajustes", pg.evaluate("[document.body.dataset.estado,!!document.querySelector('dialog[open]')]"), ["aula", False])
    for w, h in ((1280, 680), (1440, 820), (1920, 1000)):
        c = b.new_context(viewport={"width":w,"height":h}, service_workers="block"); c.add_init_script(MIDI)
        c.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort()); g = c.new_page(); g.goto(URL); g.wait_for_timeout(200)
        confere(f"Noite Feliz inteira cabe em {w} por {h}, na lição e na música", g.evaluate("""()=>{"""+N+"""const ruins=[],ve=n=>["pronto","aula"].forEach(e=>{setState(e);chords.forEach((c,k)=>{step=k;renderSeq();setLine("Segure o Dó por 6 tempos, até os traços encherem.","hint");const f=document.querySelector(".folha"),q=document.querySelector(".frase.atual");if(document.documentElement.scrollHeight>innerHeight||f.scrollHeight>f.clientHeight+1||q.scrollWidth>q.clientWidth+1)ruins.push([n,e,k])})});["D","E","J"].forEach(m=>{openStep(N,m);ve(m)});openSong("Noite Feliz",["C"]);ve("música");return ruins.slice(0,4)}"""), [])
    # Versão 58: professor que acompanha os padrões
    SUPA = """window.pedidos=[];window.resp={resposta:"**Bom** trabalho \u2014 repita a frase 5.\\n[[abrir: noite D]]\\n[[lembrar: Treinar devagar]]\\n[[abrir: naoexiste]]",uso:{gasto:0.42,teto:5}};window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{}}),onAuthStateChange(){}},functions:{invoke:async(n,o)=>{pedidos.push(o.body);await new Promise(r=>setTimeout(r,60));return resp===null?{error:{}}:{data:resp}}},from:()=>({})})};"""
    J = "localStorage.tecladoIvanSegurar='on';localStorage.tecladoIvanUltimo='passo';"
    TOCA58 = """const toca=async ruim=>{beatMs=()=>60;for(const [k,c] of chords.slice().entries()){if(ruim&&c.line===1&&k%2===0){on(70);off(70)}c.midis.forEach(on);await zz(stepBeats(c)*60+12);c.midis.forEach(off);await zz(4)}await zz(900)};"""
    pg = nova(J+SUPA)
    confere("professor tem lugar no menu e sabe que ainda não viu aula", pg.evaluate("""()=>{const v=[...document.querySelectorAll("nav.abas button")].filter(b=>!b.hidden).map(b=>b.textContent);goTo("professor");return [v,getComputedStyle($("aba-professor")).display,achados().length,achados()[0].novo,pedidos.length]}"""), [["Aula","Músicas","Professor","Teoria","Progresso"],"grid",1,True,0])
    r = pg.evaluate("async()=>{"+TOCA58+"openStep(3);await toca(true);const a=profile.aulas[0];return [profile.aulas.length,a.id,a.m,a.c,a.e,a.f,a.ok,a.k,aula.certas,getComputedStyle($('conversaAula')).display]}")
    confere("aula vira um resumo com acertos, erros e frase difícil", r, [1,"ode","D",30,4,1,True,"passo",0,"block"])
    r = pg.evaluate("""async()=>{$("conversaAula").click();await zz(300);const l=profile.conversa,b=[...document.querySelectorAll("#profLog button")];const c=pedidos[0].contexto;const a=[l.map(m=>m.w),l[0].x.includes("30 toques certos e 4 teclas erradas"),l[2].x,b.map(x=>x.textContent),profile.combinados,c.ultima_aula.frase_dificil,c.licao_aberta.frases[1].startsWith("frase 2: Dó dedo 1 (1)"),"perfil" in c,$("profNota").textContent.includes("US$ 0,42 de US$ 5")];goTo("treino");$("conversaAula").click();await zz(200);a.push(pedidos.length);b[0].click();a.push(TRILHA[training.idx].id,$("aba-treino").classList.contains("ativa"));return a}""")
    confere("conversar sobre a aula: leitura, resposta limpa, treino que existe e combinado", r, [["prof","eu","prof"],True,"Bom trabalho, repita a frase 5.",["Abrir Noite Feliz, mão direita"],["Treinar devagar"],2,True,False,True,1,"noite",True])
    r = pg.evaluate("""async()=>{const f=async(x,q)=>{resp=x;await askTutor(q);return profile.conversa.slice(-2)};const a=await f(null,"o que eu mais erro?"),b=await f({limite:"mes",uso:{gasto:5,teto:5}},"como foi a aula?"),c=await f({outra:1},"o que treinar hoje?");localStorage.tecladoIvanPerguntas=hoje()+" 40";const n=pedidos.length,d=await f({resposta:"x"},"oi");return [a[0].w,a[0].x.startsWith("Não consegui"),b[0].x.includes("limite de gasto deste mês"),b[1].x.includes("Ode à Alegria"),c[1].x.startsWith("Comece por este treino"),d[0].x.includes("40 perguntas"),pedidos.length-n]}""")
    confere("sem internet, no teto ou no limite do dia, avisa e responde com o que sabe", r, ["aviso",True,True,True,True,True,0])
    pg = nova(J+SUPA)
    r = pg.evaluate("""()=>{const a=(o)=>Object.assign({q:Math.random()*1e12,d:hoje(),k:"passo",id:"ode",t:"Ode à Alegria",m:"D",min:5,c:40,e:1,s:0,p:0,at:0.1,ds:null,f:null,tr:[],ln:[],bpm:72,ok:true},o),tem=()=>achados().map(x=>x.tema);const o=[];
      profile.aulas=[a(),a(),a(),a()];o.push(tem());
      profile.aulas=[a({m:"E",e:9}),a({m:"E",e:8}),a(),a()];o.push(tem().includes("mao"));
      profile.aulas=[a({f:2}),a({f:2}),a()];o.push(tem()[0],proximoTreino().texto);
      profile.aulas=[a({s:9}),a({at:.8}),a({at:.7,s:9}),a({at:.9})];o.push(tem().includes("cedo"),tem().includes("atraso"));
      profile.aulas=[a({ds:120}),a({ds:90}),a({ds:95})];o.push(tem().includes("ritmo"));
      profile.aulas=[a({tr:[["Fá no lugar de Mi",3]]}),a({tr:[["Fá no lugar de Mi",2]]}),a()];o.push(achados().find(x=>x.tema==="troca").texto);
      profile.aulas=[a({c:60}),a({c:60}),a({c:40,e:20,d:diaAntes(10)}),a({c:40,e:20,d:diaAntes(12)})];o.push(achados()[0].texto);
      profile.aulas=[a({f:40,id:"noiteFeliz"}),a({f:40,id:"noiteFeliz"}),a()];o.push(tem().includes("frase"));return o}""")
    confere("cada padrão só aparece quando os dados mostram", r, [["evolucao","rotina"],True,"frase","Ode à Alegria, frase 3, mão direita. Mais devagar, até sair limpo duas vezes.",True,True,True,"O erro que mais volta é Fá no lugar de Mi, 5 vezes.","Nesta semana, você acertou 98% dos toques. Antes eram 67%.",False])
    pg = nova(J+SUPA)
    confere("poucos toques não viram aula, e tocar em outra aba não conta", pg.evaluate("""async()=>{openStep(0);on(64);off(64);pauseLesson();const a=(profile.aulas||[]).length;goTo("professor");[64,62,60,62,64,64,64].forEach(n=>{on(n);off(n)});return [a,document.body.dataset.estado,aula.certas,held.size]}"""), [0,"pronto",0,0])
    confere("sem parar também registra perdidas e atraso", pg.evaluate("""async()=>{localStorage.tecladoIvanSemParar="on";flowOn=true;beatMs=()=>200;openStep(0);professorSay=async()=>{};runDemo=d=>d();startGuidedLesson();while(!flow)await zz(2);const t0=flow.next,cs=chords.slice();let t=0;for(const [k,c] of cs.entries()){if(k!==3){await zz(Math.max(0,t0+t+50-performance.now()));c.midis.forEach(on);await zz(40);c.midis.forEach(off)}t+=stepBeats(c)*200}await zz(1400);const a=profile.aulas[0];return [a.p,a.c,Math.abs(a.ds-50)<25,a.ok]}"""), [1,25,True,True])
    confere("nuvem junta aulas e conversa sem repetir", pg.evaluate("""()=>{const m=mergeProfile({aulas:[{q:3},{q:1}],conversa:[{q:1}],lida:3},{aulas:[{q:2},{q:1}],conversa:[{q:1},{q:2}],lida:1},true);return [m.aulas.map(x=>x.q),m.conversa.map(x=>x.q),m.lida]}"""), [[3,2,1],[1,2],3])
    serv = (RAIZ/"servidor/professor-gemini/index.ts").read_text("utf-8").split("INSTRUCOES = `")[1].split("`;")[0]
    confere("instruções do professor iguais no aplicativo e no servidor", pg.evaluate("COMO_RESPONDER") == serv, True)
    for w, h in ((1280, 680), (1440, 820), (1920, 1000)):
        c = b.new_context(viewport={"width":w,"height":h}, service_workers="block"); c.add_init_script(MIDI+J+SUPA)
        c.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url else r.abort()); g = c.new_page(); g.goto(URL); g.wait_for_timeout(200)
        confere(f"professor cabe em {w} por {h}, e a última mensagem aparece inteira", g.evaluate("""()=>{for(let k=0;k<12;k++)diz(k%2?"prof":"eu","Uma resposta com algumas linhas de texto para ocupar espaço na conversa. ".repeat(3));goTo("professor");const l=$("profLog"),m=l.lastChild.getBoundingClientRect(),q=l.getBoundingClientRect();return [document.documentElement.scrollWidth<=innerWidth,m.bottom<=q.bottom+1,m.height>50,$("profSend").getBoundingClientRect().bottom<innerHeight]}"""), [True,True,True,True])
    # Tempo da nota: segurar é parte do acerto
    T = "localStorage.tecladoIvanSegurar='on';localStorage.tecladoIvanUltimo='passo';"
    toque = "const toque=async(n,ms)=>{[].concat(n).forEach(on);await zz(ms);[].concat(n).forEach(off)};const linha=()=>document.querySelector('#linha').textContent;"
    pg = nova(T)
    confere("dois toques rápidos não passam da primeira nota", pg.evaluate("async()=>{"+toque+"for(let k=0;k<6;k++){await toque(64,60);await zz(60)}return [step,midiHits,midiWrong,linha()]}"), [0, 0, 0, "Segure Mi até o traço encher."])
    confere("nota segurada passa", pg.evaluate("async()=>{"+toque+"await toque(64,520);return [step,midiHits]}"), [1, 1])
    confere("nota de 2 tempos solta no meio volta e pede para segurar", pg.evaluate("async()=>{"+toque+"openStep(1);step=4;renderSeq();renderNow();await toque(64,700);return [step,linha(),document.querySelectorAll('.nota')[4].classList.contains('toca')]}"), [4, "Segure Mi por 2 tempos, até os traços encherem.", False])
    confere("nota de 2 tempos segurada passa", pg.evaluate("async()=>{"+toque+"await toque(64,1150);return step}"), 5)
    confere("próxima nota cedo não é erro, só pede para esperar", pg.evaluate("async()=>{"+toque+"openStep(1);step=3;renderSeq();on(62);await zz(150);on(64);const a=[midiWrong,linha(),document.querySelectorAll('.pressed-wrong').length];await zz(350);off(62);const b=step;await zz(1150);off(64);return [a,b,step]}"), [[0, "Espere, Ré dura 1 tempo.", 0], 4, 5])
    for bpm in (60, 96):
        for dur, estilo in ((.8, "solto"), (1.06, "ligado")):
            pg = nova(T)
            r = pg.evaluate("""async([bpm,dur])=>{beatMs=()=>60000/bpm;openStep(13);const b=beatMs(),cs=chords.slice();let t=performance.now()+50;for(const [i,c] of cs.entries()){await zz(Math.max(0,t-performance.now()));const n=c.midis[0],d=c.beats*b,repete=cs[i+1]&&cs[i+1].midis[0]===n;on(n);setTimeout(()=>off(n),dur>1&&!repete?d+25:Math.max(d*.8,d-b*.2));t+=d}await zz(b*2+400);return [midiHits,midiWrong,document.body.dataset.estado]}""", [bpm, dur])
            confere(f"Ode à Alegria inteira no tempo, {bpm} por minuto, {estilo}", r, [30, 0, "concluida"])
    for nome, extra in (("esquerda", "E"), ("duas mãos", "J")):
        pg = nova(T)
        r = pg.evaluate("""async m=>{openStep(3,m);const b=beatMs(),cs=chords.slice();midiHits=0;let t=performance.now()+50;for(const [i,c] of cs.entries()){await zz(Math.max(0,t-performance.now()));const d=c.beats*b,rep=cs[i+1]&&cs[i+1].name===c.name;c.midis.forEach((n,j)=>{setTimeout(()=>on(n),j*25);setTimeout(()=>off(n),rep?d*.8:d+15+j*20)});t+=d}await zz(b*2+400);return [midiHits,midiWrong,document.body.dataset.estado]}""", extra)
        confere(f"Ode à Alegria inteira no tempo, {nome}", r, [30, 0, "concluida"])
    pg = nova(T)
    confere("acordes nas duas mãos, no tempo, com troca ligada", pg.evaluate("""async()=>{openStep(17,"J");midiHits=0;const cs=[...chords,...chords,...chords,...chords];let prev=[];for(const c of cs){c.midis.forEach(on);prev.filter(n=>!c.midis.includes(n)).forEach(off);await zz(2450);const seg=cs[cs.indexOf(c)+1];c.midis.forEach(n=>chords.every(x=>x.midis.includes(n))&&off(n));await zz(150);prev=c.midis}prev.forEach(off);await zz(500);return [midiHits,midiWrong,document.body.dataset.estado]}"""), [8, 0, "concluida"])
    pg = nova(T)
    confere("meio tempo aceita toque curto, sem correr", pg.evaluate("async()=>{"+toque+"openStep(13);step=13;renderSeq();renderNow();await toque(62,150);return [chords[13].beats,step]}"), [.5, 14])
    confere("acorde solto cedo não vale", pg.evaluate("async()=>{"+toque+"openStep(19);await toque([60,64,67],900);return [step,linha()]}"), [0, "Segure o Dó maior por 4 tempos, até os traços encherem."])
    confere("acorde em toque curto também avisa", pg.evaluate("async()=>{"+toque+"setLine('');await toque([60,64,67],80);return [step,linha()]}"), [0, "Segure o Dó maior por 4 tempos, até os traços encherem."])
    confere("acorde segurado 3 tempos passa e mostra o próximo", pg.evaluate("async()=>{"+toque+"await toque([60,64,67],2020);return [step,document.querySelector('#target').textContent]}"), [1, "Am"])
    confere("volta de acordes no tempo, com troca ligada", pg.evaluate("async()=>{openStep(19);midiHits=0;let prev=[];for(let k=0;k<8;k++){const t=targetMidis(chords[k%4]);for(const n of t){on(n);await zz(15)}prev.filter(n=>!t.includes(n)).forEach(off);const falta=2600-45;await zz(falta-150);if(k<7){const seg=targetMidis(chords[(k+1)%4]);t.filter(n=>seg.includes(n)).forEach(off)}await zz(150);prev=t}prev.forEach(off);await zz(400);return [midiHits,midiWrong,document.body.dataset.estado]}"), [8, 0, "concluida"])
    # Voz do professor, com gravações de mentira (1 segundo de silêncio)
    import base64, io, json, re, wave
    buf = io.BytesIO(); w = wave.open(buf, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0"*24000); w.close()
    falas = json.loads(re.search(r"/\*FALAS_INICIO\*/(.*?)/\*FALAS_FIM\*/", (RAIZ/"index.html").read_text("utf-8"), re.S).group(1))
    acordes = falas.pop("_acordes"); textos = [t.replace("{acorde}", a) for l in falas.values() for t in l for a in (acordes.values() if "{acorde}" in t else [""])]
    confere("falas sem travessão e sem repetição", [any(c in t for t in textos for c in "\u2013\u2014"), len(textos) == len(set(textos))], [False, True])
    def com_voz(gravadas, vivo):
        c = b.new_context(viewport={"width":1440,"height":900}, service_workers="block"); vivos = []
        c.add_init_script(MIDI.replace('Voz="off"', 'Voz="on"') + """window.sons=[];window.ativos=0;window.maxAtivos=0;window.robo=0;if(window.speechSynthesis)speechSynthesis.speak=()=>robo++;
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
        pg.goto(URL); pg.evaluate("connect();beatMs=()=>650"); pg.wait_for_timeout(500); return pg, vivos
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
