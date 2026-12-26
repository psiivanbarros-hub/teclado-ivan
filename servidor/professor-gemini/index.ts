// Professor do Teclado do Ivan. Recebe a pergunta e o resumo dos padrões do aluno e responde pelo Gemini.
// O gasto do mês é reservado antes de cada pergunta, então o teto vale mesmo com perguntas ao mesmo tempo.
// Instalação em servidor/LEIA.md. Testes em tests/teste_servidor.mjs.

export const INSTRUCOES = `Você é o professor de teclado do Ivan. Ele é adulto e iniciante, tem um Casio CT-X5000 e quer tocar louvor com a família cantando.
Use os dados que chegam com a pergunta: última aula, aulas recentes, padrões, combinados e lição aberta. Eles foram medidos pelo teclado.
Como responder:
- Português brasileiro simples, com calor e firmeza de bom professor. No máximo 120 palavras, em frases curtas e texto corrido, sem títulos, listas, asteriscos ou emojis.
- Não use travessão nem palavras no diminutivo.
- Comece pela resposta. Quando falar do treino dele, cite um dado concreto dos padrões e proponha um só ajuste, com o que fazer, quantas vezes e em que andamento.
- Se os dados forem poucos, diga isso. Nunca invente número, aula, nota ou dedo.
- O teclado informa tecla, força e tempo. Ele não informa qual dedo foi usado nem a postura. Não afirme que viu a mão. Pergunte.
- Notas e dedos da lição aberta estão nos dados. Para outra música, só ensine notas, acordes ou dedilhado se tiver certeza. Na dúvida, diga que precisa conferir na cifra.
- Seja honesto quando algo não estiver bom. Elogie só o que os dados mostram.
- Dor, formigamento ou perda de força: peça para parar e procurar um profissional de saúde.
- Fale só de música, estudo e do aplicativo. Não reproduza letras de músicas.
No fim, se fizer sentido, acrescente em linha separada:
- [[abrir: id mão]] para oferecer um treino do catálogo, por exemplo [[abrir: ode E]]. Mão D é direita, E é esquerda e J é as duas juntas. Missões não levam mão: [[abrir: m13]].
- [[lembrar: frase curta]] só quando vocês combinarem algo que valha para as próximas aulas.`;

export const MODELO = "gemini-3.8-flash";
// Dólares por milhão de tokens. É o preço de 2027. Em 2026 o preço é menor, então a conta fica com folga.
export const PRECO = { entrada: 1.5, saida: 7.5 };
const MAX_SAIDA = 3000;
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const responde = (dados, status = 200) => new Response(JSON.stringify(dados), { status, headers: { ...CORS, "Content-Type": "application/json" } });

export function montaPedido(pergunta, contexto) {
  const { conversa, como_responder: _fora, ...dados } = contexto || {};
  const antes = (Array.isArray(conversa) ? conversa : []).slice(-8)
    .map((m) => (m && m.quem === "aluno" ? "Ivan: " : "Professor: ") + String((m && m.texto) || "").slice(0, 700)).join("\n");
  const texto = "DADOS DO ALUNO, só para consulta:\n" + JSON.stringify(dados).slice(0, 16000) +
    (antes ? "\n\nCONVERSA ATÉ AQUI:\n" + antes : "") + "\n\nPERGUNTA DO IVAN:\n" + pergunta;
  return {
    systemInstruction: { parts: [{ text: INSTRUCOES }] },
    contents: [{ role: "user", parts: [{ text: texto }] }],
    generationConfig: { maxOutputTokens: MAX_SAIDA, thinkingConfig: { thinkingLevel: "low" } },
  };
}

export async function atende(req, env, busca) {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return responde({ erro: "metodo" }, 405);
  let corpo; try { corpo = await req.json(); } catch (_e) { return responde({ erro: "pedido" }, 400); }
  const pergunta = String((corpo && corpo.pergunta) || "").trim().slice(0, 800);
  if (!pergunta) return responde({ erro: "pergunta vazia" }, 400);

  const teto = Number(env("PROFESSOR_TETO_USD") || 5), porDia = Number(env("PROFESSOR_POR_DIA") || 40);
  const banco = async (nome, args) => {
    const chave = env("SUPABASE_SERVICE_ROLE_KEY");
    const r = await busca(env("SUPABASE_URL") + "/rest/v1/rpc/" + nome, { method: "POST", headers: { "Content-Type": "application/json", apikey: chave, Authorization: "Bearer " + chave }, body: JSON.stringify(args) });
    if (!r.ok) throw new Error("banco " + r.status);
    return await r.json().catch(() => null);
  };

  const pedido = montaPedido(pergunta, corpo.contexto), textoPedido = JSON.stringify(pedido);
  // O pior caso desta pergunta: um token a cada 2 letras e a resposta no tamanho máximo.
  const reserva = (textoPedido.length / 2 * PRECO.entrada + MAX_SAIDA * PRECO.saida) / 1e6;
  let vaga;
  try { vaga = await banco("professor_reservar", { p_valor: reserva, p_teto: teto, p_por_dia: porDia }); }
  catch (e) { console.error(String(e)); return responde({ erro: "controle de gasto fora do ar" }, 503); }
  if (!vaga || !vaga.pode) return responde({ limite: (vaga && vaga.motivo) || "mes", uso: { gasto: vaga ? vaga.gasto : null, teto } });

  let gasto = 0, dados = null, falha = "";
  try {
    const r = await busca("https://generativelanguage.googleapis.com/v1beta/models/" + (env("PROFESSOR_MODELO") || MODELO) + ":generateContent", {
      method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": env("GEMINI_API_KEY") || "" }, body: textoPedido, signal: AbortSignal.timeout(25000) });
    dados = await r.json().catch(() => null);
    if (!r.ok) falha = "gemini " + r.status;
  } catch (e) { falha = String(e); gasto = reserva; } // Sem resposta, não dá para saber o que foi cobrado. Conta o pior caso.
  const u = dados && dados.usageMetadata;
  if (u) gasto = ((u.promptTokenCount || 0) * PRECO.entrada + ((u.candidatesTokenCount || 0) + (u.thoughtsTokenCount || 0)) * PRECO.saida) / 1e6;
  else if (!falha) gasto = reserva;
  try { await banco("professor_ajustar", { p_dia: vaga.dia, p_diferenca: gasto - reserva }); } catch (e) { console.error(String(e)); }

  const partes = (dados && dados.candidates && dados.candidates[0] && dados.candidates[0].content && dados.candidates[0].content.parts) || [];
  let resposta = partes.filter((p) => p.text && !p.thought).map((p) => p.text).join("").trim();
  // A versão 57 ainda não entende os marcadores de treino. Eles só seguem para quem mandou o catálogo.
  if (!(corpo.contexto && corpo.contexto.catalogo)) resposta = resposta.replace(/\[\[[^\]]*\]\]/g, "").trim();
  if (falha || !resposta) { console.error(falha || "resposta vazia"); return responde({ erro: "sem resposta" }, 502); }
  return responde({ resposta, uso: { gasto: Math.round((vaga.gasto - reserva + gasto) * 1000) / 1000, teto } });
}

// @ts-ignore
if (typeof Deno !== "undefined") Deno.serve((req) => atende(req, (n) => Deno.env.get(n), fetch));
