from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from myclub.entidades import validacao
from myclub.entidades.elenco import PRINCIPAL, id_do_elenco
from myclub.entidades.identificador import novo_id

POSICOES = ('Goleiro', 'Lateral', 'Zagueiro', 'Volante', 'Meia', 'Atacante')


@dataclass(frozen=True)
class Jogador:
    """Jogador do elenco.

    O `id` não muda nunca. O número da camisa ('01' a '99') pode mudar, e um
    número de um jogador excluído pode ser usado por outro.
    """

    nome: str
    numero: str
    nascimento: date
    posicao: str
    id: str = field(default_factory=novo_id)
    elenco_id: str = PRINCIPAL.id

    def idade(self, hoje: Optional[date] = None) -> int:
        hoje = hoje or date.today()
        ja_fez_aniversario = (hoje.month, hoje.day) >= (self.nascimento.month, self.nascimento.day)
        return hoje.year - self.nascimento.year - (0 if ja_fez_aniversario else 1)

    def para_dict(self) -> dict:
        dados = {
            'id': self.id,
            'nome': self.nome,
            'numero': self.numero,
            'nascimento': self.nascimento.isoformat(),
            'posicao': self.posicao,
        }
        if self.elenco_id != PRINCIPAL.id:
            dados['elenco_id'] = self.elenco_id
        return dados

    @classmethod
    def de_dict(cls, dados: dict) -> Jogador:
        return cls(
            id=validacao.texto(dados, 'id'),
            nome=validacao.texto(dados, 'nome'),
            numero=validacao.numero_da_camisa(dados),
            nascimento=validacao.data_iso(dados, 'nascimento'),
            posicao=validacao.um_de(dados, 'posicao', POSICOES),
            elenco_id=id_do_elenco(dados),
        )
