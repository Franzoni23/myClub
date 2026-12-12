from datetime import date

import pytest

from myclub.entidades.partida import Partida
from myclub.entidades.presente import Presente
from myclub.erros import ErroValidacao


def partida_vazia():
    return Partida(data=date(2020, 10, 4), adversario='Rival', gols_adversario=1, local='Casa')


def test_placar_do_time_e_a_soma_dos_gols_dos_presentes():
    partida = partida_vazia()
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2))
    partida.adicionar_presente(Presente('j10', '10', 'Meia', gols=1, cartoes_amarelos=1))
    assert partida.gols_pro == 3


def test_nao_adiciona_o_mesmo_jogador_duas_vezes():
    partida = partida_vazia()
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2))
    with pytest.raises(ErroValidacao):
        partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=5))
    assert partida.gols_pro == 2


def test_retirar_presente_desconta_os_gols_dele():
    partida = partida_vazia()
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2))
    partida.adicionar_presente(Presente('j10', '10', 'Meia', gols=1))
    partida.retirar_presente('j09')
    assert [p.jogador_id for p in partida.presentes] == ['j10']
    assert partida.gols_pro == 1


def test_resumos_de_gols_e_cartoes():
    partida = partida_vazia()
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2, cartoes_vermelhos=1))
    partida.adicionar_presente(Presente('j10', '10', 'Meia', cartoes_amarelos=1))
    assert partida.resumo('gols') == 'Atacante(2)'
    assert partida.resumo('cartoes_amarelos') == 'Meia(1)'
    assert partida.resumo('cartoes_vermelhos') == 'Atacante(1)'


def test_partida_sobrevive_a_ida_e_volta_para_dicionario():
    partida = partida_vazia()
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2))
    assert Partida.de_dict(partida.para_dict()) == partida


@pytest.mark.parametrize(('gols_pro', 'gols_adversario', 'resultado'), [(2, 1, 'V'), (1, 1, 'E'), (0, 3, 'D')])
def test_resultado_do_ponto_de_vista_do_time(gols_pro, gols_adversario, resultado):
    partida = Partida(date(2020, 10, 4), 'Rival', gols_adversario, 'Fora')
    if gols_pro:
        partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=gols_pro))
    assert partida.resultado == resultado


def test_gol_contra_do_adversario_conta_no_placar_do_time_sem_autor():
    partida = partida_vazia()
    partida.gols_contra_do_adversario = 1
    partida.adicionar_presente(Presente('j09', '09', 'Atacante', gols=2))
    assert partida.gols_pro == 3
    assert partida.resumo('gols') == 'Atacante(2)'


def test_partida_gravada_antes_do_gol_contra_existir_abre_com_zero():
    dados = partida_vazia().para_dict()
    del dados['gols_contra_do_adversario']
    assert Partida.de_dict(dados).gols_contra_do_adversario == 0
