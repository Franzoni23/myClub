from datetime import date

from myclub.entidades.jogador import Jogador
from myclub.entidades.partida import Partida
from myclub.entidades.presente import Presente
from myclub.graficos import artilharia, escala, gols_por_partida


def test_escala_arredonda_o_topo_e_marca_divisoes_inteiras():
    assert escala(0) == (1, [0, 1])
    assert escala(3) == (4, [0, 1, 2, 3, 4])
    assert escala(7) == (8, [0, 2, 4, 6, 8])
    assert escala(23) == (25, [0, 5, 10, 15, 20, 25])


def test_gols_por_partida_em_ordem_de_data():
    antiga = Partida(date(2025, 3, 2), 'Rival', 1, 'Casa', [Presente('j', '09', 'João', gols=2)])
    nova = Partida(date(2025, 4, 6), 'Outro', 3, 'Fora', gols_contra_do_adversario=1)
    assert gols_por_partida([nova, antiga]) == (['02/03', '06/04'], [2, 1], [1, 3])


def test_artilharia_mostra_os_maiores_e_ignora_quem_nao_marcou():
    joao = Jogador('João', '09', date(1999, 1, 1), 'Atacante', id='a')
    caio = Jogador('Caio', '07', date(1999, 1, 1), 'Meia', id='b')
    andre = Jogador('André', '11', date(1999, 1, 1), 'Atacante', id='c')
    assert artilharia([(5, joao), (3, caio), (0, andre)], limite=1) == [('João', 5)]
    assert artilharia([(5, joao), (3, caio), (0, andre)]) == [('João', 5), ('Caio', 3)]


def test_rotulos_levam_o_ano_quando_ha_mais_de_uma_temporada_e_numeram_o_mesmo_dia():
    partidas = [
        Partida(date(2025, 2, 1), 'A', 0, 'Casa'),
        Partida(date(2026, 2, 1), 'B', 0, 'Casa'),
        Partida(date(2026, 2, 1), 'C', 0, 'Fora'),
    ]
    assert gols_por_partida(partidas)[0] == ['01/02/25', '01/02/26', '01/02/26 (2)']
    assert gols_por_partida(partidas[1:])[0] == ['01/02', '01/02 (2)']


def test_rotulo_da_artilharia_mantem_o_saiu_no_nome_comprido():
    from myclub.graficos import encurtar

    assert encurtar('Caio') == 'Caio'
    curto = encurtar('Gabriel Henrique (saiu)')
    assert curto.endswith(' (saiu)') and len(curto) <= 20 and '…' in curto
    assert len(encurtar('João Pedro da Silva Santos')) == 20
