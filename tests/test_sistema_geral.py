"""Abertura normal, diagnóstico de falhas e verificação do executável."""

import runpy

import PySimpleGUI as sg
import pytest

import sistema_geral
from myclub.registro import log
from myclub.trava import travar


def test_segunda_copia_avisa_e_sai_sem_criar_o_log(tmp_path, monkeypatch):
    import PySimpleGUI as sg

    avisos = []
    monkeypatch.setattr(sistema_geral, 'PASTA_DADOS', tmp_path)
    monkeypatch.setattr(sistema_geral.sys, 'argv', ['myClub'])
    monkeypatch.setattr(sg, 'popup_error', lambda texto, **_: avisos.append(texto))
    monkeypatch.setattr(sistema_geral, 'SistemaGeral', lambda: pytest.fail('não deveria abrir a janela'))

    primeira = travar(tmp_path)
    try:
        with pytest.raises(SystemExit):
            sistema_geral.main()
    finally:
        primeira.close()

    assert 'já está aberto' in avisos[0]
    assert not (tmp_path / 'myclub.log').exists()


@pytest.fixture
def inicializacao(tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(sistema_geral, 'PASTA_DADOS', tmp_path)
    monkeypatch.setattr(sistema_geral.sys, 'argv', ['myClub'])
    monkeypatch.setattr(sg, 'popup_error', lambda texto, **_: avisos.append(texto))
    yield avisos
    for manipulador in log.handlers[:]:
        log.removeHandler(manipulador)
        manipulador.close()


def test_abertura_normal_monta_o_controlador_e_libera_trava(tmp_path, monkeypatch, inicializacao):
    executados = []

    class Controlador:
        def __init__(self, clube):
            self.clube = clube

        def executar(self):
            executados.append(self.clube.identidade().nome)

    monkeypatch.setattr(sistema_geral, 'ControladorPrincipal', Controlador)
    sistema_geral.main()
    assert executados == ['Clube Exemplo']
    assert (tmp_path / 'myclub.log').is_file()
    assert inicializacao == []
    travar(tmp_path).close()


def test_configuracao_do_log_falha_e_libera_trava(tmp_path, monkeypatch, inicializacao):
    def falhar(_):
        raise PermissionError('log bloqueado')

    monkeypatch.setattr(sistema_geral, 'configurar_registro', falhar)
    with pytest.raises(SystemExit) as erro:
        sistema_geral.main()
    assert erro.value.code == 1
    assert 'log bloqueado' in inicializacao[0]
    travar(tmp_path).close()


def test_falha_ao_obter_trava_avisa_sem_tentar_fechar_arquivo(monkeypatch, inicializacao):
    def recusar(_):
        raise PermissionError('pasta inacessível')

    monkeypatch.setattr(sistema_geral, 'travar', recusar)
    with pytest.raises(SystemExit) as erro:
        sistema_geral.main()
    assert erro.value.code == 1
    assert 'pasta inacessível' in inicializacao[0]


def test_dados_invalidos_geram_aviso_e_preservam_arquivo(tmp_path, inicializacao):
    dados = tmp_path / 'jogadores.json'
    dados.write_text('{', encoding='utf-8')
    with pytest.raises(SystemExit):
        sistema_geral.main()
    assert 'jogadores.json' in inicializacao[0]
    assert dados.read_text(encoding='utf-8') == '{'
    travar(tmp_path).close()


def test_falha_inesperada_gera_aviso_e_libera_trava(tmp_path, monkeypatch, inicializacao):
    def falhar(_):
        raise RuntimeError('falha no controlador')

    monkeypatch.setattr(sistema_geral, 'ControladorPrincipal', falhar)
    with pytest.raises(SystemExit):
        sistema_geral.main()
    assert 'myclub.log' in inicializacao[0]
    assert 'falha no controlador' in (tmp_path / 'myclub.log').read_text(encoding='utf-8')
    travar(tmp_path).close()


def test_ponto_de_entrada_desvia_para_verificacao(tmp_path, monkeypatch):
    pastas = []
    monkeypatch.setattr('myclub.verificacao.verificar', pastas.append)
    monkeypatch.setattr(sistema_geral.sys, 'argv', ['myClub', '--verificar', str(tmp_path)])
    runpy.run_module('sistema_geral', run_name='__main__')
    assert pastas == [str(tmp_path)]
