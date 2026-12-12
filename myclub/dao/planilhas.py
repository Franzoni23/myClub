"""Planilhas CSV que abrem direto no Excel em português.

Usa ';' como separador e grava a marca BOM do UTF-8 para o Excel acertar os acentos.
Textos que o Excel leria como fórmula (começando com =, +, - ou @) ganham um apóstrofo na frente.
"""

import csv
import re
import unicodedata
from pathlib import Path
from typing import Sequence

INICIO_DE_FORMULA = ('=', '+', '-', '@', '\t', '\r', '\n')
NUMERO = re.compile(r'[+-]?[0-9]+([.,][0-9]+)?')


class TextoNoExcel(str):
    """Texto que o Excel converteria em número, como a camisa '07' (viraria 7).

    Vai gravado como ="07", a forma que o Excel entende como texto fixo. É o único caso em
    que a planilha leva uma fórmula, e o conteúdo vem do app, não do que o usuário digitou.
    """


def _celula(valor):
    """Evita que um nome como '=HYPERLINK(...)' vire fórmula ao abrir no Excel."""
    if isinstance(valor, TextoNoExcel):
        return '="' + valor.replace('"', '""') + '"'
    if isinstance(valor, str) and not NUMERO.fullmatch(valor):
        normalizado = unicodedata.normalize('NFKC', valor).lstrip()
        if valor.startswith(INICIO_DE_FORMULA) or normalizado.startswith(INICIO_DE_FORMULA):
            return "'" + valor
    return valor


def gravar_csv(arquivo, colunas: Sequence[str], linhas: Sequence[Sequence]) -> Path:
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open('w', encoding='utf-8-sig', newline='') as f:
        escritor = csv.writer(f, delimiter=';')
        escritor.writerow([_celula(c) for c in colunas])
        escritor.writerows([_celula(c) for c in linha] for linha in linhas)
    return arquivo
