"""Regras do `Clube` ao restaurar um backup: conferir antes, guardar os dados atuais e não misturar."""

import json
import zipfile

import pytest

from myclub.clube import Clube
from myclub.dao import backup
from myclub.erros import ErroValidacao
from tests.test_backup import preencher
from tests.test_dados_invalidos import JOGADOR
from tests.test_identidade import png


def _zip(caminho, arquivos):
    with zipfile.ZipFile(caminho, 'w') as z:
        for nome, conteudo in {**backup.VAZIOS, **arquivos}.items():
            z.writestr(nome, conteudo)
    return caminho


@pytest.mark.parametrize(
    'arquivos',
    [
        {'clube.json': json.dumps({'nome': 'X', 'cor_principal': 'azul'})},
        {'clube.json': json.dumps({'nome': 'X', 'escudo': '../arquivo_importante.txt'})},
        {'jogadores.json': json.dumps([{**JOGADOR, 'posicao': 'Ponta'}])},
        {'clube.json': json.dumps({'nome': 'X', 'escudo': 'escudo.png'}), 'escudo.png': 'não sou imagem'},
    ],
)
def test_restaurar_recusa_backup_com_dados_invalidos_e_nao_apaga_nada(tmp_path, arquivos):
    importante = tmp_path / 'arquivo_importante.txt'
    importante.write_text('não apague', encoding='utf-8')
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)

    with pytest.raises(ErroValidacao) as erro:
        clube.restaurar_backup(_zip(tmp_path / 'ruim.zip', arquivos))
    assert 'ruim.zip' in erro.value.mensagem

    assert [j.nome for j in clube.jogadores()] == ['Fulano']
    assert clube.identidade().nome == 'Unidos da Vila'
    clube.salvar_identidade('Unidos da Vila', '#1a5c2e', '#f2c94c', escudo='')
    assert importante.read_text(encoding='utf-8') == 'não apague'


def test_restaurar_aceita_backup_com_escudo_valido(tmp_path):
    escudo = png(tmp_path / 'escudo.png')
    arquivo = _zip(
        tmp_path / 'bom.zip',
        {'clube.json': json.dumps({'nome': 'X', 'escudo': 'escudo.png'}), 'escudo.png': escudo.read_bytes()},
    )
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.restaurar_backup(arquivo)
    assert clube.caminho_escudo() == tmp_path / 'dados' / 'escudo.png'


def test_restaurar_recusa_arquivo_grande_demais(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO', 10)
    arquivo = _zip(tmp_path / 'grande.zip', {'jogadores.json': '[]' + ' ' * 20})
    with pytest.raises(ErroValidacao, match='grande demais'):
        Clube.em_pasta(tmp_path / 'dados').restaurar_backup(arquivo)


def test_restaurar_guarda_so_as_ultimas_copias_automaticas(tmp_path, monkeypatch):
    monkeypatch.setattr('myclub.clube.BACKUPS_GUARDADOS', 2)
    pasta_backups = tmp_path / 'dados' / 'backups'
    pasta_backups.mkdir(parents=True)
    for dia in ('20250101', '20250102', '20250103'):
        (pasta_backups / f'antes-de-restaurar-{dia}-120000.zip').write_bytes(b'x')
    (pasta_backups / 'meu-backup.zip').write_bytes(b'x')  # outros arquivos ficam
    clube = Clube.em_pasta(tmp_path / 'dados')

    clube.restaurar_backup(clube.fazer_backup(tmp_path / 'copia.zip'))

    restantes = sorted(p.name for p in pasta_backups.iterdir())
    assert len(restantes) == 3
    assert 'meu-backup.zip' in restantes
    assert 'antes-de-restaurar-20250101-120000.zip' not in restantes


def test_restaurar_que_falha_ao_copiar_nao_mexe_nos_dados(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.cadastrar_jogador('Ciclano', '11', '01/01/2000', 'Zagueiro')
    copia = outro.fazer_backup(tmp_path / 'outro.zip')

    copiados = []

    def copiar_e_falhar(origem, destino):
        if copiados:
            raise OSError(28, 'No space left on device')
        copiados.append(destino)
        destino.write_bytes(origem.read_bytes())

    monkeypatch.setattr('myclub.dao.backup.shutil.copyfile', copiar_e_falhar)
    with pytest.raises(OSError):
        clube.restaurar_backup(copia)

    reaberto = Clube.em_pasta(tmp_path / 'dados')
    assert [j.nome for j in reaberto.jogadores()] == ['Fulano']
    assert reaberto.identidade().nome == 'Unidos da Vila'
    assert not list((tmp_path / 'dados').glob('*.novo'))


def test_restaurar_que_falha_ao_trocar_os_arquivos_mantem_os_dados_anteriores(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.cadastrar_jogador('Ciclano', '11', '01/01/2000', 'Zagueiro')
    copia = outro.fazer_backup(tmp_path / 'outro.zip')
    trocar = backup.Path.replace

    def trocar_e_falhar_nas_partidas(self, destino):
        if str(destino).endswith('partidas.json'):
            raise PermissionError(13, 'Permission denied')
        return trocar(self, destino)

    monkeypatch.setattr(backup.Path, 'replace', trocar_e_falhar_nas_partidas)
    with pytest.raises(OSError):
        clube.restaurar_backup(copia)
    monkeypatch.undo()

    reaberto = Clube.em_pasta(tmp_path / 'dados')
    assert [j.nome for j in clube.jogadores()] == [j.nome for j in reaberto.jogadores()] == ['Fulano']
    assert clube.campanha() == reaberto.campanha()
