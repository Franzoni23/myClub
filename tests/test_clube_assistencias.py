import pytest

from myclub.entidades.presente import Presente
from myclub.erros import ErroValidacao
from tests.test_clube_partidas import elenco, id_de, registrar  # noqa: F401


def test_assistencias_somam_nas_estatisticas_e_no_ranking(elenco):  # noqa: F811
    registrar(elenco, '04/10/2025', {'09': {'gols': 2}, '05': {'assistencias': 2}})
    registrar(elenco, '11/10/2025', {'09': {'gols': 1, 'assistencias': 0}, '05': {'gols': 1, 'assistencias': 1}})
    volante = id_de(elenco, '05')
    assert elenco.estatisticas(volante).assistencias == 3
    valor, jogador = elenco.ranking('assistencias')[0]
    assert (valor, jogador.id) == (3, volante)


def test_nao_ha_mais_assistencias_que_gols_dos_jogadores(elenco):  # noqa: F811
    with pytest.raises(ErroValidacao, match='assistências'):
        registrar(elenco, '04/10/2025', {'09': {'gols': 1}, '05': {'assistencias': 2}})


def test_gol_contra_do_adversario_nao_tem_assistencia(elenco):  # noqa: F811
    partida = elenco.nova_partida()
    elenco.adicionar_presente(partida, id_de(elenco, '05'), assistencias=1)
    with pytest.raises(ErroValidacao, match='assistências'):
        elenco.salvar_partida(
            partida,
            data='04/10/2025',
            adversario='Rival',
            gols_adversario='0',
            local='Casa',
            gols_contra_do_adversario='1',
        )


def test_presente_gravado_antes_das_assistencias_carrega_com_zero():
    antigo = {
        'jogador_id': 'j1',
        'numero': '09',
        'nome': 'Fulano',
        'gols': 1,
        'cartoes_amarelos': 0,
        'cartoes_vermelhos': 0,
    }
    assert Presente.de_dict(antigo).assistencias == 0
