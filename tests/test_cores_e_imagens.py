import pytest

from myclub.cores import contraste, escurecer, legivel_no_fundo_claro, misturar, paleta, texto_sobre
from myclub.imagens import tamanho_imagem
from tests.test_identidade import png


def test_texto_sobre_fundo_escuro_e_claro():
    assert texto_sobre('#0f2340') == '#ffffff'
    assert texto_sobre('#f2c94c') == '#1f2933'


def test_contraste_preto_no_branco_e_21():
    assert contraste('#000000', '#ffffff') == pytest.approx(21)


def test_escurecer_e_misturar():
    assert escurecer('#c8102e', 0.5) == '#640817'
    assert misturar('#000000', '#ffffff', 0.5) == '#808080'


def test_cor_clara_demais_para_texto_cai_para_uma_alternativa():
    assert legivel_no_fundo_claro('#c8102e', alternativa='#0f2340') == '#c8102e'
    assert legivel_no_fundo_claro('#f2c94c', alternativa='#0f2340') == '#0f2340'


def test_tamanho_de_png_e_gif(tmp_path):
    assert tamanho_imagem(png(tmp_path / 'a.png', 120, 80)) == (120, 80)
    gif = tmp_path / 'a.gif'
    gif.write_bytes(b'GIF89a' + (64).to_bytes(2, 'little') + (32).to_bytes(2, 'little') + b'\x00' * 10)
    assert tamanho_imagem(gif) == (64, 32)


def test_arquivo_que_nao_e_imagem(tmp_path):
    falso = tmp_path / 'x.png'
    falso.write_bytes(b'oi')
    with pytest.raises(ValueError):
        tamanho_imagem(falso)


def test_paleta_do_clube_com_cores_escuras_usa_texto_branco_e_titulo_na_cor_principal():
    cores = paleta('#0f2340', '#c8102e')
    assert cores.principal == '#0f2340'
    assert cores.texto_sobre_principal == '#ffffff'
    assert cores.texto_sobre_destaque == '#ffffff'
    assert cores.titulo == '#0f2340'


def test_paleta_com_cor_clara_troca_o_texto_e_o_titulo_por_cores_legiveis():
    cores = paleta('#f2c94c', '#fff59d')
    assert cores.texto_sobre_principal == '#1f2933'
    assert cores.titulo == '#1f2933'
    assert cores.destaque_texto == '#1f2933'
