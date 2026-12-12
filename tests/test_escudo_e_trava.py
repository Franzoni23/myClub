"""Escudo estragado recusado antes de virar o escudo do clube, e trava contra duas cópias do app."""

import errno
import math
import struct
import sys
import zlib
from types import SimpleNamespace

import pytest

from myclub.imagens import ADAM7, conferir_imagem
from myclub.trava import AppJaAberto, travar

# Um GIF 1x1 de verdade (o menor GIF válido).
GIF = bytes.fromhex('47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b')


def bloco(tipo, dados):
    return struct.pack('>I', len(dados)) + tipo + dados + struct.pack('>I', zlib.crc32(tipo + dados))


def png_com(idat=None, largura=4, altura=4, entrelacado=0, iend=True, crc_errado=False):
    if idat is None:
        if entrelacado:
            tamanho = sum(
                math.ceil((altura - y) / py) * (1 + 3 * math.ceil((largura - x) / px))
                for x, y, px, py in ADAM7
                if largura > x and altura > y
            )
        else:
            tamanho = altura * (1 + 3 * largura)
        idat = zlib.compress(b'\x00' * tamanho)
    cabecalho = bloco(b'IHDR', struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, entrelacado))
    dados = bloco(b'IDAT', idat)
    if crc_errado:
        dados = dados[:-1] + bytes([dados[-1] ^ 1])
    return b'\x89PNG\r\n\x1a\n' + cabecalho + dados + (bloco(b'IEND', b'') if iend else b'')


@pytest.mark.parametrize(
    'conteudo',
    [png_com(), png_com(entrelacado=1, largura=5, altura=3), GIF],
    ids=['png', 'png entrelaçado', 'gif'],
)
def test_imagens_validas(tmp_path, conteudo):
    arquivo = tmp_path / 'imagem'
    arquivo.write_bytes(conteudo)
    assert conferir_imagem(arquivo)[0] > 0


@pytest.mark.parametrize(
    'conteudo',
    [
        png_com(idat=b'lixo'),
        png_com(idat=zlib.compress(b'\x00' * 5)),  # menos pixels do que a imagem tem
        png_com(idat=zlib.compress(b'\x00' * 100)[:-4]),  # compressão cortada
        png_com(crc_errado=True),
        png_com(iend=False),
        png_com(largura=0),
        GIF[:-1],  # sem o ';' do final
        GIF[:12],
        b'GIF89a' + b'\x00' * 20 + b';',  # largura zero
    ],
    ids=[
        'idat lixo',
        'pixels faltando',
        'zlib cortado',
        'crc',
        'sem iend',
        'largura zero',
        'gif cortado',
        'gif curto',
        'gif vazio',
    ],
)
def test_imagens_estragadas_sao_recusadas(tmp_path, conteudo):
    arquivo = tmp_path / 'imagem'
    arquivo.write_bytes(conteudo)
    with pytest.raises(ValueError):
        conferir_imagem(arquivo)


def test_segunda_copia_do_app_na_mesma_pasta_e_barrada(tmp_path):
    primeira = travar(tmp_path / 'dados')
    try:
        with pytest.raises(AppJaAberto, match='já está aberto'):
            travar(tmp_path / 'dados')
        outra_pasta = travar(tmp_path / 'outros')  # outra pasta de dados pode abrir
        outra_pasta.close()
    finally:
        primeira.close()
    travar(tmp_path / 'dados').close()  # depois de fechar, abre de novo


def test_png_pequeno_que_descompacta_demais_e_recusado(tmp_path):
    arquivo = tmp_path / 'bomba.png'
    arquivo.write_bytes(png_com(idat=zlib.compress(b'\x00' * 10), largura=20000, altura=20000))
    with pytest.raises(ValueError, match='grande demais'):
        conferir_imagem(arquivo)


