"""Desenha os gráficos da aba Gráficos num `sg.Graph` (coordenadas em pixels, origem embaixo à esquerda)."""

import math
from typing import List, Sequence, Tuple

from myclub.graficos import escala

from . import tema

COR_ADVERSARIO = '#9aa5b1'  # cinza neutro: o destaque fica com a cor do clube
MARGEM_ESQUERDA, MARGEM_BAIXO, MARGEM_TOPO, MARGEM_DIREITA = 40, 34, 40, 14


def _vazio(grafico, largura, altura, texto):
    grafico.draw_text(texto, (largura / 2, altura / 2), color=tema.TEXTO_SUAVE, font=tema.FONTE)


def _eixo_y(grafico, largura, altura, marcas, topo):
    area = altura - MARGEM_BAIXO - MARGEM_TOPO
    for marca in marcas:
        y = MARGEM_BAIXO + area * marca / topo
        grafico.draw_line((MARGEM_ESQUERDA, y), (largura - MARGEM_DIREITA, y), color=tema.BORDA)
        grafico.draw_text(
            str(marca), (MARGEM_ESQUERDA - 8, y), color=tema.TEXTO_SUAVE, font=tema.FONTE_PEQUENA, text_location='e'
        )
    return area


def _legenda(grafico, itens: Sequence[Tuple[str, str]], altura):
    x = MARGEM_ESQUERDA
    for texto, cor in itens:
        grafico.draw_rectangle((x, altura - 14), (x + 12, altura - 26), fill_color=cor, line_color=cor)
        grafico.draw_text(texto, (x + 18, altura - 20), color=tema.TEXTO, font=tema.FONTE_PEQUENA, text_location='w')
        x += 30 + 7 * len(texto)


def gols_por_partida(grafico, largura, altura, dados: Tuple[List[str], List[int], List[int]]):
    """Barras lado a lado: gols do time (cor do clube) e do adversário (cinza) em cada partida."""
    grafico.erase()
    rotulos, nossos, deles = dados
    if not rotulos:
        _vazio(grafico, largura, altura, 'Nenhuma partida nesta temporada.')
        return
    topo, marcas = escala(max(nossos + deles))
    area = _eixo_y(grafico, largura, altura, marcas, topo)
    _legenda(grafico, [('Time', tema.CORES.titulo), ('Adversário', COR_ADVERSARIO)], altura)
    faixa = (largura - MARGEM_ESQUERDA - MARGEM_DIREITA) / len(rotulos)
    barra = min(22.0, faixa * 0.36)
    espaco = min(2.0, faixa * 0.22)  # separa as duas barras dentro da faixa da partida
    mostrar_valores = len(rotulos) <= 20
    largura_rotulo = max(map(len, rotulos)) * 8 + 8
    a_cada = max(1, math.ceil(largura_rotulo / faixa))
    for i, (rotulo, nosso, dele) in enumerate(zip(rotulos, nossos, deles, strict=True)):
        centro = MARGEM_ESQUERDA + faixa * (i + 0.5)
        for valor, cor, x0 in (
            (nosso, tema.CORES.titulo, centro - barra - espaco / 2),
            (dele, COR_ADVERSARIO, centro + espaco / 2),
        ):
            y = MARGEM_BAIXO + area * valor / topo
            if valor:
                grafico.draw_rectangle((x0, MARGEM_BAIXO), (x0 + barra, y), fill_color=cor, line_color=cor)
            if mostrar_valores:
                grafico.draw_text(str(valor), (x0 + barra / 2, y + 9), color=tema.TEXTO, font=tema.FONTE_PEQUENA)
        if i % a_cada == 0:
            grafico.draw_text(rotulo, (centro, MARGEM_BAIXO - 14), color=tema.TEXTO_SUAVE, font=tema.FONTE_PEQUENA)


def artilharia(grafico, largura, altura, dados: List[Tuple[str, int]]):
    """Barras deitadas, do maior artilheiro para baixo, com o total na ponta."""
    grafico.erase()
    if not dados:
        _vazio(grafico, largura, altura, 'Ninguém marcou nesta temporada.')
        return
    maior = max(gols for _, gols in dados)
    linha = (altura - 20) / max(len(dados), 5)
    inicio_barra, fim = 150, largura - 40
    for i, (nome, gols) in enumerate(dados):
        y = altura - 10 - linha * (i + 0.5)
        grafico.draw_text(nome, (inicio_barra - 10, y), color=tema.TEXTO, font=tema.FONTE_PEQUENA, text_location='e')
        x = inicio_barra + (fim - inicio_barra) * gols / maior
        espessura = min(18, linha * 0.6)
        grafico.draw_rectangle(
            (inicio_barra, y - espessura / 2),
            (x, y + espessura / 2),
            fill_color=tema.CORES.titulo,
            line_color=tema.CORES.titulo,
        )
        grafico.draw_text(str(gols), (x + 8, y), color=tema.TEXTO, font=tema.FONTE_NEGRITO, text_location='w')
