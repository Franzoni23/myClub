"""Exporta elenco, partidas e presenças para planilhas CSV."""

from datetime import date
from pathlib import Path
from typing import List, Optional

from myclub.apresentacao import SIGLAS, placar
from myclub.clube import Clube, Estatisticas
from myclub.dao.base import atualizar_arquivos, recuperar_arquivos
from myclub.dao.planilhas import TextoNoExcel, gravar_csv
from myclub.entidades.elenco import PRINCIPAL
from myclub.entidades.estatistica import CHAVES
from myclub.entidades.partida import FORMATO_DATA
from myclub.entidades.validacao import ANO_MINIMO


def _data(data) -> str:
    return data.strftime(FORMATO_DATA) if data else ''


def _nomes(temporada: Optional[int] = None) -> tuple[str, ...]:
    final = f'-{temporada}' if temporada else ''
    return tuple(f'{base}{final}.csv' for base in ('elenco', 'partidas', 'presencas'))


def exportar_planilhas(clube: Clube, pasta, temporada: Optional[int] = None) -> List[Path]:
    """Grava elenco.csv, partidas.csv e presencas.csv em `pasta`.

    Com `temporada`, só aquele ano, e os arquivos levam o ano no nome (elenco-2025.csv), para
    exportar outra temporada na mesma pasta não apagar a anterior.
    """
    pasta = Path(pasta)
    elenco_ativo = clube.elenco_ativo()
    if elenco_ativo != PRINCIPAL:
        pasta = pasta / elenco_ativo.destino_exportacao()
    nome_do_clube = clube.identidade().nome
    totais = clube.estatisticas_do_elenco(temporada)
    partidas = clube.partidas(temporada=temporada)

    elenco = []
    for j in clube.jogadores():
        est = totais.get(j.id, Estatisticas())
        elenco.append(
            [
                TextoNoExcel(j.numero),
                j.nome,
                _data(j.nascimento),
                j.posicao,
                est.partidas,
                *(getattr(est, c) for c in CHAVES),
            ]
        )

    linhas_partidas = [
        [
            _data(p.data),
            p.local,
            p.adversario,
            p.gols_pro,
            p.gols_adversario,
            p.gols_contra_do_adversario,
            p.resultado,
            placar(p, nome_do_clube),
            p.id,
        ]
        for p in partidas
    ]
    presencas = [
        [
            _data(p.data),
            p.adversario,
            TextoNoExcel(presente.numero),
            presente.nome,
            *(getattr(presente, c) for c in CHAVES),
            p.id,
        ]
        for p in partidas
        for presente in p.presentes
    ]
    nomes = _nomes(temporada)
    # A exportação que ficou pendente pode ser de outra temporada na mesma pasta.
    permitidos = {*nomes, *_nomes()}
    for ano in range(ANO_MINIMO, date.today().year + 1):
        permitidos.update(_nomes(ano))
    recuperar_arquivos(pasta, permitidos)
    with atualizar_arquivos(pasta, nomes) as novos:
        gravar_csv(novos / nomes[0], ['Nº', 'Nome', 'Nascimento', 'Posição', 'PJ', *SIGLAS], elenco)
        gravar_csv(
            novos / nomes[1],
            [
                'Data',
                'Local',
                'Adversário',
                'Gols do time',
                'Gols do adversário',
                'Gols contra do adversário',
                'Resultado',
                'Placar',
                'ID da partida',
            ],
            linhas_partidas,
        )
        gravar_csv(novos / nomes[2], ['Data', 'Adversário', 'Nº', 'Nome', *SIGLAS, 'ID da partida'], presencas)
    return [pasta / nome for nome in nomes]
