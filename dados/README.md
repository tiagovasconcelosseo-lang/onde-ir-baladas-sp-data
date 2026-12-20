# Coleta automática — Onde Ir: Baladas SP

Sem chave, sem token/IA para funcionar.

- **Fonte:** OpenStreetMap via Overpass API (espelhos públicos, sem chave),
  área oficial do município de São Paulo, categorias `nightclub` (Balada),
  `bar`, `pub`, `music_venue`/`events_venue` (Show). Casas famosas curadas
  entram sempre, porque o OSM nem sempre classifica.
- **Script:** `python3 dados/coletar.py` → gera `../places.json`
  (deduplicação por nome+local, bairro/endereço/horário quando a fonte tem,
  teto por categoria para o feed ficar leve, baladas primeiro).
- **Fallback:** se todos os espelhos falharem, mantém o `places.json`
  anterior; sem cache, grava a lista curada de 18 lugares. A prévia
  (`index.html`) carrega `places.json` e, se não conseguir, usa a reserva
  embutida de 18 lugares.
- **Todo dia:** `.github/workflows/coletar-baladas.yml` roda 09:30 (SP),
  coleta e commita o JSON se mudou — padrão Remote Tech Jobs (repo público
  só de dados). **Nada foi publicado ainda**: falta criar o repo e subir
  esta pasta quando o Tiago mandar.
- **Limitações honestas:** OSM é colaborativo — lugar novo pode demorar a
  entrar, fechado pode demorar a sair, bairro falta em parte dos registros.
  Não traz festa do dia nem open bar confirmado (só entra se a fonte disser;
  hoje: nenhum). Like/seguir/favorito são locais no aparelho nesta prévia;
  compartilhado entre usuários exige servidor.
- **Atribuição:** © OpenStreetMap contributors (ODbL), mostrada no rodapé
  do feed e no `places.json`.
