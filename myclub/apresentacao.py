"""Converte as entidades nas linhas das tabelas das telas.

Funções puras, sem PySimpleGUI, para poderem ser testadas. Cada função que
alimenta uma tabela selecionável devolve também a lista de ids na mesma ordem
das linhas, e o controlador usa a posição da linha clicada para achar o id.
"""

from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from myclub.clube import Campanha, Colocado, Estatisticas, sem_acentos
from myclub.entidades.estatistica import CHAVES, ESTATISTICAS
from myclub.entidades.jogador import POSICOES, Jogador
from myclub.entidades.partida import CASA, FORMATO_DATA, Partida

Linhas = List[list]

SIGLAS = [e.sigla for e in ESTATISTICAS]
COLUNAS_ELENCO = ['Nº', 'Nome', 'Idade', 'Posição', 'PJ', *SIGLAS]
COLUNAS_TEXTO_ELENCO = ('Nome', 'Posição')  # começam em ordem crescente quando clicadas
COLUNAS_PARTIDAS = ['Data', 'Local', 'Placar', 'Res.', 'Gols do time']
COLUNAS_RANKING = ['#', 'Jogador', 'Total']
COLUNAS_PRESENTES = ['Nº', 'Nome', *SIGLAS]
COLUNAS_DISPONIVEIS = ['Nº', 'Nome', 'Posição']
COLUNAS_HISTORICO = ['Data', 'Local', 'Placar', 'Res.', *SIGLAS]
COLUNAS_RETROSPECTO = ['Adversário', 'J', 'V', 'E', 'D', 'GP', 'GC', 'Saldo']
TODAS = 'Todas'


def linhas_elenco(
    jogadores: Sequence[Jogador],
    totais: Dict[str, Estatisticas],
    hoje: Optional[date] = None,
    busca: str = '',
    posicao: str = TODAS,
) -> Tuple[Linhas, List[str]]:
    termo = sem_acentos(busca.strip())
    linhas, ids = [], []
    for j in jogadores:
        if posicao != TODAS and j.posicao != posicao:
            continue
        if termo and termo not in sem_acentos(j.nome) and termo.zfill(2) != j.numero:
            continue
        est = totais.get(j.id, Estatisticas())
        linhas.append([j.numero, j.nome, j.idade(hoje), j.posicao, est.partidas, *_quantidades(est)])
        ids.append(j.id)
    return linhas, ids


def texto_contagem_elenco(mostrados: int, total: int) -> str:
    """Ex.: '12 jogadores', ou '3 de 12 jogadores' quando a busca ou o filtro escondem alguns."""
    if total == 0:
        return 'Nenhum jogador cadastrado'
    plural = 'jogador' if total == 1 else 'jogadores'
    return f'{total} {plural}' if mostrados == total else f'{mostrados} de {total} {plural}'


def ordenar(linhas: Linhas, ids: List[str], coluna: int, crescente: bool) -> Tuple[Linhas, List[str]]:
    """Ordena as linhas do elenco (e os ids junto) por uma coluna.

    Texto é comparado sem diferenciar acentos, e a posição segue a ordem do campo
    (Goleiro primeiro, Atacante por último) em vez da ordem alfabética.
    """
    posicao = COLUNAS_ELENCO.index('Posição')

    def chave(par):
        valor = par[0][coluna]
        if coluna == posicao:
            return POSICOES.index(valor)
        return sem_acentos(valor) if isinstance(valor, str) else valor

    pares = sorted(zip(linhas, ids, strict=True), key=chave, reverse=not crescente)
    return [linha for linha, _ in pares], [i for _, i in pares]


def _quantidades(objeto) -> list:
    """Gols e cartões de um Presente ou de Estatisticas, na ordem da tabela de estatísticas."""
    return [getattr(objeto, chave) for chave in CHAVES]


def placar(partida: Partida, nome_do_clube: str) -> str:
    """O time da casa vem primeiro, como em 'Clube Exemplo 2 x 1 Rival'.

    Usa o nome que o clube tinha na partida; `nome_do_clube` vale para as gravadas sem ele.
    """
    nome_do_clube = partida.nome_do_clube or nome_do_clube
    if partida.local == CASA:
        return f'{nome_do_clube} {partida.gols_pro} x {partida.gols_adversario} {partida.adversario}'
    return f'{partida.adversario} {partida.gols_adversario} x {partida.gols_pro} {nome_do_clube}'


def autores_dos_gols(partida: Partida) -> str:
    """Ex.: 'Fulano(2), gol contra(1)'."""
    autores = [partida.resumo('gols')] if partida.resumo('gols') else []
    if partida.gols_contra_do_adversario:
        autores.append(f'gol contra({partida.gols_contra_do_adversario})')
    return ', '.join(autores)


def _data(partida: Partida) -> str:
    return partida.data.strftime(FORMATO_DATA) if partida.data else ''


def _mais_recentes_primeiro(partidas: Sequence[Partida]) -> List[Partida]:
    return sorted(partidas, key=lambda p: p.data or date.min, reverse=True)


def linhas_partidas(partidas: Sequence[Partida], nome_do_clube: str) -> Tuple[Linhas, List[str]]:
    ordenadas = _mais_recentes_primeiro(partidas)
    linhas = [[_data(p), p.local, placar(p, nome_do_clube), p.resultado, autores_dos_gols(p)] for p in ordenadas]
    return linhas, [p.id for p in ordenadas]


def linhas_ranking(ranking: Sequence[Tuple[int, Colocado]]) -> Tuple[Linhas, List[str]]:
    """Só quem tem valor > 0; empatados dividem a posição (1º, 1º, 3º)."""
    pontuaram = [(valor, j) for valor, j in ranking if valor > 0]
    linhas: Linhas = []
    for indice, (valor, j) in enumerate(pontuaram):
        posicao = indice + 1 if indice == 0 or valor != pontuaram[indice - 1][0] else linhas[-1][0]
        linhas.append([posicao if isinstance(posicao, str) else f'{posicao}º', j.nome, valor])
    return linhas, [j.id for _, j in pontuaram]


def linhas_presentes(partida: Partida) -> Linhas:
    return [[p.numero, p.nome, *_quantidades(p)] for p in partida.presentes]


def linhas_disponiveis(jogadores: Sequence[Jogador], partida: Partida) -> Tuple[Linhas, List[str]]:
    """Jogadores do elenco que ainda não estão na lista de presentes."""
    livres = [j for j in jogadores if partida.presente(j.id) is None]
    return [[j.numero, j.nome, j.posicao] for j in livres], [j.id for j in livres]


def linhas_historico(partidas: Sequence[Partida], jogador_id: str, nome_do_clube: str) -> Linhas:
    linhas = []
    for p in _mais_recentes_primeiro(partidas):
        linhas.append([_data(p), p.local, placar(p, nome_do_clube), p.resultado, *_quantidades(p.presente(jogador_id))])
    return linhas


def saldo(campanha: Campanha) -> str:
    """Saldo de gols com sinal: '+3', '-2' ou '0'."""
    diferenca = campanha.gols_pro - campanha.gols_contra
    return f'{diferenca:+d}' if diferenca else '0'


def linhas_retrospecto(retrospecto: Sequence[Tuple[str, Campanha]]) -> Linhas:
    """Uma linha por adversário; o saldo de gols leva sinal (+3, -2, 0)."""
    return [
        [adversario, c.partidas, c.vitorias, c.empates, c.derrotas, c.gols_pro, c.gols_contra, saldo(c)]
        for adversario, c in retrospecto
    ]
