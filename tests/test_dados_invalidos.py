"""Arquivos de dados e backups com valores que quebrariam o app são recusados na leitura."""

import json

import pytest

from myclub.dao.base import DAO, DAOUnico
from myclub.entidades.identidade import Identidade
from myclub.entidades.jogador import Jogador
from myclub.entidades.partida import Partida
from myclub.erros import ErroDados

JOGADOR = {'id': 'a1', 'nome': 'Fulano', 'numero': '10', 'nascimento': '1999-03-15', 'posicao': 'Meia'}
PRESENTE = {'jogador_id': 'a1', 'numero': '10', 'nome': 'Fulano', 'gols': 1}
PARTIDA = {
    'id': 'p1',
    'data': '2025-10-04',
    'adversario': 'Rival',
    'gols_adversario': 1,
    'local': 'Casa',
    'presentes': [PRESENTE],
}


@pytest.mark.parametrize(
    'mudanca',
    [
        {'posicao': 'Ponta'},
        {'numero': '1'},
        {'numero': '00'},
        {'numero': 10},
        {'nome': ''},
        {'nascimento': '15/03/1999'},
    ],
)
def test_jogador_invalido_no_arquivo(tmp_path, mudanca):
    arquivo = tmp_path / 'jogadores.json'
    arquivo.write_text(json.dumps([{**JOGADOR, **mudanca}]), encoding='utf-8')
    with pytest.raises(ErroDados, match='jogadores.json'):
        DAO(arquivo, Jogador, 'id')


@pytest.mark.parametrize(
    'mudanca',
    [
        {'local': 'Neutro'},
        {'gols_adversario': -1},
        {'gols_adversario': '2'},
        {'gols_adversario': True},
        {'gols_contra_do_adversario': 100},
        {'presentes': [{**PRESENTE, 'cartoes_vermelhos': 2}]},
        {'presentes': [{**PRESENTE, 'gols': -3}]},
        {'presentes': [{**PRESENTE, 'chutes': 3}]},
        {'presentes': [PRESENTE, PRESENTE]},
    ],
)
def test_partida_invalida_no_arquivo(tmp_path, mudanca):
    arquivo = tmp_path / 'partidas.json'
    arquivo.write_text(json.dumps([{**PARTIDA, **mudanca}]), encoding='utf-8')
    with pytest.raises(ErroDados, match='partidas.json'):
        DAO(arquivo, Partida, 'id')


def test_partida_valida_continua_sendo_lida(tmp_path):
    arquivo = tmp_path / 'partidas.json'
    arquivo.write_text(json.dumps([PARTIDA]), encoding='utf-8')
    [partida] = DAO(arquivo, Partida, 'id').get_all()
    assert (partida.gols_pro, partida.gols_contra_do_adversario, partida.nome_do_clube) == (1, 0, '')


@pytest.mark.parametrize(
    'mudanca',
    [
        {'cor_principal': 'azul'},
        {'cor_destaque': '#12345'},
        {'nome': '  '},
        {'escudo': '../arquivo_importante.txt'},
        {'escudo': '/etc/passwd'},
        {'escudo': 'C:\\Windows\\win.ini'},
        {'apelido': 'Exemplo'},
    ],
)
def test_identidade_invalida_no_arquivo(tmp_path, mudanca):
    arquivo = tmp_path / 'clube.json'
    arquivo.write_text(json.dumps({**Identidade().para_dict(), **mudanca}), encoding='utf-8')
    with pytest.raises(ErroDados, match='clube.json'):
        DAOUnico(arquivo, Identidade)


def test_identidade_com_campos_faltando_usa_o_padrao(tmp_path):
    arquivo = tmp_path / 'clube.json'
    arquivo.write_text('{"nome": "Unidos"}', encoding='utf-8')
    assert DAOUnico(arquivo, Identidade).get() == Identidade(nome='Unidos')
