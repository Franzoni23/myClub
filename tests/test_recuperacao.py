import json
import os
import zipfile
from hashlib import sha256
from pathlib import Path

import pytest

from myclub.clube import Clube
from myclub.dao import backup
from myclub.dao.base import PASTA_RECUPERACAO, recuperar_arquivos
from myclub.erros import ErroDados, ErroValidacao
from tests.test_backup import preencher


@pytest.mark.parametrize('operacao', ['restaurar', 'renomear'])
def test_falha_dupla_preserva_copias_e_reabre_com_estado_original(tmp_path, monkeypatch, operacao):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    preencher(clube)
    [jogador] = clube.jogadores()
    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.cadastrar_jogador('Outro', 8, '10/02/1995', 'Meia')
    caminho = outro.fazer_backup(tmp_path / 'outro.zip')
    substituir = os.replace
    anteriores = {n: (dados / n).read_bytes() for n in backup.COLECOES}

    def falhar(origem, destino, *args, **kwargs):
        if Path(destino) == dados / 'partidas.json' and Path(origem).parent.name == 'novos':
            raise OSError('falha na segunda troca')
        if Path(destino) == dados / 'jogadores.json' and Path(origem).parent.name == 'reposicao':
            raise OSError('falha na reversão')
        return substituir(origem, destino, *args, **kwargs)

    with monkeypatch.context() as patches:
        patches.setattr(os, 'replace', falhar)
        with pytest.raises(ErroDados, match='gravação está suspensa'):
            if operacao == 'restaurar':
                clube.restaurar_backup(caminho)
            else:
                clube.alterar_jogador(jogador.id, 'Nome novo', 10, '15/03/1999', 'Meia')
        pendente = dados / PASTA_RECUPERACAO
        assert (pendente / 'anteriores' / 'jogadores.json').read_bytes() == anteriores['jogadores.json']
        assert (dados / 'jogadores.json').read_bytes() != anteriores['jogadores.json']
        with pytest.raises(ErroDados, match='gravação está suspensa'):
            clube.cadastrar_jogador('Bloqueado', 12, '10/02/1995', 'Meia')
        with pytest.raises(ErroDados, match='gravação está suspensa'):
            clube.fazer_backup(tmp_path / 'bloqueado.zip')
        with pytest.raises(ErroDados, match='gravação está suspensa'):
            Clube.em_pasta(dados)
        assert pendente.exists()

    recuperado = Clube.em_pasta(dados)
    assert recuperado.jogadores()[0].nome == recuperado.partidas()[0].presentes[0].nome == jogador.nome
    assert {n: (dados / n).read_bytes() for n in backup.COLECOES} == anteriores
    assert not pendente.exists()


@pytest.mark.parametrize('manifesto', [[], {}, {'outro.json': False}, {'jogadores.json': True}, {'jogadores.json': 0}])
def test_manifesto_invalido_preserva_dados_em_vez_de_tentar_repor(tmp_path, manifesto):
    clube = Clube.em_pasta(tmp_path)
    preencher(clube)
    dados_anteriores = (tmp_path / 'jogadores.json').read_bytes()
    pendente = tmp_path / PASTA_RECUPERACAO
    (pendente / 'anteriores').mkdir(parents=True)
    (pendente / 'manifesto.json').write_text(json.dumps(manifesto), encoding='utf-8')
    with pytest.raises(ErroDados, match='gravação está suspensa'):
        Clube.em_pasta(tmp_path)
    assert (tmp_path / 'jogadores.json').read_bytes() == dados_anteriores
    assert pendente.is_dir()


def test_pasta_no_lugar_da_copia_preserva_json_ativo(tmp_path):
    clube = Clube.em_pasta(tmp_path)
    preencher(clube)
    arquivo = tmp_path / 'jogadores.json'
    dados_anteriores = arquivo.read_bytes()
    pendente = tmp_path / PASTA_RECUPERACAO
    (pendente / 'anteriores' / arquivo.name).mkdir(parents=True)
    (pendente / 'manifesto.json').write_text(json.dumps({arquivo.name: True}), encoding='utf-8')

    with pytest.raises(ErroDados, match='gravação está suspensa'):
        Clube.em_pasta(tmp_path)

    assert arquivo.read_bytes() == dados_anteriores
    assert pendente.is_dir()


