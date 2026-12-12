"""Identificadores fixos dos elencos que pertencem ao mesmo clube."""

import re
import unicodedata
from dataclasses import dataclass

from myclub.entidades import validacao

LIMITE_NOME_ELENCO = 40
ID_ELENCO = re.compile(r'[0-9a-f]{32}')


def nome_comparavel(nome: str) -> str:
    return unicodedata.normalize('NFKC', nome).casefold()


@dataclass(frozen=True)
class Elenco:
    id: str
    nome: str

    def para_dict(self) -> dict[str, str]:
        return {'id': self.id, 'nome': self.nome}

    @classmethod
    def de_dict(cls, dados: dict) -> 'Elenco':
        validacao.sem_campos_desconhecidos(dados, cls)
        identificador = validacao.texto(dados, 'id')
        if not ID_ELENCO.fullmatch(identificador):
            raise ValueError('identificador de elenco inválido')
        return cls(identificador, validar_nome(validacao.texto(dados, 'nome')))

    def destino_exportacao(self) -> str:
        """Nome de pasta seguro e estável, mesmo para elencos com nomes parecidos."""
        ascii_nome = unicodedata.normalize('NFKD', self.nome).encode('ascii', 'ignore').decode().lower()
        nome = re.sub(r'[^a-z0-9]+', '-', ascii_nome).strip('-')
        return f'elenco-{nome or "equipe"}-{self.id}'


PRINCIPAL = Elenco('principal', 'Principal')


def validar_nome(nome: str) -> str:
    nome = ' '.join(nome.split())
    if not nome or len(nome) > LIMITE_NOME_ELENCO:
        raise ValueError(f'Use de 1 a {LIMITE_NOME_ELENCO} caracteres no nome do elenco.')
    if '\x00' in nome:
        raise ValueError('O nome do elenco contém caracteres inválidos.')
    return validacao.texto({'nome': nome}, 'nome')


def id_do_elenco(dados: dict) -> str:
    if 'elenco_id' in dados:
        return validacao.texto(dados, 'elenco_id')
    return PRINCIPAL.id
