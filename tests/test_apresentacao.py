from datetime import date

from myclub.apresentacao import (
    linhas_disponiveis,
    linhas_elenco,
    linhas_historico,
    linhas_partidas,
    linhas_presentes,
    linhas_ranking,
    ordenar,
    texto_contagem_elenco,
)
from myclub.clube import Estatisticas
from myclub.entidades.jogador import Jogador
from myclub.entidades.partida import Partida
from myclub.entidades.presente import Presente

HOJE = date(2020, 10, 11)
JOAO = Jogador('João da Silva', '09', date(1999, 3, 15), 'Atacante', id='j09')
ANDRE = Jogador('André Ávila', '01', date(1990, 1, 1), 'Goleiro', id='j01')
TOTAIS = {'j09': Estatisticas(partidas=12, gols=7, cartoes_amarelos=1)}


def partida(dia, local='Casa', gols_adversario=1, presentes=()):
    return Partida(date(2020, 10, dia), 'Vila Nova', gols_adversario, local, list(presentes), id=f'p{dia}')


def test_linhas_do_elenco_com_estatisticas():
    linhas, ids = linhas_elenco([ANDRE, JOAO], TOTAIS, hoje=HOJE)
    assert linhas == [
        ['01', 'André Ávila', 30, 'Goleiro', 0, 0, 0, 0, 0],
        ['09', 'João da Silva', 21, 'Atacante', 12, 7, 0, 1, 0],
    ]
    assert ids == ['j01', 'j09']


def test_busca_ignora_acentos_maiusculas_e_aceita_numero():
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, busca='JOAO')[1] == ['j09']
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, busca='avila')[1] == ['j01']
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, busca='09')[1] == ['j09']
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, busca='9')[1] == ['j09']


def test_filtro_por_posicao():
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, posicao='Goleiro')[1] == ['j01']
    assert linhas_elenco([ANDRE, JOAO], TOTAIS, HOJE, posicao='Todas')[1] == ['j01', 'j09']


def test_ordenar_por_coluna_numerica_e_por_texto():
    linhas, ids = linhas_elenco([ANDRE, JOAO], TOTAIS, hoje=HOJE)
    assert ordenar(linhas, ids, coluna=5, crescente=False)[1] == ['j09', 'j01']
    assert ordenar(linhas, ids, coluna=1, crescente=True)[1] == ['j01', 'j09']


def test_ordenar_por_posicao_segue_a_ordem_do_campo_e_nao_a_alfabetica():
    meia = Jogador('Caio Henrique', '07', date(1995, 5, 5), 'Meia', id='j07')
    linhas, ids = linhas_elenco([JOAO, meia, ANDRE], TOTAIS, hoje=HOJE)
    assert ordenar(linhas, ids, coluna=3, crescente=True)[1] == ['j01', 'j07', 'j09']
    assert ordenar(linhas, ids, coluna=3, crescente=False)[1] == ['j09', 'j07', 'j01']


def test_contagem_do_elenco_com_e_sem_filtro():
    assert texto_contagem_elenco(12, 12) == '12 jogadores'
    assert texto_contagem_elenco(1, 1) == '1 jogador'
    assert texto_contagem_elenco(3, 12) == '3 de 12 jogadores'
    assert texto_contagem_elenco(0, 0) == 'Nenhum jogador cadastrado'


def test_partidas_mais_recentes_primeiro_com_placar_do_ponto_de_vista_do_mando():
    casa = partida(4, presentes=[Presente('j09', '09', 'João da Silva', gols=2)])
    fora = partida(11, local='Fora', gols_adversario=3)
    linhas, ids = linhas_partidas([casa, fora], 'Clube Exemplo')
    assert ids == ['p11', 'p4']
    assert linhas == [
        ['11/10/2020', 'Fora', 'Vila Nova 3 x 0 Clube Exemplo', 'D', ''],
        ['04/10/2020', 'Casa', 'Clube Exemplo 2 x 1 Vila Nova', 'V', 'João da Silva(2)'],
    ]


def test_ranking_mostra_so_quem_pontuou():
    assert linhas_ranking([(7, JOAO), (0, ANDRE)]) == ([['1º', 'João da Silva', 7]], ['j09'])


def test_ranking_empatados_dividem_a_posicao():
    caio = Jogador('Caio', '07', date(2000, 1, 1), 'Meia', id='j07')
    assert [linha[0] for linha in linhas_ranking([(5, ANDRE), (5, JOAO), (3, caio)])[0]] == ['1º', '1º', '3º']


def test_presentes_e_jogadores_ainda_disponiveis():
    jogo = partida(4, presentes=[Presente('j09', '09', 'João da Silva', gols=2, cartoes_amarelos=1)])
    assert linhas_presentes(jogo) == [['09', 'João da Silva', 2, 0, 1, 0]]
    assert linhas_disponiveis([ANDRE, JOAO], jogo) == ([['01', 'André Ávila', 'Goleiro']], ['j01'])


def test_historico_mostra_o_desempenho_do_jogador():
    jogo = partida(4, presentes=[Presente('j09', '09', 'João da Silva', gols=2)])
    assert linhas_historico([jogo], 'j09', 'Clube Exemplo') == [
        ['04/10/2020', 'Casa', 'Clube Exemplo 2 x 1 Vila Nova', 'V', 2, 0, 0, 0]
    ]


def test_gol_contra_do_adversario_aparece_na_coluna_de_gols_do_time():
    casa = partida(4, presentes=[Presente('j09', '09', 'João da Silva', gols=2)])
    casa.gols_contra_do_adversario = 1
    linhas, _ = linhas_partidas([casa], 'Clube Exemplo')
    assert linhas[0][2] == 'Clube Exemplo 3 x 1 Vila Nova'
    assert linhas[0][4] == 'João da Silva(2), gol contra(1)'


def test_placar_usa_o_nome_que_o_clube_tinha_na_partida():
    antiga = partida(4)
    antiga.nome_do_clube = 'Clube Exemplo'
    sem_nome = partida(11)  # gravada antes de a partida guardar o nome do clube
    linhas, _ = linhas_partidas([antiga, sem_nome], 'Unidos da Vila')
    assert [linha[2] for linha in linhas] == ['Unidos da Vila 0 x 1 Vila Nova', 'Clube Exemplo 0 x 1 Vila Nova']


def test_linhas_retrospecto_mostram_saldo_com_sinal():
    from myclub.apresentacao import linhas_retrospecto
    from myclub.clube import Campanha

    retrospecto = [
        ('Vila Nova', Campanha(partidas=3, vitorias=2, empates=0, derrotas=1, gols_pro=6, gols_contra=3)),
        ('Real Serrano', Campanha(partidas=1, vitorias=0, empates=0, derrotas=1, gols_pro=0, gols_contra=2)),
        ('Estrela Azul', Campanha(partidas=1, vitorias=0, empates=1, derrotas=0, gols_pro=1, gols_contra=1)),
    ]
    assert linhas_retrospecto(retrospecto) == [
        ['Vila Nova', 3, 2, 0, 1, 6, 3, '+3'],
        ['Real Serrano', 1, 0, 0, 1, 0, 2, '-2'],
        ['Estrela Azul', 1, 0, 1, 0, 1, 1, '0'],
    ]
