from datetime import date

import pytest

from myclub.entidades.jogador import Jogador


def jogador_nascido_em(nascimento):
    return Jogador(nome='Fulano', numero='10', nascimento=nascimento, posicao='Meia')


@pytest.mark.parametrize(
    ('hoje', 'idade_esperada'),
    [
        (date(2026, 3, 14), 26),  # um dia antes do aniversário
        (date(2026, 3, 15), 27),  # no dia do aniversário
        (date(2026, 3, 16), 27),  # um dia depois
        (date(2026, 2, 28), 26),  # mês anterior
        (date(2026, 12, 1), 27),  # mês posterior
    ],
)
def test_idade_considera_dia_e_mes_do_aniversario(hoje, idade_esperada):
    jogador = jogador_nascido_em(date(1999, 3, 15))
    assert jogador.idade(hoje) == idade_esperada


def test_jogador_sobrevive_a_ida_e_volta_para_dicionario():
    jogador = jogador_nascido_em(date(1999, 3, 15))
    assert Jogador.de_dict(jogador.para_dict()) == jogador
