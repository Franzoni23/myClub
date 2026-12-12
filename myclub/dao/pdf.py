"""Gera relatórios em PDF com as fontes Unicode do aplicativo."""

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence, cast

from fpdf import FPDF
from fpdf.enums import MethodReturnValue
from fpdf.fonts import FontFace, TTFFont

from myclub.dao.base import arquivo_atomico, validar_destino

PASTA_FONTES = Path(__file__).resolve().parents[1] / 'fontes'
FONTE = 'DejaVu'
FONTE_CJK = 'NotoSansJP'
FONTE_EMOJI = 'NotoEmoji'
CINZA_TEXTO = (90, 98, 110)
LINHA_ALTERNADA = (243, 245, 248)
ALTURA_LINHA = 6
LINHAS_POR_LINHA_DA_TABELA = 20


@dataclass(frozen=True)
class Secao:
    titulo: str
    colunas: Sequence[str]
    linhas: Sequence[Sequence]
    larguras: Sequence[float] = ()  # proporção de cada coluna; vazio divide igual


def _rgb(cor: str):
    cor = cor.lstrip('#')
    return tuple(int(cor[i : i + 2], 16) for i in (0, 2, 4))


def _alinhamentos(secao: Secao):
    """Colunas de números ou de textos curtos (V, +3, 1º) ficam centralizadas; as outras, à esquerda."""
    return tuple(
        'CENTER' if all(len(str(linha[i])) <= 3 for linha in secao.linhas) else 'LEFT'
        for i in range(len(secao.colunas))
    )


def _glifos(pdf: FPDF) -> set[int]:
    principal = set(cast(TTFFont, pdf.fonts[FONTE.lower()]).cmap)
    negrito = set(cast(TTFFont, pdf.fonts[FONTE.lower() + 'B']).cmap)
    cjk = cast(TTFFont, pdf.fonts[FONTE_CJK.lower()]).cmap
    emoji = cast(TTFFont, pdf.fonts[FONTE_EMOJI.lower()]).cmap
    return (principal & negrito) | set(cjk) | set(emoji)


def _texto(valor, glifos: set[int]) -> str:
    """Mantém os caracteres suportados e torna os demais identificáveis no PDF."""
    return ''.join(
        c if ord(c) in glifos or c in '\n\t' else f'[U+{ord(c):04X}]'
        for c in str(valor).replace('\r\n', '\n').replace('\r', '\n')
    )


def _linhas_da_tabela(pdf: FPDF, secao: Secao, glifos: set[int]):
    """Divide células muito altas em linhas de continuação que cabem na página."""
    proporcoes = tuple(secao.larguras) or (1,) * len(secao.colunas)
    larguras = [pdf.epw * proporcao / sum(proporcoes) for proporcao in proporcoes]
    for linha in secao.linhas:
        celulas = [
            cast(
                list[str],
                pdf.multi_cell(
                    largura, ALTURA_LINHA, _texto(valor, glifos), dry_run=True, output=MethodReturnValue.LINES
                ),
            )
            for largura, valor in zip(larguras, linha, strict=True)
        ]
        for inicio in range(0, max(1, *(len(celula) for celula in celulas)), LINHAS_POR_LINHA_DA_TABELA):
            fim = inicio + LINHAS_POR_LINHA_DA_TABELA
            yield ['\n'.join(celula[inicio:fim]) for celula in celulas]


def gravar_pdf(
    arquivo, titulo: str, subtitulo: str, secoes: Sequence[Secao], cor: str, cor_do_texto: str, cor_dos_titulos: str
) -> Path:
    """Grava um PDF A4: faixa com o título na `cor` do clube e uma tabela por seção."""
    arquivo = validar_destino(arquivo, '.pdf')
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    pdf = FPDF(format='A4')
    pdf.add_font(FONTE, '', str(PASTA_FONTES / 'DejaVuSans.ttf'))
    pdf.add_font(FONTE, 'B', str(PASTA_FONTES / 'DejaVuSans-Bold.ttf'))
    pdf.add_font(FONTE_CJK, '', str(PASTA_FONTES / 'NotoSansJP.ttf'))
    pdf.add_font(FONTE_EMOJI, '', str(PASTA_FONTES / 'NotoEmoji.ttf'))
    pdf.set_fallback_fonts([FONTE_CJK, FONTE_EMOJI], exact_match=False)
    glifos = _glifos(pdf)
    pdf.set_title(f'{titulo} · {subtitulo}')
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_fill_color(*_rgb(cor))
    pdf.rect(0, 0, pdf.w, 8, style='F')
    pdf.set_text_color(*_rgb(cor_do_texto))
    pdf.set_xy(0, 8)
    margem = (0, round(pdf.l_margin + pdf.c_margin))
    pdf.set_font(FONTE, 'B', 20)
    pdf.multi_cell(
        w=pdf.w, h=8, text=_texto(titulo, glifos), align='L', padding=margem, fill=True, new_x='LEFT', new_y='NEXT'
    )
    pdf.set_font(FONTE, '', 10)
    pdf.multi_cell(
        w=pdf.w, h=5, text=_texto(subtitulo, glifos), align='L', padding=margem, fill=True, new_x='LEFT', new_y='NEXT'
    )
    pdf.rect(0, pdf.get_y(), pdf.w, 5, style='F')
    pdf.set_y(pdf.get_y() + 13)
    pdf.set_fill_color(255, 255, 255)

    cabecalho = FontFace(emphasis='BOLD', color=_rgb(cor_do_texto), fill_color=_rgb(cor))
    for secao in secoes:
        pdf.set_text_color(*_rgb(cor_dos_titulos))
        pdf.set_font(FONTE, 'B', 13)
        pdf.cell(text=_texto(secao.titulo, glifos), new_x='LMARGIN', new_y='NEXT')
        pdf.ln(2)
        pdf.set_text_color(30, 30, 30)
        pdf.set_font(FONTE, '', 9)
        if not secao.linhas:
            pdf.set_text_color(*CINZA_TEXTO)
            pdf.cell(text='Nada registrado.', new_x='LMARGIN', new_y='NEXT')
            pdf.ln(6)
            continue
        with pdf.table(
            col_widths=tuple(secao.larguras) or None,
            headings_style=cabecalho,
            cell_fill_color=LINHA_ALTERNADA,
            cell_fill_mode='ROWS',
            line_height=ALTURA_LINHA,
            borders_layout='NONE',
            text_align=_alinhamentos(secao),
        ) as tabela:
            tabela.row([_texto(coluna, glifos) for coluna in secao.colunas])
            for linha in _linhas_da_tabela(pdf, secao, glifos):
                tabela.row(linha)
        pdf.ln(6)
    with arquivo_atomico(arquivo) as temporario:
        pdf.output(str(temporario))
    return arquivo
