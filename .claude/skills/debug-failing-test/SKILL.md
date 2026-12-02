# Skill: debug-failing-test

Protocolo de diagnóstico para testes pytest falhando no `bolecode-batch-prepare`.

---

## Regra fundamental

**Identifique a causa raiz antes de qualquer fix.** Nunca use `@pytest.mark.skip`/`xfail` para silenciar um teste sem uma issue aberta referenciando o motivo.

---

## Passo 1: Classifique o tipo de falha

### Tipo A — Erro de importação
Sintomas: `ModuleNotFoundError`, `ImportError` na coleta.
- `lambda` é palavra reservada do Python: não dá para `import lambda...`. Os módulos são importados pelo nome (ex: `import cnab_generator`) via `sys.path` configurado em `tests/conftest.py` (ou no topo do teste)
- Confirme que o venv tem as dependências de teste (`boto3`, `pytest`, `pytest-cov`)

### Tipo B — Mock do boto3 não intercepta
Sintomas: erro de credenciais/região, `NoCredentialsError`, tentativa de rede.
- O patch deve mirar o local de uso: `patch('<modulo>.boto3.client')` (o módulo que chama `boto3.client`)
- Clients criados dentro da função exigem o patch ativo durante a chamada
- Nunca deixe um teste alcançar AWS real

### Tipo C — Asserção errada após mudança de comportamento
Sintomas: `assert X == Y` falha — o código mudou mas o teste não.
- Leia o teste e o código; atualize o teste para o comportamento correto, não para forçar passar

### Tipo D — Cobertura abaixo de 100%
Sintomas: `Missing` no relatório `--cov-report=term-missing`.
- Identifique linhas/branches não cobertos (use `--cov-branch`)
- Adicione casos de teste; para `if __name__ == "__main__"` use `runpy.run_path(..., run_name="__main__")`
- Nunca use `# pragma: no cover` sem motivo documentado

### Tipo E — Variáveis de ambiente / estado global
Sintomas: teste passa isolado e falha em suíte (ou vice-versa).
- Use `monkeypatch.setenv/delenv` em vez de alterar `os.environ` diretamente
- `sys.exit` dentro de `main()` levanta `SystemExit`: use `pytest.raises(SystemExit)`

---

## Passo 2: Confirme a causa antes de corrigir

1. Reproduza isolado: `python -m pytest tests/<arquivo>.py -k <nome> -x -p no:cacheprovider`
2. Use `-s` para ver `print` se necessário
3. Só então escreva o fix

---

## Passo 3: Aplique o fix e valide

1. Corrija apenas o necessário
2. Rode a suíte completa com cobertura (comando em `CLAUDE.md`)
3. Confirme 100% de cobertura
