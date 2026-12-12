import struct
import zlib

import pytest

from myclub.clube import Clube
from myclub.erros import ErroDados, ErroValidacao


def png(caminho, largura=120, altura=80):
    """Grava um PNG mínimo válido (uma cor só)."""

    def bloco(tipo, dados):
        return struct.pack('>I', len(dados)) + tipo + dados + struct.pack('>I', zlib.crc32(tipo + dados))

    linhas = b''.join(b'\x00' + b'\xff\x00\x00' * largura for _ in range(altura))
    caminho.write_bytes(
        b'\x89PNG\r\n\x1a\n'
        + bloco(b'IHDR', struct.pack('>IIBBBBB', largura, altura, 8, 2, 0, 0, 0))
        + bloco(b'IDAT', zlib.compress(linhas))
        + bloco(b'IEND', b'')
    )
    return caminho


def test_clube_novo_comeca_com_o_nome_e_as_cores_padrao(clube):
    identidade = clube.identidade()
    assert identidade.nome == 'Clube Exemplo'
    assert (identidade.cor_principal, identidade.cor_destaque) == ('#0f2340', '#c8102e')
    assert clube.caminho_escudo() is None


def test_mudar_nome_e_cores_fica_salvo(tmp_path):
    Clube.em_pasta(tmp_path).salvar_identidade('  Unidos da Vila ', '#1A5C2E', '#F2C94C')
    identidade = Clube.em_pasta(tmp_path).identidade()
    assert (identidade.nome, identidade.cor_principal, identidade.cor_destaque) == (
        'Unidos da Vila',
        '#1a5c2e',
        '#f2c94c',
    )


@pytest.mark.parametrize(
    ('campos', 'campo_com_erro'),
    [
        ({'nome': '  '}, 'nome'),
        ({'nome': 'x' * 41}, 'nome'),
        ({'cor_principal': 'azul'}, 'cor_principal'),
        ({'cor_destaque': '#12345'}, 'cor_destaque'),
    ],
)
def test_identidade_invalida(clube, campos, campo_com_erro):
    dados = {'nome': 'Unidos', 'cor_principal': '#000000', 'cor_destaque': '#ffffff', **campos}
    with pytest.raises(ErroValidacao) as erro:
        clube.salvar_identidade(**dados)
    assert erro.value.campo == campo_com_erro
    assert clube.identidade().nome == 'Clube Exemplo'


def test_escudo_e_copiado_para_a_pasta_de_dados_e_pode_ser_removido(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    original = png(tmp_path / 'meu escudo.png')

    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(original))
    original.unlink()
    assert clube.caminho_escudo().read_bytes()[:4] == b'\x89PNG'

    clube.salvar_identidade('Unidos', '#000000', '#ffffff')  # None mantém o escudo
    assert clube.caminho_escudo() is not None

    clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo='')
    assert clube.caminho_escudo() is None


@pytest.mark.parametrize('conteudo', [b'nao sou imagem', b''])
def test_escudo_precisa_ser_png_ou_gif(tmp_path, clube, conteudo):
    falso = tmp_path / 'escudo.png'
    falso.write_bytes(conteudo)
    with pytest.raises(ErroValidacao) as erro:
        clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(falso))
    assert erro.value.campo == 'escudo'


def test_escudo_inexistente(clube, tmp_path):
    with pytest.raises(ErroValidacao):
        clube.salvar_identidade('Unidos', '#000000', '#ffffff', escudo=str(tmp_path / 'nada.png'))


def test_arquivo_de_identidade_corrompido(tmp_path):
    (tmp_path / 'clube.json').write_text('{', encoding='utf-8')
    with pytest.raises(ErroDados):
        Clube.em_pasta(tmp_path).identidade()
