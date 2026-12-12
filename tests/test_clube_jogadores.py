from datetime import date

import pytest

from myclub.clube import Clube
from myclub.erros import ErroValidacao


def cadastrar(clube, nome='joão da silva', numero='10', nascimento='15/03/1999', posicao='Meia'):
    return clube.cadastrar_jogador(nome, numero, nascimento, posicao)


def test_cadastro_aceita_data_com_um_digito(clube):
    assert cadastrar(clube, nascimento=' 5/3/1999 ').nascimento == date(1999, 3, 5)


def test_cadastro_ajusta_maiusculas_do_nome_e_mantem_preposicoes(clube):
    jogador = cadastrar(clube, nome='  joão   DA silva ')
    assert jogador.nome == 'João da Silva'
    assert jogador.nascimento == date(1999, 3, 15)


def test_cadastro_fica_salvo_no_disco(tmp_path):
    jogador = cadastrar(Clube.em_pasta(tmp_path))
    assert Clube.em_pasta(tmp_path).jogador(jogador.id).nome == 'João da Silva'


@pytest.mark.parametrize(
    ('campos', 'campo_com_erro'),
    [
        ({'nome': '   '}, 'nome'),
        ({'numero': '00'}, 'numero'),
        ({'numero': '100'}, 'numero'),
        ({'numero': '²²'}, 'numero'),
        ({'nascimento': '31/02/1999'}, 'nascimento'),
        ({'nascimento': '15/13/1999'}, 'nascimento'),
        ({'nascimento': '15/03/1800'}, 'nascimento'),
        ({'nascimento': '15/03/2999'}, 'nascimento'),
        ({'nascimento': 'abc'}, 'nascimento'),
        ({'nascimento': ''}, 'nascimento'),
        ({'posicao': 'Técnico'}, 'posicao'),
    ],
)
def test_cadastro_rejeita_dados_invalidos(clube, campos, campo_com_erro):
    with pytest.raises(ErroValidacao) as erro:
        cadastrar(clube, **campos)
    assert erro.value.campo == campo_com_erro
    assert clube.jogadores() == []


def test_nome_e_numero_sao_unicos(clube):
    cadastrar(clube, nome='Fulano', numero='10')
    with pytest.raises(ErroValidacao, match='nome'):
        cadastrar(clube, nome='fulano', numero='11')
    with pytest.raises(ErroValidacao, match='Número'):
        cadastrar(clube, nome='Ciclano', numero='10')


def test_elenco_ordenado_por_posicao_e_depois_por_numero(clube):
    cadastrar(clube, nome='Atacante', numero='09', posicao='Atacante')
    cadastrar(clube, nome='Goleiro Reserva', numero='12', posicao='Goleiro')
    cadastrar(clube, nome='Goleiro Titular', numero='01', posicao='Goleiro')
    cadastrar(clube, nome='Zagueiro', numero='04', posicao='Zagueiro')
    assert [j.numero for j in clube.jogadores()] == ['01', '12', '04', '09']


def test_alterar_jogador_mantem_o_proprio_nome_e_numero_permitidos(clube):
    jogador = cadastrar(clube, nome='Fulano', numero='10')
    jogador = clube.alterar_jogador(jogador.id, 'Fulano', '10', '15/03/1999', 'Atacante')
    assert jogador.posicao == 'Atacante'


def test_trocar_de_numero_mantem_o_numero_antigo_nas_partidas_antigas(clube):
    jogador = cadastrar(clube, nome='Fulano', numero='10')
    partida = clube.nova_partida()
    clube.adicionar_presente(partida, jogador.id, gols=2)
    clube.salvar_partida(partida, data='04/10/2020', adversario='Rival', gols_adversario='0', local='Casa')

    clube.alterar_jogador(jogador.id, 'Fulano Novo', '99', '15/03/1999', 'Meia')

    assert clube.estatisticas(jogador.id).gols == 2
    presente = clube.partida(partida.id).presentes[0]
    assert (presente.numero, presente.nome) == ('10', 'Fulano Novo')

    nova = clube.nova_partida()
    clube.adicionar_presente(nova, jogador.id)
    assert nova.presentes[0].numero == '99'


def test_novo_jogador_com_numero_de_um_excluido_comeca_zerado(clube):
    antigo = cadastrar(clube, nome='Fulano', numero='10')
    partida = clube.nova_partida()
    clube.adicionar_presente(partida, antigo.id, gols=5)
    clube.salvar_partida(partida, data='04/10/2020', adversario='Rival', gols_adversario='0', local='Casa')
    clube.excluir_jogador(antigo.id)

    novo = cadastrar(clube, nome='Ciclano', numero='10')

    assert clube.estatisticas(novo.id).gols == 0
    assert clube.partida(partida.id).presentes[0].nome == 'Fulano'


def test_excluir_jogador(clube):
    jogador = cadastrar(clube)
    clube.excluir_jogador(jogador.id)
    assert clube.jogadores() == []


def test_numeros_livres_tiram_os_em_uso_menos_o_do_proprio_jogador(clube):
    fulano = clube.cadastrar_jogador('Fulano', '10', '01/01/2000', 'Meia')
    clube.cadastrar_jogador('Ciclano', '07', '01/01/2000', 'Meia')
    livres = clube.numeros_livres()
    assert '10' not in livres and '07' not in livres
    assert livres[0] == '01' and len(livres) == 97
    assert '10' in clube.numeros_livres(fulano.id)


@pytest.mark.parametrize(
    'digitado, esperado',
    [
        ('joão-pedro silva', 'João-Pedro Silva'),
        ("ana d'ávila", "Ana D'Ávila"),
        ('ronald McDonald', 'Ronald McDonald'),
        ('da silva', 'Da Silva'),
        ('JOÃO DOS SANTOS', 'João dos Santos'),
    ],
)
def test_nomes_com_hifen_apostrofo_e_maiusculas_no_meio(digitado, esperado):
    from myclub.clube import normalizar_nome

    assert normalizar_nome(digitado) == esperado


def test_alterar_jogador_inexistente(clube):
    with pytest.raises(ErroValidacao, match='não encontrado'):
        clube.alterar_jogador('nao-existe', 'Fulano', '10', '01/01/2000', 'Meia')
    assert clube.jogadores() == []


@pytest.mark.parametrize('digitado', ['7', '07', ' 7 ', '007'])
def test_numero_com_um_digito_vira_dois(clube, digitado):
    assert cadastrar(clube, numero=digitado).numero == '07'


@pytest.mark.parametrize('digitado', ['0', '00', '100', '-1', '7a', ''])
def test_numero_fora_de_01_a_99(clube, digitado):
    with pytest.raises(ErroValidacao, match='Número inválido'):
        cadastrar(clube, numero=digitado)


def test_quem_volta_ao_elenco_nao_se_confunde_com_o_cadastro_antigo_no_ranking(clube):
    from tests.test_clube_partidas import registrar

    antigo = cadastrar(clube, nome='Ana', numero='10')
    registrar(clube, '01/02/2025', {'10': {'gols': 2}})
    clube.excluir_jogador(antigo.id)
    cadastrar(clube, nome='Ana', numero='11')
    registrar(clube, '01/02/2026', {'11': {'gols': 1}})

    assert [(v, j.nome) for v, j in clube.ranking('gols') if v] == [(2, 'Ana (saiu)'), (1, 'Ana')]