@pytest.mark.parametrize('legado', [False, True])
def test_copia_truncada_ou_alterada_preserva_dados(tmp_path, legado):
    clube = Clube.em_pasta(tmp_path)
    preencher(clube)
    arquivo = tmp_path / 'jogadores.json'
    antes = arquivo.read_bytes()
    pendente = tmp_path / PASTA_RECUPERACAO
    (pendente / 'anteriores').mkdir(parents=True)
    (pendente / 'anteriores' / arquivo.name).write_bytes(b'{' if legado else b'[]')
    estado = True if legado else sha256(antes).hexdigest()
    (pendente / 'manifesto.json').write_text(json.dumps({arquivo.name: estado}), encoding='utf-8')

    with pytest.raises(ErroDados, match='gravação está suspensa'):
        Clube.em_pasta(tmp_path)

    assert arquivo.read_bytes() == antes
    assert pendente.is_dir()


def test_recuperacao_aceita_manifestos_anteriores_validos(tmp_path):
    pendente = tmp_path / PASTA_RECUPERACAO
    (pendente / 'anteriores').mkdir(parents=True)
    (pendente / 'anteriores' / 'jogadores.json').write_text('[]', encoding='utf-8')
    (pendente / 'anteriores' / 'elenco.csv').write_text('Nome\nFulano\n', encoding='utf-8')
    (pendente / 'manifesto.json').write_text(
        '{"jogadores.json": true, "elenco.csv": true, "partidas.json": false}', encoding='utf-8'
    )
    (tmp_path / 'partidas.json').write_text('[]', encoding='utf-8')
    recuperar_arquivos(tmp_path, ('jogadores.json', 'elenco.csv', 'partidas.json'))
    assert (tmp_path / 'jogadores.json').read_text(encoding='utf-8') == '[]'
    assert (tmp_path / 'elenco.csv').read_text(encoding='utf-8') == 'Nome\nFulano\n'
    assert not (tmp_path / 'partidas.json').exists()
    assert not pendente.exists()


def test_restauracao_preserva_dados_locais_alem_do_limite_de_importacao(tmp_path, monkeypatch):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    preencher(clube)
    vazio = Clube.em_pasta(tmp_path / 'vazio').fazer_backup(tmp_path / 'vazio.zip')
    jogadores = dados / 'jogadores.json'
    with jogadores.open('ab') as arquivo:
        arquivo.write(b' ' * 4096)
    antes = jogadores.read_bytes()
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO', 1024)
    with pytest.raises(ErroValidacao, match='grande demais'):
        clube.fazer_backup(tmp_path / 'manual.zip')
    clube.restaurar_backup(vazio)
    assert not clube.jogadores()
    [copia] = (dados / 'backups').glob('*.zip')
    with zipfile.ZipFile(copia) as arquivo:
        assert arquivo.read('jogadores.json') == antes


def test_backup_aplica_limite_tambem_a_identidade(tmp_path, monkeypatch):
    dados = tmp_path / 'dados'
    dados.mkdir()
    (dados / 'clube.json').write_text(json.dumps({'nome': 'N' * 256}), encoding='utf-8')
    clube = Clube.em_pasta(dados)
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO', 128)
    destino = tmp_path / 'copia.zip'
    with pytest.raises(ErroValidacao, match='clube.json é grande demais'):
        clube.fazer_backup(destino)
    assert not destino.exists()


def test_importacao_checa_tamanho_total_antes_de_abrir_zip(tmp_path, monkeypatch):
    clube, vazio = Clube.em_pasta(tmp_path / 'dados'), Clube.em_pasta(tmp_path / 'vazio')
    preencher(clube)
    copia = vazio.fazer_backup(tmp_path / 'copia.zip')
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO_ZIP', copia.stat().st_size - 1)
    with pytest.raises(ErroValidacao, match='limite de tamanho do ZIP'):
        clube.restaurar_backup(copia)
    assert len(clube.partidas()) == 1
