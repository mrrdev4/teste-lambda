# bolecode-batch-prepare

## Padrão de trabalho com Claude Code

Este repositório segue o padrão de contexto e workflow para uso de IA documentado em:

- [CLAUDE.md](CLAUDE.md) — missão, stack, comandos, workflow obrigatório de revisão adversarial
- [AGENTS.md](AGENTS.md) — convenções do squad (commits, PRs, branches, mudanças que exigem revisão humana)
- [docs/testing/dod.md](docs/testing/dod.md) — Definition of Done
- [docs/architecture/01-overview.md](docs/architecture/01-overview.md) — visão geral da arquitetura
- [docs/adrs/](docs/adrs/) — decisões arquiteturais registradas
- [docs/runbooks/deploy.md](docs/runbooks/deploy.md) — procedimento de deploy

### Instalar as dependencias

#### crie um ambiente virtual :
    python3 -m venv ./venv

#### ative o ambiente :
    source ./venv/bin/activate

#### com o ambiente ativado, instale as dependencias :
    pip3 install -r requirements.txt

#### para rodar um script :
    1 - Instale a extensão do python no vscode
    2 - Abra o script que deseja rodar
    3 - Verifique se os parametros no inicio do script estão corretos
    4 - Aperte f5 para rodar o script

### Atualização ECR

PASSO A PASSO PARA PRODUÇÃO:
1. LOGIN NO ECR PROD
bash
aws ecr get-login-password --region us-east-2 | docker login --username AWS --password-stdin 235393927734.dkr.ecr.us-east-2.amazonaws.com
2. BUILD DA IMAGEM (igual você fez para dev)
bash
docker build -t hubpix:batch-cnab-prepare .
3. TAG PARA VERSIONAMENTO (além do latest)
bash

### Latest (sempre última versão)
docker tag hubpix:batch-cnab-prepare 235393927734.dkr.ecr.us-east-2.amazonaws.com/hubpix:batch-cnab-prepare

4. SCAN DE SEGURANÇA (obrigatório para prod)
bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/grype:latest 235393927734.dkr.ecr.us-east-2.amazonaws.com/hubpix:batch-cnab-prepare

5. PUSH PARA ECR PROD
bash

### Push das tags (faça todas que criou)
docker push 235393927734.dkr.ecr.us-east-2.amazonaws.com/hubpix:batch-cnab-prepare

Depois vá no Lambda (Console) → Realize o Deploy de uma nova imagem e aguarde a conclusão! Realize o teste de funcionalidade!
