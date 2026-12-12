"""Impede duas cópias do app abertas na mesma pasta de dados.

Cada cópia guarda o elenco e as partidas em memória e regrava o arquivo inteiro a cada
mudança, então a segunda apagaria o que a primeira gravou. A trava é do sistema
operacional: ela some sozinha quando o app fecha, mesmo se ele fechar por um erro.
"""

import errno
import sys
from pathlib import Path
from typing import IO

NOME_DO_ARQUIVO = '.myclub.trava'
# O que o sistema responde quando outro processo já tem a trava. Qualquer outro erro (pasta
# de rede que não aceita travas, por exemplo) não quer dizer que o app está aberto.
JA_TRAVADO = {errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES, errno.EDEADLK}


class AppJaAberto(RuntimeError):
    """Outra cópia do myClub já está usando esta pasta de dados."""


def travar(pasta) -> IO:
    """Trava a pasta de dados e devolve o arquivo da trava, que precisa ficar aberto enquanto o app roda."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = (pasta / NOME_DO_ARQUIVO).open('a+b')
    try:
        _trancar(arquivo)
    except OSError as erro:
        arquivo.close()
        if erro.errno in JA_TRAVADO:
            raise AppJaAberto(f'O myClub já está aberto usando a pasta {pasta}.') from None
        raise
    return arquivo


def _trancar(arquivo: IO) -> None:
    arquivo.seek(0)
    if sys.platform == 'win32':
        import msvcrt

        msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
