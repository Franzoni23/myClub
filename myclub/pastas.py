"""Onde ficam os dados do app."""

import os
import sys
from pathlib import Path
from typing import Mapping, Optional

NOME_DO_APP = 'myClub'


def pasta_de_dados(
    *,
    empacotado: Optional[bool] = None,
    plataforma: Optional[str] = None,
    ambiente: Optional[Mapping[str, str]] = None,
    codigo: Optional[Path] = None,
    casa: Optional[Path] = None,
) -> Path:
    """Pela pasta `dados/` do projeto quando roda pelo código; na pasta de dados do usuário no executável.

    O executável não grava ao lado de si mesmo porque pode estar numa pasta protegida
    (como Arquivos de Programas) e porque o PyInstaller --onefile roda de uma pasta temporária.
    Os parâmetros existem para os testes; o padrão é o sistema atual.
    """
    empacotado = getattr(sys, 'frozen', False) if empacotado is None else empacotado
    plataforma = sys.platform if plataforma is None else plataforma
    ambiente = os.environ if ambiente is None else ambiente
    codigo = Path(__file__).resolve().parents[1] if codigo is None else codigo
    casa = Path.home() if casa is None else casa

    if not empacotado:
        return codigo / 'dados'
    if plataforma == 'win32':
        base = Path(ambiente['APPDATA']) if ambiente.get('APPDATA') else casa / 'AppData' / 'Roaming'
    elif plataforma == 'darwin':
        base = casa / 'Library' / 'Application Support'
    else:
        base = Path(ambiente['XDG_DATA_HOME']) if ambiente.get('XDG_DATA_HOME') else casa / '.local' / 'share'
    return base / NOME_DO_APP
