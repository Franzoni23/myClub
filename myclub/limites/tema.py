"""Identidade visual: cores, fontes e componentes reutilizados por todas as telas.

As cores vêm da identidade do clube (aba "Clube"). `aplicar()` recalcula a
paleta e precisa ser chamada antes de montar as janelas; os componentes leem
as cores deste módulo na hora em que são criados.
"""

import math
import sys
from pathlib import Path
from typing import Optional

import PySimpleGUI as sg

from myclub.cores import BRANCO, FUNDO_CLARO, TEXTO_ESCURO, Paleta, paleta, texto_sobre
from myclub.entidades.identidade import Identidade
from myclub.imagens import tamanho_imagem

ICONE = str(Path(__file__).resolve().parents[2] / 'icon.ico')

# Cores fixas
FUNDO = FUNDO_CLARO
TEXTO = TEXTO_ESCURO
TEXTO_SUAVE = '#6b7785'
BORDA = '#d9dee5'
LINHA_ALTERNADA = '#f7f9fb'
ERRO = '#b42318'

# Cores e escudo do clube, definidos por aplicar()
CORES: Paleta = paleta(Identidade().cor_principal, Identidade().cor_destaque)
ESCUDO: Optional[str] = None  # caminho do escudo, se houver
EVENTO_ENTER_TABELA = '+ENTER+'

# O Tk usa a fonte padrão do sistema se a família não existir.
FAMILIA = {'win32': 'Segoe UI', 'darwin': 'Helvetica Neue'}.get(sys.platform, 'DejaVu Sans')
FONTE = (FAMILIA, 11)
FONTE_PEQUENA = (FAMILIA, 9)
FONTE_NEGRITO = (FAMILIA, 11, 'bold')
FONTE_TITULO = (FAMILIA, 20, 'bold')
FONTE_SECAO = (FAMILIA, 13, 'bold')
FONTE_NUMERO = (FAMILIA, 18, 'bold')


def aplicar(identidade: Optional[Identidade] = None, escudo=None):
    """Calcula as cores a partir da identidade do clube e configura o PySimpleGUI."""
    global CORES, ESCUDO

    identidade = identidade or Identidade()
    CORES = paleta(identidade.cor_principal, identidade.cor_destaque)
    ESCUDO = str(escudo) if escudo else None  # já conferido por Clube.caminho_escudo

    sg.theme_add_new(
        'MyClub',
        {
            'BACKGROUND': FUNDO,
            'TEXT': TEXTO,
            'INPUT': BRANCO,
            'TEXT_INPUT': TEXTO,
            'SCROLL': '#c5ccd6',
            'BUTTON': (CORES.texto_sobre_principal, CORES.principal),
            'PROGRESS': (CORES.destaque, BORDA),
            'BORDER': 1,
            'SLIDER_DEPTH': 0,
            'PROGRESS_DEPTH': 0,
        },
    )
    sg.theme('MyClub')
    sg.set_options(
        font=FONTE,
        icon=ESCUDO or ICONE,
        element_padding=(6, 4),
        dpi_awareness=True,
        sbar_trough_color=FUNDO,
        sbar_background_color='#c5ccd6',
        sbar_arrow_color=CORES.titulo,
        sbar_frame_color=FUNDO,
        sbar_relief=sg.RELIEF_FLAT,
    )


# --------------------------------------------------------------- componentes


def botao(texto, chave, estilo='primario', **opcoes):
    cores, cores_mouse = {
        'primario': (
            (CORES.texto_sobre_destaque, CORES.destaque),
            (texto_sobre(CORES.destaque_escuro), CORES.destaque_escuro),
        ),
        'secundario': ((CORES.titulo, BRANCO), (CORES.texto_selecionado, CORES.selecionado)),
        'perigo': ((ERRO, BRANCO), (BRANCO, ERRO)),
    }[estilo]
    return sg.Button(
        texto,
        key=chave,
        button_color=cores,
        mouseover_colors=cores_mouse,
        font=FONTE_NEGRITO,
        border_width=0,
        pad=(4, 4),
        **opcoes,
    )


def tabela(chave, colunas, larguras, alinhamento, linhas=15, **opcoes):
    """Tabela com o visual do app.

    `alinhamento` tem uma letra por coluna: 'l' (esquerda), 'c' (centro) ou 'r'.
    Clicar no título de uma coluna ou numa linha gera eventos de clique, e dois
    cliques (ou Enter) geram o evento com a chave da tabela.
    """
    return sg.Table(
        values=[],
        headings=colunas,
        key=chave,
        auto_size_columns=False,
        col_widths=larguras,
        cols_justification=list(alinhamento),
        num_rows=linhas,
        justification='left',
        row_height=28,
        font=FONTE,
        background_color=BRANCO,
        text_color=TEXTO,
        alternating_row_color=LINHA_ALTERNADA,
        header_background_color=CORES.principal,
        header_text_color=CORES.texto_sobre_principal,
        header_font=FONTE_NEGRITO,
        header_relief=sg.RELIEF_FLAT,
        selected_row_colors=(CORES.texto_selecionado, CORES.selecionado),
        select_mode=sg.TABLE_SELECT_MODE_BROWSE,
        enable_click_events=True,
        bind_return_key=True,
        vertical_scroll_only=True,
        border_width=0,
        **opcoes,
    )


def imagem_escudo(caminho, lado=56, **opcoes):
    """Escudo reduzido para caber num quadrado de `lado` pixels."""
    try:
        largura, altura = tamanho_imagem(caminho)
    except (OSError, ValueError):
        return sg.Text('', **opcoes)
    return sg.Image(filename=str(caminho), subsample=max(1, math.ceil(max(largura, altura) / lado)), **opcoes)


def titulo_secao(texto, chave=None):
    return sg.Text(texto, key=chave, font=FONTE_SECAO, text_color=CORES.titulo, pad=(4, (10, 4)))


def dica(texto):
    return sg.Text(texto, font=FONTE_PEQUENA, text_color=TEXTO_SUAVE)


def rotulo(texto):
    return sg.Text(texto, font=FONTE_PEQUENA, text_color=TEXTO_SUAVE, pad=(4, (6, 0)))


def mensagem_erro(chave='erro'):
    return sg.Text('', key=chave, text_color=ERRO, font=FONTE_NEGRITO, expand_x=True)


def janela(titulo, layout, **opcoes):
    return sg.Window(f'myClub · {titulo}', layout, finalize=True, **opcoes)
