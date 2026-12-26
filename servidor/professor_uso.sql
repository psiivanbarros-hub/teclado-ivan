-- Gasto do professor por dia. Só o servidor lê e escreve.
create table if not exists public.professor_uso (
  dia date primary key,
  gasto numeric not null default 0,
  chamadas integer not null default 0
);
alter table public.professor_uso enable row level security;
revoke all on public.professor_uso from public;

-- Reserva o valor antes da pergunta. Devolve se pode, o motivo da recusa e o gasto do mês.
create or replace function public.professor_reservar(p_valor numeric, p_teto numeric, p_por_dia integer)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_dia date := (now() at time zone 'America/Sao_Paulo')::date; v_mes numeric; v_hoje integer;
begin
  if p_valor is null or p_valor < 0 then raise exception 'valor inválido'; end if;
  perform pg_advisory_xact_lock(58058);
  select coalesce(sum(gasto), 0) into v_mes from public.professor_uso where date_trunc('month', dia) = date_trunc('month', v_dia);
  select coalesce(max(chamadas), 0) into v_hoje from public.professor_uso where dia = v_dia;
  if v_mes + p_valor > p_teto then return jsonb_build_object('pode', false, 'motivo', 'mes', 'gasto', v_mes); end if;
  if v_hoje >= p_por_dia then return jsonb_build_object('pode', false, 'motivo', 'dia', 'gasto', v_mes); end if;
  insert into public.professor_uso as u (dia, gasto, chamadas) values (v_dia, p_valor, 1)
    on conflict (dia) do update set gasto = u.gasto + excluded.gasto, chamadas = u.chamadas + 1;
  return jsonb_build_object('pode', true, 'gasto', v_mes + p_valor, 'dia', v_dia);
end $$;

-- Troca a reserva pelo gasto real informado pelo Gemini.
create or replace function public.professor_ajustar(p_dia date, p_diferenca numeric)
returns void language sql security definer set search_path = '' as $$
  update public.professor_uso set gasto = greatest(0, gasto + p_diferenca) where dia = p_dia;
$$;

revoke execute on function public.professor_reservar(numeric, numeric, integer) from public;
revoke execute on function public.professor_ajustar(date, numeric) from public;
do $$ begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on public.professor_uso from anon, authenticated;
    revoke execute on function public.professor_reservar(numeric, numeric, integer) from anon, authenticated;
    revoke execute on function public.professor_ajustar(date, numeric) from anon, authenticated;
    grant execute on function public.professor_reservar(numeric, numeric, integer) to service_role;
    grant execute on function public.professor_ajustar(date, numeric) to service_role;
  end if;
end $$;
