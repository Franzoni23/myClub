"""Regras do `Clube` para o escudo: só imagem que abre, e nunca o clube.json apontando para um escudo que não existe."""

import pytest

from myclub.clube import Clube
from myclub.erros import ErroValidacao
from myclub.imagens import ler_imagem_conferida
from tests.test_escudo_e_trava import GIF, png_com
from tests.test_identidade import png


def test_escudo_estragado_nao_vira_escudo_do_clube(tmp_path, clube):
    ruim = tmp_path / 'ruim.png'
    ruim.write_bytes(png_com(idat=b'lixo'))
    with pytest.raises(ErroValidacao) as erro:
        clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(ruim))
    assert erro.value.campo == 'escudo'
    assert clube.caminho_escudo() is None


def test_falha_ao_gravar_a_identidade_mantem_o_escudo_antigo(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(png(tmp_path / 'velho.png', 10, 10)))
    antigo = clube.caminho_escudo().read_bytes()

    def disco_cheio(*args, **kwargs):
        raise OSError(28, 'No space left on device')

    monkeypatch.setattr('myclub.clube.DAOUnico.set', disco_cheio)
    with pytest.raises(OSError):
        clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(png(tmp_path / 'novo.png', 30, 30)))

    assert clube.caminho_escudo().read_bytes() == antigo
    assert not list((tmp_path / 'dados').glob('*.novo'))


def test_trocar_o_escudo_por_um_gif_apaga_o_png(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(png(tmp_path / 'a.png')))
    gif = tmp_path / 'b.gif'
    gif.write_bytes(GIF)
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(gif))
    assert clube.caminho_escudo().name == 'escudo.gif'
    assert sorted(p.name for p in (tmp_path / 'dados').iterdir()) == ['clube.json', 'escudo.gif']


def test_falha_ao_trocar_o_arquivo_do_escudo_volta_a_identidade(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(png(tmp_path / 'velho.png', 10, 10)))
    antigo = clube.caminho_escudo().read_bytes()
    gif = tmp_path / 'novo.gif'
    gif.write_bytes(GIF)

    def arquivo_travado(self, destino):
        raise PermissionError(13, 'Permission denied')

    monkeypatch.setattr('myclub.clube.Path.replace', arquivo_travado)
    with pytest.raises(OSError):
        clube.salvar_identidade('Outro nome', '#111111', '#ffffff', escudo=str(gif))
    monkeypatch.undo()

    reaberto = Clube.em_pasta(tmp_path / 'dados')
    assert reaberto.identidade().nome == 'Unidos'
    assert reaberto.caminho_escudo().read_bytes() == antigo
    assert not list((tmp_path / 'dados').glob('*.novo'))


def test_escudo_estragado_por_fora_do_app_nao_e_mostrado(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(png(tmp_path / 'a.png')))
    clube.caminho_escudo().write_bytes(png_com(idat=b'lixo'))  # trocado na pasta, com o app fechado
    assert clube.caminho_escudo() is None


def test_escudo_usa_os_bytes_conferidos_se_a_origem_mudar(tmp_path, clube, monkeypatch):
    imagem = png(tmp_path / 'original.png', 10, 10)
    original = imagem.read_bytes()
    substituta = png(tmp_path / 'substituta.png', 20, 20).read_bytes()

    def ler_e_atualizar(caminho):
        dados = ler_imagem_conferida(caminho)
        imagem.write_bytes(substituta)
        return dados

    monkeypatch.setattr('myclub.clube.ler_imagem_conferida', ler_e_atualizar)
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', str(imagem))

    assert imagem.read_bytes() == substituta
    assert clube.caminho_escudo().read_bytes() == original
