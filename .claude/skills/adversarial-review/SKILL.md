# Skill: adversarial-review

Protocolo de dois loops de revisão adversarial para garantir qualidade antes de implementar e antes de abrir um PR.

O racional: o modelo que gerou o plano ou o código tem viés em relação às suas próprias decisões. Um sub-agente com contexto limpo (sem histórico de conversa) questiona premissas que o modelo principal já normalizou.

---

## Loop 01 — Revisão do Plano (antes de implementar)

**Pré-requisito:** plano completo gerado em Plan Mode.

1. Colete os insumos: o plano completo, `CLAUDE.md`, testes relevantes dos módulos afetados e o código atual dos arquivos a modificar.
2. Lance um sub-agente via `Agent` tool com **contexto limpo** (sem histórico). Inclua apenas os insumos acima.
3. O sub-agente deve usar o prompt de `plan-reviewer.md`.
4. Se `DECISÃO: REQUER REVISÃO`: corrija o plano, lance um novo sub-agente e repita até `DECISÃO: APROVADO` sem pontos abertos.
5. Apresente o plano aprovado ao dev para go-ahead explícito.

---

## Loop 02 — Revisão do Diff (antes do PR)

**Pré-requisito:** pytest verde com 100% de cobertura.

1. Colete: `git diff HEAD`, o plano aprovado, `CLAUDE.md` + `docs/testing/dod.md`, e o output do pytest (incluindo cobertura).
2. Lance um sub-agente via `Agent` tool com **contexto limpo**.
3. O sub-agente deve usar o prompt de `diff-reviewer.md`.
4. Se `DECISÃO: REQUER REVISÃO`: corrija, rode pytest novamente (deve continuar verde), lance novo sub-agente e repita até `DECISÃO: APROVADO`.
5. Somente então abra o PR.

---

## Notas importantes

- Nunca reutilize o mesmo sub-agente entre iterações — cada review exige contexto limpo
- Se o sub-agente tiver acesso ao histórico de conversa, o benefício da revisão adversarial é perdido
- Pontos marcados como "menor" ou "opcional" pelo revisor ainda devem ser avaliados pelo dev antes de ignorar
