# Servidor do professor

Teto aprovado pelo Ivan em 25/12/2026: **5 dólares por mês**. O servidor recusa novas perguntas quando o teto é atingido.

1. No Supabase do Teclado, rodar `professor_uso.sql`. Ele cria uma tabela e duas funções, sem mexer no que já existe.
2. Guardar uma cópia da função `professor-gemini` que está no ar, para poder voltar.
3. Conferir se a chave do Gemini está no segredo `GEMINI_API_KEY`. Se tiver outro nome, ajustar o segredo, nunca colocar a chave no código.
4. Publicar `professor-gemini/index.ts` no lugar da função atual. O pedido antigo, com `pergunta` e `contexto`, continua valendo.
5. Fazer uma pergunta e ver se `professor_uso` registrou o gasto.

Opcionais, em segredos: `PROFESSOR_TETO_USD` (5), `PROFESSOR_POR_DIA` (40) e `PROFESSOR_MODELO` (gemini-3.8-flash).
O preço usado na conta está em `PRECO`, com os valores de 2027. Se o Google mudar o preço, atualizar ali.