def test_png_com_sobra_depois_dos_pixels_ainda_abre(tmp_path):
    arquivo = tmp_path / 'sobra.png'
    arquivo.write_bytes(png_com(idat=zlib.compress(b'\x00' * (4 * (1 + 3 * 4) + 10))))
    assert conferir_imagem(arquivo) == (4, 4)


def test_gif_grande_demais_e_recusado(tmp_path):
    arquivo = tmp_path / 'grande.gif'
    arquivo.write_bytes(GIF[:6] + struct.pack('<HH', 60000, 60000) + GIF[10:])
    with pytest.raises(ValueError, match='grande demais'):
        conferir_imagem(arquivo)


def test_pasta_que_nao_aceita_trava_nao_diz_que_o_app_esta_aberto(tmp_path, monkeypatch):
    def sem_suporte(arquivo):
        raise OSError(errno.ENOLCK, 'No locks available')

    monkeypatch.setattr('myclub.trava._trancar', sem_suporte)
    with pytest.raises(OSError) as erro:
        travar(tmp_path / 'dados')
    assert not isinstance(erro.value, AppJaAberto)


@pytest.mark.parametrize('plataforma', ['win32', 'linux'])
def test_usa_a_trava_da_plataforma(tmp_path, monkeypatch, plataforma):
    operacoes = []
    msvcrt = SimpleNamespace(locking=lambda *args: operacoes.append(args), LK_NBLCK=2)
    fcntl = SimpleNamespace(flock=lambda *args: operacoes.append(args), LOCK_EX=2, LOCK_NB=4)
    monkeypatch.setattr('myclub.trava.sys', SimpleNamespace(platform=plataforma))
    monkeypatch.setitem(sys.modules, 'msvcrt', msvcrt)
    monkeypatch.setitem(sys.modules, 'fcntl', fcntl)
    with travar(tmp_path) as trava:
        esperado = (trava.fileno(), 2, 1) if plataforma == 'win32' else (trava.fileno(), 6)
        assert operacoes == [esperado]


@pytest.mark.parametrize(
    'dados',
    [
        b'\x89PNG\r\n\x1a\n' + bloco(b'IEND', b''),
        b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + b'\x00' * 4 + bloco(b'IEND', b''),
        png_com()[:28] + bytes([2]) + struct.pack('>I', zlib.crc32(png_com()[12:28] + bytes([2]))) + png_com()[33:],
    ],
)
def test_cabecalhos_png_incompletos_ou_invalidos(tmp_path, dados):
    arquivo = tmp_path / 'escudo.png'
    arquivo.write_bytes(dados)
    with pytest.raises(ValueError):
        conferir_imagem(arquivo)


def test_limite_de_bytes_do_escudo(tmp_path, monkeypatch):
    arquivo = tmp_path / 'escudo.png'
    arquivo.write_bytes(png_com())
    monkeypatch.setattr('myclub.imagens.TAMANHO_MAXIMO_ESCUDO', 10)
    with pytest.raises(ValueError, match='no máximo'):
        conferir_imagem(arquivo)


def test_erro_do_decodificador_invalida_a_imagem(tmp_path, monkeypatch):
    arquivo = tmp_path / 'escudo.png'
    arquivo.write_bytes(png_com())

    def falhar(_):
        raise OSError('falha de decodificação')

    monkeypatch.setattr('myclub.imagens.Image.open', falhar)
    with pytest.raises(ValueError, match='decodificar'):
        conferir_imagem(arquivo)


def test_limite_tambem_e_aplicado_as_dimensoes_do_decodificador(tmp_path, monkeypatch):
    from contextlib import nullcontext

    arquivo = tmp_path / 'escudo.gif'
    arquivo.write_bytes(GIF)

    def carregar():
        pytest.fail('A imagem deveria ser recusada antes de carregar os pixels.')

    imagem = SimpleNamespace(size=(4097, 4096), load=carregar)
    monkeypatch.setattr('myclub.imagens.Image.open', lambda _: nullcontext(imagem))
    with pytest.raises(ValueError, match='decodificar'):
        conferir_imagem(arquivo)
