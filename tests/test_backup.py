import json
import sys
import zipfile

import pytest

from myclub.clube import Clube
from myclub.dao import backup
from myclub.erros import ErroDados, ErroValidacao
from myclub.imagens import ler_imagem_conferida
from tests.test_identidade import png


def preencher(clube):
    jogador = clube.cadastrar_jogador('Fulano', '10', '15/03/1999', 'Meia')
    partida = clube.nova_partida()
    clube.adicionar_presente(partida, jogador.id, gols=2)
    clube.salvar_partida(partida, data='04/10/2020', adversario='Rival', gols_adversario='1', local='Casa')
    clube.salvar_identidade('Unidos da Vila', '#1a5c2e', '#f2c94c')


def test_backup_e_restauracao_trazem_tudo_de_volta(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    arquivo = clube.fazer_backup(tmp_path / 'copia.zip')

    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.restaurar_backup(arquivo)

    assert [j.nome for j in outro.jogadores()] == ['Fulano']
    assert outro.campanha().gols_pro == 2
    assert outro.identidade().nome == 'Unidos da Vila'
    # e continua lá ao reabrir
    assert Clube.em_pasta(tmp_path / 'outro').identidade().nome == 'Unidos da Vila'


def test_backup_leva_o_escudo(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    gif = tmp_path / 'escudo.gif'
    gif.write_bytes(
        bytes.fromhex('47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b')
    )
    clube.salvar_identidade('Unidos da Vila', '#1a5c2e', '#f2c94c', escudo=str(gif))
    arquivo = clube.fazer_backup(tmp_path / 'copia.zip')

    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.restaurar_backup(arquivo)
    assert outro.caminho_escudo() is not None


def test_restaurar_guarda_uma_copia_do_que_havia_antes(tmp_path):
    origem = Clube.em_pasta(tmp_path / 'origem')
    arquivo = origem.fazer_backup(tmp_path / 'vazio.zip')
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)

    clube.restaurar_backup(arquivo)

    assert clube.jogadores() == []
    copias = list((tmp_path / 'dados' / 'backups').glob('antes-de-restaurar-*.zip'))
    assert len(copias) == 1
    Clube.em_pasta(tmp_path / 'volta').restaurar_backup(copias[0])


@pytest.mark.parametrize(
    'conteudo',
    [
        {'jogadores.json': '[{"nome": '},  # corrompido
        {'../fora.json': '[]'},  # caminho fora da pasta
        {'outro.txt': 'oi'},  # não é um backup do myClub
    ],
)
def test_restaurar_recusa_arquivo_invalido_sem_mexer_nos_dados(tmp_path, conteudo):
    arquivo = tmp_path / 'ruim.zip'
    with zipfile.ZipFile(arquivo, 'w') as z:
        for nome, texto in conteudo.items():
            z.writestr(nome, texto)
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)

    with pytest.raises(ErroValidacao):
        clube.restaurar_backup(arquivo)
    assert [j.nome for j in clube.jogadores()] == ['Fulano']


def test_restaurar_recusa_arquivo_que_nao_e_zip(tmp_path):
    arquivo = tmp_path / 'texto.zip'
    arquivo.write_text('não sou zip', encoding='utf-8')
    with pytest.raises(ErroValidacao):
        Clube.em_pasta(tmp_path / 'dados').restaurar_backup(arquivo)


@pytest.mark.parametrize(
    ('identidade', 'mensagem'),
    [
        ('{"nome":"Antigo","nome":"Novo"}', 'campo JSON repetido'),
        (json.dumps({'nome': 'Nome incompleto \ud800'}), 'gravado em UTF-8'),
        (json.dumps({'campo incompleto \ud800': 'Texto'}), 'Não foi possível ler'),
        ('[' * (sys.getrecursionlimit() + 1) + '0' + ']' * (sys.getrecursionlimit() + 1), 'clube.json'),
    ],
)
def test_restauracao_recusa_json_invalido_sem_alterar_dados(tmp_path, identidade, mensagem):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    preencher(clube)
    estado_original = {nome: (dados / nome).read_bytes() for nome in backup.DADOS}
    arquivo = tmp_path / 'ruim.zip'
    with zipfile.ZipFile(arquivo, 'w') as z:
        for nome, valor in {**backup.VAZIOS, 'clube.json': identidade}.items():
            z.writestr(nome, valor)

    with pytest.raises(ErroValidacao, match=mensagem):
        clube.restaurar_backup(arquivo)

    assert {nome: (dados / nome).read_bytes() for nome in backup.DADOS} == estado_original
    assert not (dados / 'backups').exists()
    assert clube.identidade().nome == 'Unidos da Vila'


def test_restauracao_aplica_limite_do_escudo_antes_de_extrair(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO_ESCUDO', 8)
    arquivo = tmp_path / 'ruim.zip'
    with zipfile.ZipFile(arquivo, 'w') as z:
        for nome, valor in {**backup.VAZIOS, 'escudo.png': b'escudo grande demais'}.items():
            z.writestr(nome, valor)
    destino = tmp_path / 'extraido'

    with pytest.raises(ErroValidacao, match='arquivo grande demais'):
        Clube.em_pasta(tmp_path / 'dados').restaurar_backup(arquivo)
    with pytest.raises(ErroDados, match='arquivo grande demais'):
        backup.extrair(arquivo, destino)
    assert not destino.exists()


def test_backup_usa_os_bytes_do_escudo_que_foram_conferidos(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    imagem = png(tmp_path / 'original.png', 10, 10)
    original = imagem.read_bytes()
    substituta = png(tmp_path / 'substituta.png', 20, 20).read_bytes()
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', str(imagem))

    def ler_e_atualizar(caminho):
        dados = ler_imagem_conferida(caminho)
        caminho.write_bytes(substituta)
        return dados

    monkeypatch.setattr(backup, 'ler_imagem_conferida', ler_e_atualizar)
    copia = clube.fazer_backup(tmp_path / 'backup.zip')

    with zipfile.ZipFile(copia) as arquivo:
        assert arquivo.read('escudo.png') == original
