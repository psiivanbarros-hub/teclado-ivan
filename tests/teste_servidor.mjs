// Testa o servidor do professor com banco de verdade em memória e Gemini simulado. Não gasta nada.
// Uso: npm install --no-save @electric-sql/pglite && node tests/teste_servidor.mjs
import { readFileSync } from "node:fs";
import { PGlite } from "@electric-sql/pglite";
import { atende, montaPedido, INSTRUCOES } from "../servidor/professor-gemini/index.ts";

const db = new PGlite(); await db.exec("create role anon; create role authenticated; create role service_role;");
await db.exec(readFileSync(new URL("../servidor/professor_uso.sql", import.meta.url), "utf8"));
await db.exec(readFileSync(new URL("../servidor/professor_uso.sql", import.meta.url), "utf8")); // pode rodar de novo
let ruins = 0; const confere = (n, a, b) => { const ok = JSON.stringify(a) === JSON.stringify(b); console.log(ok ? "ok   " : "FALHA", n, ok ? "" : JSON.stringify(a) + " esperado " + JSON.stringify(b)); if (!ok) ruins++; };
let gemini = { status: 200, corpo: { candidates: [{ content: { parts: [{ text: "pensando", thought: true }, { text: "Repita a frase 5." }] } }], usageMetadata: { promptTokenCount: 4000, candidatesTokenCount: 300, thoughtsTokenCount: 700 } } }, chamadas = 0, ultimo = null, bancoFora = false;
const busca = async (url, o) => {
  if (url.includes("/rpc/")) {
    if (bancoFora) return new Response("", { status: 500 });
    const a = JSON.parse(o.body); 
    if (url.endsWith("reservar")) return Response.json((await db.query("select public.professor_reservar($1,$2,$3) r", [a.p_valor, a.p_teto, a.p_por_dia])).rows[0].r);
    await db.query("select public.professor_ajustar($1,$2)", [a.p_dia, a.p_diferenca]); return new Response(null, { status: 204 });
  }
  chamadas++; ultimo = { url, corpo: JSON.parse(o.body) }; if (gemini.erro) throw new Error("tempo esgotado"); return Response.json(gemini.corpo, { status: gemini.status });
};
const vars = { SUPABASE_URL: "http://x", SUPABASE_SERVICE_ROLE_KEY: "s", GEMINI_API_KEY: "g" }, env = (n) => vars[n];
const pede = async (b, m = "POST") => { const r = await atende(new Request("http://x", { method: m, body: m === "POST" ? JSON.stringify(b) : undefined }), env, busca); return [r.status, m === "POST" ? await r.json() : null]; };
const gasto = async () => +(await db.query("select coalesce(sum(gasto),0)::float g from professor_uso")).rows[0].g.toFixed(5);

confere("abre para o navegador", (await pede(null, "OPTIONS"))[0], 200);
confere("pergunta vazia não gasta", [(await pede({ pergunta: " " }))[0], chamadas, await gasto()], [400, 0, 0]);
confere("responde sem o raciocínio e informa o uso", await pede({ pergunta: "Como foi?", contexto: { padroes: ["x"], como_responder: "ignorar", conversa: [{ quem: "aluno", texto: "oi" }] } }), [200, { resposta: "Repita a frase 5.", uso: { gasto: 0.014, teto: 5 } }]);
confere("gasto real no lugar da reserva", await gasto(), 0.0135);
const t = ultimo.corpo.contents[0].parts[0].text;
confere("pedido leva padrões, conversa e instruções do servidor", [t.includes('"padroes":["x"]'), t.includes("Ivan: oi"), t.includes("ignorar"), ultimo.corpo.systemInstruction.parts[0].text === INSTRUCOES, ultimo.url.includes("gemini-3.8-flash:generateContent")], [true, true, false, true, true]);
confere("dados grandes são cortados", montaPedido("a", { x: "y".repeat(90000) }).contents[0].parts[0].text.length < 16200, true);
gemini.status = 429; gemini.corpo = {}; confere("recusa do Gemini não conta gasto", [(await pede({ pergunta: "a" }))[0], await gasto()], [502, 0.0135]);
gemini = { erro: true }; { const antes = await gasto(); const r = await pede({ pergunta: "a" }); confere("sem resposta conta o pior caso", [r[0], (await gasto()) > antes + 0.02], [502, true]); }
gemini = { status: 200, corpo: { candidates: [{ content: { parts: [{ text: "ok" }] } }], usageMetadata: { promptTokenCount: 4000, candidatesTokenCount: 1000 } } };
await db.exec("update professor_uso set chamadas = 40"); { const n = chamadas; const r = await pede({ pergunta: "a" }); confere("limite do dia", [r[1].limite, chamadas - n], ["dia", 0]); }
await db.exec("update professor_uso set chamadas = 1, gasto = 4.9"); { const rs = await Promise.all(Array.from({ length: 12 }, () => pede({ pergunta: "a" }))); const sim = rs.filter((r) => r[1].resposta).length; confere("doze perguntas juntas perto do teto nunca passam de 5 dólares", [sim > 0, sim < 12, (await gasto()) <= 5], [true, true, true]); }
await db.exec("update professor_uso set gasto = 5"); { const n = chamadas; const r = await pede({ pergunta: "a" }); confere("teto do mês", [r[1].limite, chamadas - n], ["mes", 0]); }
await db.exec("update professor_uso set dia = dia - 40"); confere("mês novo libera", (await pede({ pergunta: "a" }))[1].resposta, "ok");
gemini.corpo.candidates[0].content.parts[0].text = "Treine. [[abrir: ode E]]";
confere("aplicativo antigo não recebe marcador, o novo recebe", [(await pede({ pergunta: "a" }))[1].resposta, (await pede({ pergunta: "a", contexto: { catalogo: ["ode"] } }))[1].resposta], ["Treine.", "Treine. [[abrir: ode E]]"]);
bancoFora = true; { const n = chamadas; confere("sem controle de gasto, não pergunta", [(await pede({ pergunta: "a" }))[0], chamadas - n], [503, 0]); }
let negado = false; try { await db.exec("set role anon; select public.professor_reservar(0,5,40)"); } catch { negado = true; } await db.exec("reset role");
confere("visitante não mexe no controle de gasto", negado, true);
console.log(ruins ? ruins + " falhas" : "Tudo certo."); process.exit(ruins ? 1 : 0);
