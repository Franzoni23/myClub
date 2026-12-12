from __future__ import annotations

from dataclasses import dataclass

from myclub.entidades import validacao
from myclub.entidades.elenco import PRINCIPAL, Elenco, nome_comparavel

# Nomes possíveis do arquivo do escudo dentro da pasta de dados; vazio quando não há escudo.
ARQUIVOS_DE_ESCUDO = ('escudo.png', 'escudo.gif')


@dataclass(frozen=True)
class Identidade:
    """Nome, cores e escudo do clube, usados no topo da janela, nas tabelas e nos placares."""

    nome: str = 'Clube Exemplo'
    cor_principal: str = '#0f2340'
    cor_destaque: str = '#c8102e'
    escudo: str = ''  # um de ARQUIVOS_DE_ESCUDO, ou vazio se não houver
    elencos: tuple[Elenco, ...] = ()

    def para_dict(self) -> dict:
        dados: dict = {
            'nome': self.nome,
            'cor_principal': self.cor_principal,
            'cor_destaque': self.cor_destaque,
            'escudo': self.escudo,
        }
        if self.elencos:
            dados['elencos'] = [elenco.para_dict() for elenco in self.elencos]
        return dados

    @classmethod
    def de_dict(cls, dados: dict) -> Identidade:
        """Confere os campos: um `clube.json` de um backup não pode trazer uma cor que não é cor
        nem apontar o escudo para um arquivo fora da pasta de dados."""
        validacao.sem_campos_desconhecidos(dados, cls)
        completos = {**cls().para_dict(), **dados}
        validacao.texto(completos, 'nome')
        validacao.cor(completos, 'cor_principal')
        validacao.cor(completos, 'cor_destaque')
        validacao.um_de(completos, 'escudo', ('', *ARQUIVOS_DE_ESCUDO))
        lista = completos.pop('elencos', [])
        if not isinstance(lista, list):
            raise ValueError('elencos precisa ser uma lista')
        extras = tuple(Elenco.de_dict(elenco) for elenco in lista)
        elencos = (PRINCIPAL, *extras)
        if len({elenco.id for elenco in elencos}) != len(elencos):
            raise ValueError('identificador de elenco repetido')
        if len({nome_comparavel(elenco.nome) for elenco in elencos}) != len(elencos):
            raise ValueError('nome de elenco repetido')
        return cls(**completos, elencos=extras)
