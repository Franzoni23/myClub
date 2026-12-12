import json
from datetime import date

import pytest

from myclub.dao.base import DAO, DAOUnico
from myclub.entidades.identidade import Identidade
from myclub.entidades.jogador import Jogador
from myclub.erros import ErroDados


def test_dados_salvos_continuam_la_ao_reabrir(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    jogador = Jogador('Fulano', '10', date(1999, 3, 15), 'Meia')

    DAO(arquivo, Jogador, 'numero').add(jogador)

    assert DAO(arquivo, Jogador, 'numero').get('10') == jogador


def test_remover_apaga_do_arquivo(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    dao = DAO(arquivo, Jogador, 'numero')
    dao.add(Jogador('Fulano', '10', date(1999, 3, 15), 'Meia'))

    dao.remove('10')
    dao.remove('10')  # repetir a exclusão preserva o índice e o arquivo

    assert list(DAO(arquivo, Jogador, 'numero').get_all()) == []


def test_arquivo_inexistente_comeca_vazio(tmp_path):
    assert list(DAO(tmp_path / 'novo' / 'jogadores.json', Jogador, 'numero').get_all()) == []


def test_arquivo_corrompido_gera_erro_claro_e_nao_e_apagado(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    arquivo.write_text('[{"nome": "Fulano"', encoding='utf-8')
    with pytest.raises(ErroDados, match='jogadores.json'):
        DAO(arquivo, Jogador, 'numero')
    assert arquivo.read_text(encoding='utf-8') == '[{"nome": "Fulano"'


def test_registro_sem_campo_obrigatorio_gera_erro_claro(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    arquivo.write_text('[{"nome": "Fulano"}]', encoding='utf-8')
    with pytest.raises(ErroDados):
        DAO(arquivo, Jogador, 'numero')


def test_arquivo_gravado_guarda_a_versao_do_formato(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    DAO(arquivo, Jogador, 'numero').add(Jogador('Fulano', '10', date(1999, 3, 15), 'Meia'))
    dados = json.loads(arquivo.read_text(encoding='utf-8'))
    assert dados['versao'] == 1
    assert [item['nome'] for item in dados['conteudo']] == ['Fulano']


def test_le_arquivo_antigo_sem_versao(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    jogador = Jogador('Fulano', '10', date(1999, 3, 15), 'Meia')
    arquivo.write_text(json.dumps([jogador.para_dict()]), encoding='utf-8')
    assert DAO(arquivo, Jogador, 'numero').get('10') == jogador


def test_arquivo_de_versao_mais_nova_gera_erro_claro_e_nao_e_apagado(tmp_path):
    arquivo = tmp_path / 'jogadores.json'
    arquivo.write_text('{"versao": 99, "conteudo": []}', encoding='utf-8')
    with pytest.raises(ErroDados, match='mais nova'):
        DAO(arquivo, Jogador, 'numero')
    assert arquivo.read_text(encoding='utf-8') == '{"versao": 99, "conteudo": []}'


def test_dao_unico_comeca_com_o_padrao_e_guarda_ao_reabrir(tmp_path):
    arquivo = tmp_path / 'clube.json'
    dao = DAOUnico(arquivo, Identidade)
    assert dao.get() == Identidade()
    dao.set(Identidade(nome='Unidos da Vila'))
    assert DAOUnico(arquivo, Identidade).get().nome == 'Unidos da Vila'
    assert json.loads(arquivo.read_text(encoding='utf-8'))['versao'] == 1


def test_dao_unico_le_arquivo_antigo_sem_versao(tmp_path):
    arquivo = tmp_path / 'clube.json'
    arquivo.write_text(json.dumps(Identidade(nome='Unidos da Vila').para_dict()), encoding='utf-8')
    assert DAOUnico(arquivo, Identidade).get().nome == 'Unidos da Vila'


def test_dao_unico_com_arquivo_corrompido_gera_erro_claro(tmp_path):
    arquivo = tmp_path / 'clube.json'
    arquivo.write_text('{"nome": ', encoding='utf-8')
    with pytest.raises(ErroDados, match='clube.json'):
        DAOUnico(arquivo, Identidade)


def test_falha_ao_gravar_nao_muda_o_que_esta_em_memoria(tmp_path, monkeypatch):
    arquivo = tmp_path / 'jogadores.json'
    dao = DAO(arquivo, Jogador, 'numero')
    dao.add(Jogador('Fulano', '10', date(1999, 3, 15), 'Meia'))

    def falhar(*args, **kwargs):
        raise PermissionError(13, 'Permission denied', str(arquivo))

    monkeypatch.setattr('myclub.dao.base.Path.replace', falhar)
    with pytest.raises(PermissionError):
        dao.add(Jogador('Ciclano', '11', date(2000, 1, 1), 'Zagueiro'))
    with pytest.raises(PermissionError):
        dao.remove('10')
    unico = DAOUnico(tmp_path / 'clube.json', Identidade)
    with pytest.raises(PermissionError):
        unico.set(Identidade(nome='Outro'))

    assert [j.nome for j in dao.get_all()] == ['Fulano']
    assert unico.get() == Identidade()
    assert not list(tmp_path.glob('*.tmp'))
