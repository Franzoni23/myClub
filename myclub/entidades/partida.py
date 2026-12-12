from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

from myclub.entidades import validacao
from myclub.entidades.elenco import PRINCIPAL, id_do_elenco
from myclub.entidades.identificador import novo_id
from myclub.entidades.presente import Presente
from myclub.erros import ErroValidacao

CASA, FORA = 'Casa', 'Fora'
VITORIA, EMPATE, DERROTA = 'V', 'E', 'D'
LOCAIS = (CASA, FORA)
FORMATO_DATA = '%d/%m/%Y'
MAXIMO_GOLS = 99  # do adversário e dos gols contra do adversário, por partida


@dataclass
class Partida:
    data: Optional[date]
    adversario: str
    gols_adversario: int
    local: str
    presentes: List[Presente] = field(default_factory=list)
    id: str = field(default_factory=novo_id)
    # Gols contra feitos pelo adversário: contam para o nosso time e não têm autor.
    gols_contra_do_adversario: int = 0
    # Nome do clube quando a partida foi registrada; vazio nas gravadas antes deste campo existir.
    nome_do_clube: str = ''
    elenco_id: str = PRINCIPAL.id

    @property
    def gols_pro(self) -> int:
        """Gols do nosso time: os dos presentes mais os gols contra do adversário."""
        return sum(presente.gols for presente in self.presentes) + self.gols_contra_do_adversario

    @property
    def resultado(self) -> str:
        """VITORIA, EMPATE ou DERROTA do nosso time."""
        if self.gols_pro > self.gols_adversario:
            return VITORIA
        return EMPATE if self.gols_pro == self.gols_adversario else DERROTA

    def presente(self, jogador_id: str) -> Optional[Presente]:
        return next((p for p in self.presentes if p.jogador_id == jogador_id), None)

    def adicionar_presente(self, presente: Presente) -> None:
        if self.presente(presente.jogador_id):
            raise ErroValidacao(f'{presente.nome} já está na lista de presentes.')
        self.presentes.append(presente)

    def retirar_presente(self, jogador_id: str) -> None:
        self.presentes = [p for p in self.presentes if p.jogador_id != jogador_id]

    def resumo(self, estatistica: str) -> str:
        """Ex.: resumo('gols') -> 'Fulano(2), Ciclano(1)'."""
        return ', '.join(f'{p.nome}({getattr(p, estatistica)})' for p in self.presentes if getattr(p, estatistica) > 0)

    def para_dict(self) -> dict:
        dados = {
            'id': self.id,
            'data': self.data.isoformat() if self.data else None,
            'adversario': self.adversario,
            'gols_adversario': self.gols_adversario,
            'local': self.local,
            'gols_contra_do_adversario': self.gols_contra_do_adversario,
            'nome_do_clube': self.nome_do_clube,
            'presentes': [p.para_dict() for p in self.presentes],
        }
        if self.elenco_id != PRINCIPAL.id:
            dados['elenco_id'] = self.elenco_id
        return dados

    @classmethod
    def de_dict(cls, dados: dict) -> Partida:
        if not isinstance(dados['presentes'], list):
            raise ValueError('presentes precisa ser uma lista')
        presentes = [Presente.de_dict(p) for p in dados['presentes']]
        if len({p.jogador_id for p in presentes}) != len(presentes):
            raise ValueError('jogador repetido na lista de presentes')
        gols = sum(p.gols for p in presentes)
        if sum(p.assistencias for p in presentes) > gols:
            raise ValueError(
                f'Há mais assistências que gols dos jogadores ({gols}). Gol contra do adversário não tem assistência.'
            )
        return cls(
            id=validacao.texto(dados, 'id'),
            data=validacao.data_iso(dados, 'data') if dados['data'] is not None else None,
            adversario=validacao.texto(dados, 'adversario'),
            gols_adversario=validacao.inteiro(dados, 'gols_adversario', MAXIMO_GOLS),
            local=validacao.um_de(dados, 'local', LOCAIS),
            presentes=presentes,
            gols_contra_do_adversario=validacao.inteiro(dados, 'gols_contra_do_adversario', MAXIMO_GOLS, padrao=0),
            nome_do_clube=validacao.texto(dados, 'nome_do_clube', vazio=True) if 'nome_do_clube' in dados else '',
            elenco_id=id_do_elenco(dados),
        )
