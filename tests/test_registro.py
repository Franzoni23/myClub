import logging

from myclub.registro import configurar_registro, tratar_erro_inesperado


def test_erro_inesperado_vai_para_o_log_e_o_usuario_e_avisado(tmp_path):
    arquivo = configurar_registro(tmp_path)
    avisos = []
    try:
        raise ZeroDivisionError('divisão por zero')
    except ZeroDivisionError as erro:
        tratar_erro_inesperado(erro, arquivo, avisos.append)
    logging.shutdown()

    texto = arquivo.read_text(encoding='utf-8')
    assert 'ZeroDivisionError' in texto
    assert 'Traceback' in texto
    assert len(avisos) == 1
    assert str(arquivo) in avisos[0]


def test_log_fica_na_pasta_de_dados(tmp_path):
    assert configurar_registro(tmp_path / 'dados') == tmp_path / 'dados' / 'myclub.log'
