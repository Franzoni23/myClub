import pytest

from tests.test_clube_partidas import registrar


@pytest.fixture
def jogos(clube):
    clube.cadastrar_jogador('Artilheiro', '09', '01/01/2000', 'Atacante')
    registrar(clube, '04/10/2024', {'09': {'gols': 3}}, adversario='Vila Nova', gols_adversario='0')
    registrar(clube, '11/10/2025', {'09': {'gols': 1}}, adversario='vila nova', gols_adversario='2')
    registrar(clube, '18/10/2025', {'09': {'gols': 2}}, adversario='Real Serrano', gols_adversario='2')
    return clube


def test_retrospecto_soma_a_campanha_contra_cada_adversario(jogos):
    retrospecto = dict(jogos.retrospecto())
    vila = retrospecto['Vila Nova']
    assert (vila.partidas, vila.vitorias, vila.empates, vila.derrotas) == (2, 1, 0, 1)
    assert (vila.gols_pro, vila.gols_contra) == (4, 2)
    assert retrospecto['Real Serrano'].empates == 1


def test_retrospecto_vem_de_quem_mais_enfrentamos_para_quem_menos(jogos):
    assert [nome for nome, _ in jogos.retrospecto()] == ['Vila Nova', 'Real Serrano']


def test_retrospecto_de_uma_temporada(jogos):
    retrospecto = dict(jogos.retrospecto(temporada=2025))
    assert retrospecto['Vila Nova'].partidas == 1
    assert retrospecto['Vila Nova'].derrotas == 1


def test_sem_partidas_nao_ha_retrospecto(clube):
    assert clube.retrospecto() == []


def test_retrospecto_junta_nomes_que_so_mudam_no_acento(clube):
    registrar(clube, '04/10/2024', {}, adversario='Grêmio', gols_adversario='0')
    registrar(clube, '11/10/2025', {}, adversario='Gremio', gols_adversario='2')
    [(adversario, campanha)] = clube.retrospecto()
    assert (adversario, campanha.partidas) == ('Gremio', 2)  # nome da partida mais recente
