from __future__ import annotations

from dataclasses import asdict, dataclass

from myclub.entidades import validacao
from myclub.entidades.estatistica import CARTOES_AMARELOS, CARTOES_VERMELHOS, ESTATISTICAS


@dataclass(frozen=True)
class Presente:
    """Participação de um jogador em uma partida.

    Guarda número e nome do jogador, além do id, para o histórico continuar
    legível depois que o jogador for excluído do elenco. O número é o que ele
    usava na partida; o nome acompanha as alterações do jogador.
    """

    jogador_id: str
    numero: str
    nome: str
    gols: int = 0
    assistencias: int = 0
    cartoes_amarelos: int = 0
    cartoes_vermelhos: int = 0

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict) -> Presente:
        validacao.sem_campos_desconhecidos(dados, cls)
        numeros = {e.chave: validacao.inteiro(dados, e.chave, e.maximo, padrao=0) for e in ESTATISTICAS}
        if numeros[CARTOES_AMARELOS.chave] == CARTOES_AMARELOS.maximo:
            numeros[CARTOES_VERMELHOS.chave] = CARTOES_VERMELHOS.maximo
        return cls(
            jogador_id=validacao.texto(dados, 'jogador_id'),
            numero=validacao.numero_da_camisa(dados),
            nome=validacao.texto(dados, 'nome'),
            **numeros,
        )
