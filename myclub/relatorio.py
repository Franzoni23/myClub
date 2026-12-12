"""Relatório da temporada em PDF: campanha, partidas, destaques, elenco e adversários."""

from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

from myclub.apresentacao import SIGLAS, linhas_partidas, linhas_ranking, linhas_retrospecto, saldo
from myclub.clube import Clube, Estatisticas
from myclub.cores import legivel_no_fundo_claro, texto_sobre
from myclub.dao.pdf import Secao, gravar_pdf
from myclub.entidades.elenco import PRINCIPAL
from myclub.entidades.estatistica import CHAVES, ESTATISTICAS
from myclub.entidades.partida import FORMATO_DATA

DESTAQUES = 5  # jogadores em cada ranking


def secoes_do_relatorio(
    clube: Clube, temporada: Optional[int] = None, hoje: Optional[date] = None
) -> Tuple[str, str, List[Secao]]:
    """(título, subtítulo, seções). Rankings sem ninguém com pelo menos um ficam de fora."""
    hoje = hoje or date.today()
    nome = clube.identidade().nome
    periodo = f'Temporada {temporada}' if temporada else 'Todas as temporadas'
    elenco = clube.elenco_ativo()
    if elenco != PRINCIPAL:
        periodo = f'Elenco {elenco.nome} · {periodo}'
    subtitulo = f'{periodo} · gerado em {hoje.strftime(FORMATO_DATA)}'

    campanha = clube.campanha(temporada)
    secoes = [
        Secao(
            'Campanha',
            ['Jogos', 'Vitórias', 'Empates', 'Derrotas', 'Gols pró', 'Gols contra', 'Saldo'],
            [
                [
                    campanha.partidas,
                    campanha.vitorias,
                    campanha.empates,
                    campanha.derrotas,
                    campanha.gols_pro,
                    campanha.gols_contra,
                    saldo(campanha),
                ]
            ],
        ),
    ]
    partidas, _ = linhas_partidas(clube.partidas(temporada=temporada), nome)
    secoes.append(Secao('Partidas', ['Data', 'Local', 'Placar', 'Res.'], [p[:4] for p in partidas], (2, 1.4, 6, 1)))
    for item in ESTATISTICAS:
        linhas, _ = linhas_ranking(clube.ranking(item.chave, temporada))
        ranking = linhas[:DESTAQUES]
        if ranking:
            secoes.append(Secao(item.ranking, ['#', 'Jogador', 'Total'], ranking, (1, 6, 1.5)))

    totais = clube.estatisticas_do_elenco(temporada)
    jogadores = []
    for j in clube.jogadores():
        est = totais.get(j.id, Estatisticas())
        jogadores.append([j.numero, j.nome, j.posicao, est.partidas, *(getattr(est, c) for c in CHAVES)])
    secoes.append(
        Secao('Elenco', ['Nº', 'Nome', 'Posição', 'PJ', *SIGLAS], jogadores, (1, 5, 2.2, 1, *[1] * len(SIGLAS)))
    )
    secoes.append(
        Secao(
            'Adversários',
            ['Adversário', 'J', 'V', 'E', 'D', 'GP', 'GC', 'Saldo'],
            linhas_retrospecto(clube.retrospecto(temporada)),
            (5, 1, 1, 1, 1, 1, 1, 1.4),
        )
    )
    return nome, subtitulo, secoes


def gerar_relatorio(clube: Clube, arquivo, temporada: Optional[int] = None) -> Path:
    titulo, subtitulo, secoes = secoes_do_relatorio(clube, temporada)
    identidade = clube.identidade()
    cor = identidade.cor_principal
    titulos = legivel_no_fundo_claro(cor, identidade.cor_destaque, fundo='#ffffff')
    return gravar_pdf(arquivo, titulo, subtitulo, secoes, cor, texto_sobre(cor), titulos)
