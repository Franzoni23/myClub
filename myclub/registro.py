"""Registro de erros inesperados num arquivo de log na pasta de dados."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

NOME_DO_ARQUIVO = 'myclub.log'
log = logging.getLogger('myclub')


def configurar_registro(pasta) -> Path:
    """Grava o log em `pasta/myclub.log`, guardando no máximo 3 arquivos de 1 MB."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / NOME_DO_ARQUIVO
    for manipulador in list(log.handlers):
        log.removeHandler(manipulador)
        manipulador.close()
    manipulador = RotatingFileHandler(arquivo, maxBytes=1024 * 1024, backupCount=2, encoding='utf-8')
    manipulador.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    log.addHandler(manipulador)
    log.setLevel(logging.INFO)
    return arquivo


def tratar_erro_inesperado(erro: BaseException, arquivo_log: Path, avisar: Callable[[str], object]) -> None:
    """Grava o erro completo no log e mostra ao usuário uma mensagem curta com o caminho do log."""
    log.error('Erro inesperado', exc_info=(type(erro), erro, erro.__traceback__))
    for manipulador in log.handlers:
        manipulador.flush()
    avisar(
        'Aconteceu um erro inesperado e o myClub precisa fechar.\n'
        'Os dados já salvos não foram perdidos.\n\n'
        f'Detalhes do erro: {arquivo_log}'
    )
