"""Verificação rápida do app empacotado: `myClub.exe --verificar <pasta>`.

O CI roda isso no Windows depois de gerar o .exe, para saber que o executável
abre a janela e grava todos os formatos (JSON, backup, planilhas e PDF) com as
bibliotecas que o PyInstaller empacotou. Usa só a pasta indicada; os dados do
usuário não são tocados.
"""

import tempfile
from pathlib import Path
from typing import List

from myclub.clube import Clube
from myclub.exportacao import exportar_planilhas
from myclub.relatorio import gerar_relatorio

RESULTADO = 'verificacao.txt'


def verificar_dados(pasta) -> List[Path]:
    """Cadastra um jogador e uma partida e grava backup, planilhas e relatório. Devolve os arquivos."""
    with tempfile.TemporaryDirectory() as temporaria:
        return _gravar_amostra(Path(pasta), Clube.em_pasta(temporaria))


def _gravar_amostra(pasta: Path, clube: Clube) -> List[Path]:
    jogador = clube.cadastrar_jogador('João da Silva', '09', '15/03/1999', 'Atacante')
    partida = clube.nova_partida()
    clube.adicionar_presente(partida, jogador.id, gols=2, assistencias=0, cartoes_amarelos=1)
    # Os caracteres latinos estendidos e japoneses exercitam as fontes empacotadas.
    clube.salvar_partida(partida, data='04/10/2025', adversario='Šibenik – 山田', gols_adversario='1', local='Casa')
    clube.criar_elenco('Reservas')
    clube.cadastrar_jogador('Beatriz Lima', '09', '12/07/2000', 'Meia')
    temporario = clube.criar_elenco('Elenco temporário')
    clube.excluir_elenco(temporario.id)
    return [
        clube.fazer_backup(pasta / 'backup.zip'),
        *exportar_planilhas(clube, pasta / 'planilhas'),
        gerar_relatorio(clube, pasta / 'relatorio.pdf'),
    ]


def abrir_e_fechar_a_janela(pasta) -> None:
    """Monta a janela principal com o tema do clube e fecha logo em seguida."""
    from myclub.limites import tema
    from myclub.limites.janela_principal import JanelaPrincipal

    clube = Clube.em_pasta(Path(pasta) / 'dados')
    tema.aplicar(clube.identidade(), clube.caminho_escudo())
    janela = JanelaPrincipal()
    janela.abrir(clube.identidade())
    janela.mostrar_elencos([elenco.nome for elenco in clube.elencos()], clube.elenco_ativo().nome)
    janela.fechar()


def verificar(pasta) -> Path:
    """Roda tudo e grava 'ok' (ou o erro) em `pasta/verificacao.txt`; o .exe não tem console."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    resultado = pasta / RESULTADO
    try:
        with tempfile.TemporaryDirectory() as temporaria:
            clube = Clube.em_pasta(Path(temporaria) / 'dados')
            arquivos = _gravar_amostra(pasta, clube)
            abrir_e_fechar_a_janela(temporaria)
    except Exception as erro:  # o CI lê o arquivo e mostra o erro
        resultado.write_text(f'erro: {erro!r}\n', encoding='utf-8')
        raise
    resultado.write_text('ok\n' + ''.join(f'{a.name}\n' for a in arquivos), encoding='utf-8')
    return resultado
