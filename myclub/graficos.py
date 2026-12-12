"""Dados dos gráficos, sem PySimpleGUI: o que cada barra mostra e a escala do eixo."""

import math
from collections import Counter
from datetime import date
from typing import List, Sequence, Tuple

from myclub.clube import SUFIXO_EXCLUIDO, Colocado
from myclub.entidades.partida import Partida


def escala(maximo: int) -> Tuple[int, List[int]]:
    """Topo do eixo e as marcas, em números inteiros "redondos" (passo 1, 2, 5, 10, 20, 25...)."""
    if maximo <= 0:
        return 1, [0, 1]
    for passo in (1, 2, 5, 10, 20, 25, 50, 100):
        if maximo / passo <= 6:
            break
    else:
        passo = 10 ** math.ceil(math.log10(maximo / 6))
    topo = math.ceil(maximo / passo) * passo
    if topo == maximo and passo == 1:
        topo += 1
    return topo, list(range(0, topo + 1, passo))


def gols_por_partida(partidas: Sequence[Partida]) -> Tuple[List[str], List[int], List[int]]:
    """(rótulos, gols do time, gols do adversário), da partida mais antiga para a mais nova.

    O rótulo é dd/mm numa temporada só e dd/mm/aa quando há mais de um ano. Duas partidas no
    mesmo dia ganham '(2)', '(3)'... a partir da segunda.
    """
    ordenadas = sorted((p for p in partidas if p.data), key=lambda p: p.data or date.min)
    formato = '%d/%m/%y' if len({p.data.year for p in ordenadas if p.data}) > 1 else '%d/%m'
    rotulos: List[str] = []
    vezes: Counter[str] = Counter()
    for p in ordenadas:
        rotulo = p.data.strftime(formato) if p.data else ''
        vezes[rotulo] += 1
        rotulos.append(f'{rotulo} ({vezes[rotulo]})' if vezes[rotulo] > 1 else rotulo)
    return (
        rotulos,
        [p.gols_pro for p in ordenadas],
        [p.gols_adversario for p in ordenadas],
    )


TAMANHO_DO_ROTULO = 20


def artilharia(ranking: Sequence[Tuple[int, Colocado]], limite: int = 8) -> List[Tuple[str, int]]:
    """Os `limite` maiores artilheiros, só quem marcou, com o nome cabendo no rótulo."""
    return [(encurtar(j.nome), gols) for gols, j in ranking if gols > 0][:limite]


def encurtar(nome: str, maximo: int = TAMANHO_DO_ROTULO) -> str:
    """Corta o nome com '…', sem perder o ' (saiu)' que separa um ex-jogador de um homônimo."""
    if len(nome) <= maximo:
        return nome
    sufixo = SUFIXO_EXCLUIDO if nome.endswith(SUFIXO_EXCLUIDO) else ''
    base = nome.removesuffix(sufixo)
    return base[: maximo - len(sufixo) - 1].rstrip() + '…' + sufixo
