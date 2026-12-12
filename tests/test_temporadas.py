import pytest

from tests.test_clube_partidas import id_de, registrar


@pytest.fixture
def duas_temporadas(clube):
    clube.cadastrar_jogador('Artilheiro', '09', '01/01/2000', 'Atacante')
    registrar(clube, '04/10/2024', {'09': {'gols': 3}}, gols_adversario='0')
    registrar(clube, '11/10/2025', {'09': {'gols': 1, 'cartoes_amarelos': 1}}, gols_adversario='2')
    registrar(clube, '18/10/2025', {'09': {'gols': 2}}, gols_adversario='2')
    return clube


def test_temporadas_sao_os_anos_com_partida_do_mais_novo_para_o_mais_velho(duas_temporadas):
    assert duas_temporadas.temporadas() == [2025, 2024]


def test_sem_partidas_nao_ha_temporadas(clube):
    assert clube.temporadas() == []


def test_estatisticas_e_ranking_de_uma_temporada(duas_temporadas):
    artilheiro = id_de(duas_temporadas, '09')
    assert duas_temporadas.estatisticas(artilheiro).gols == 6
    assert duas_temporadas.estatisticas(artilheiro, temporada=2025).gols == 3
    assert duas_temporadas.estatisticas(artilheiro, temporada=2025).partidas == 2
    assert duas_temporadas.ranking('gols', temporada=2024)[0][0] == 3


def test_campanha_e_partidas_de_uma_temporada(duas_temporadas):
    campanha = duas_temporadas.campanha(temporada=2025)
    assert (campanha.partidas, campanha.vitorias, campanha.empates, campanha.derrotas) == (2, 0, 1, 1)
    assert [p.data.year for p in duas_temporadas.partidas(temporada=2024)] == [2024]
    artilheiro = id_de(duas_temporadas, '09')
    assert len(duas_temporadas.partidas(artilheiro, com_estatistica='cartoes_amarelos', temporada=2025)) == 1
