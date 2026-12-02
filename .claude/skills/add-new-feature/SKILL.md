# Skill: add-new-feature

Workflow de 9 passos para adicionar uma nova funcionalidade ao `bolecode-batch-prepare` com assistência de IA, garantindo qualidade e rastreabilidade.

---

## Passos

### 1. Ler o contexto
- Leia `CLAUDE.md` e `AGENTS.md`
- Leia os arquivos relevantes ao escopo da mudança
- Identifique módulos que serão afetados e seus testes correspondentes em `tests/`

### 2. Entrar em Plan Mode
- Gere um plano completo antes de qualquer implementação
- O plano deve incluir: contexto, arquivos a modificar, lógica de mudança, e como a cobertura 100% será mantida

### 3. Loop 01 — Adversarial review do plano
- Invoque o skill `adversarial-review`
- Itere até `DECISÃO: APROVADO` sem pontos abertos
- Não implemente nada antes desta aprovação

### 4. Aprovação explícita do dev
- Apresente o plano aprovado ao desenvolvedor
- Aguarde go-ahead explícito antes de continuar

### 5. Implementar
- Siga estritamente o plano aprovado
- Respeite o padrão de módulo do `AGENTS.md` (arquivo `.py` + `tests/test_<modulo>.py`)
- Type hints nas funções novas, sem `except` silencioso novo, sem credenciais no código
- Se usar novo recurso AWS: declare a permissão no `serverless.yml` (ou, para o job Batch, na role do job) antes do PR

### 6. Escrever testes pytest
- Cobertura 100% (statements, branches, functions, lines) é obrigatória
- Teste comportamento, não implementação
- Use mocks de `boto3` (`unittest.mock.patch`) — nunca chame AWS real
- Não use `@pytest.mark.skip` sem issue aberta

### 7. Testes verdes
- Execute `python -m pytest tests --cov=lambda --cov=batch --cov-branch --cov-report=term-missing`
- Confirme cobertura 100% no output
- Se falhar: use o skill `debug-failing-test`

### 8. Loop 02 — Adversarial review do diff
- Invoque o skill `adversarial-review` (Loop 02)
- Passe: `git diff HEAD`, plano aprovado, output dos testes
- Itere até `DECISÃO: APROVADO`

### 9. Abrir PR
- Siga as convenções de `AGENTS.md`
- Descrição em português com DoD checklist inline
- Inclua `Co-Authored-By` no commit (ver `AGENTS.md`)

---

## Checklist rápido antes do PR

- [ ] pytest verde com 100% de cobertura
- [ ] Loop 01 concluído (plano aprovado)
- [ ] Loop 02 concluído (diff aprovado)
- [ ] Teste correspondente para cada módulo novo/alterado
- [ ] Permissões AWS declaradas antes do PR
- [ ] Sem PII/credenciais em logs ou código
