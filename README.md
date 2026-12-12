# myClub

Aplicativo desktop para gerenciar clubes de futebol amador. Cadastre jogadores, registre partidas e acompanhe campanhas, rankings e retrospectos por elenco e temporada. Os dados são armazenados no próprio computador.

## Primeiros passos

### Executável para Windows

Na seção **Releases** do GitHub, baixe `myClub-windows.zip`. Extraia a pasta inteira e execute `myClub.exe`. A distribuição inclui o Python e as dependências.

O arquivo `myClub-windows.zip.sha256` contém o valor para conferir a integridade do ZIP. Compare-o com o resultado deste comando no PowerShell.
```powershell
Get-FileHash .\myClub-windows.zip -Algorithm SHA256
```

O executável é distribuído sem assinatura digital.

### Pelo código-fonte

Use Python 3.11, 3.12 ou 3.13 com Tkinter e execute os comandos na pasta que contém `sistema_geral.py`. No Ubuntu, `python3-venv` e `python3-tk` complementam o Python do sistema.

**Windows (PowerShell)**

Troque `3.13` pelo número da versão instalada, se necessário. Se o comando `py` estiver indisponível e `python --version` mostrar uma versão compatível, crie o ambiente com `python -m venv .venv`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe sistema_geral.py
```

**Linux e macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python sistema_geral.py
```

## Uso

1. **Configure o clube.** Na aba **Clube**, substitua **Clube Exemplo** no campo **Nome do clube** e clique em **Salvar e aplicar**. Na mesma aba, você pode escolher as cores e o escudo. A identidade é compartilhada por todos os elencos.
2. **Organize os elencos.** Cadastre jogadores no elenco **Principal**. Para criar outro elenco, use **Novo elenco** e alterne pelo seletor no topo. Selecione um elenco adicional e clique em **Excluir elenco** para remover seus jogadores e partidas após confirmar. Ao excluir o elenco selecionado, o app volta para o **Principal**.
3. **Registre partidas.** Informe o placar e a lista de jogadores presentes, com gols, assistências e cartões.
4. **Acompanhe os resultados.** Use o seletor de temporada para consultar campanha, rankings, retrospecto e gráficos. Na aba **Clube**, exporte os CSVs ou o relatório em PDF do elenco selecionado.

![Aba Clube com o elenco B selecionado no topo e a prévia das cores](docs/clube.png)

## Dados e backups

O executável usa `%APPDATA%\myClub` no Windows. Ao rodar pelo código-fonte, o app usa a pasta `dados/` ao lado de `sistema_geral.py`.

Na aba **Clube**, **Fazer backup** exporta a identidade e todos os elencos para um ZIP. Use **Restaurar backup** para aplicar essa cópia. A restauração substitui os dados do clube e guarda uma cópia dos dados anteriores na pasta `backups/`.

Backups e CSVs do elenco contêm nomes e datas de nascimento em texto legível. Guarde esses arquivos em um local de acesso restrito.

## Desenvolvimento

Instale as dependências de desenvolvimento no mesmo ambiente virtual usado para executar o app. Os exemplos abaixo usam o ambiente ativado.

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m pytest --cov
```

O CI exige 100% de cobertura de linhas e ramos, incluindo os testes da interface. No Linux sem sessão gráfica, use `xvfb-run -a python -m pytest --cov` com Xvfb e xauth instalados.

Veja as regras de cadastro, a estrutura dos dados e os procedimentos de build. [Domínio e dados](docs/dominio.md) · [Distribuição do executável](docs/distribuicao.md)

## Licença

O código do myClub usa a licença MIT. As fontes e as bibliotecas mantêm as licenças dos respectivos projetos. [Licença do myClub](LICENSE) · [Licenças das fontes](myclub/fontes/)
