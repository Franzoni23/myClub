from pathlib import Path

from myclub.pastas import pasta_de_dados

CODIGO = Path('/projeto')
CASA = Path('/home/fulano')


def test_rodando_pelo_codigo_os_dados_ficam_na_pasta_do_projeto():
    assert pasta_de_dados(empacotado=False, plataforma='win32', ambiente={}, codigo=CODIGO, casa=CASA) == Path(
        '/projeto/dados'
    )


def test_exe_no_windows_usa_o_appdata():
    ambiente = {'APPDATA': r'C:\Users\Fulano\AppData\Roaming'}
    pasta = pasta_de_dados(empacotado=True, plataforma='win32', ambiente=ambiente, codigo=CODIGO, casa=CASA)
    assert pasta == Path(r'C:\Users\Fulano\AppData\Roaming') / 'myClub'


def test_exe_no_windows_sem_appdata_usa_a_pasta_do_usuario():
    pasta = pasta_de_dados(empacotado=True, plataforma='win32', ambiente={}, codigo=CODIGO, casa=CASA)
    assert pasta == CASA / 'AppData' / 'Roaming' / 'myClub'


def test_app_no_mac_usa_application_support():
    pasta = pasta_de_dados(empacotado=True, plataforma='darwin', ambiente={}, codigo=CODIGO, casa=CASA)
    assert pasta == CASA / 'Library' / 'Application Support' / 'myClub'


def test_app_no_linux_segue_o_xdg():
    assert pasta_de_dados(empacotado=True, plataforma='linux', ambiente={}, codigo=CODIGO, casa=CASA) == (
        CASA / '.local' / 'share' / 'myClub'
    )
    ambiente = {'XDG_DATA_HOME': '/dados'}
    assert pasta_de_dados(empacotado=True, plataforma='linux', ambiente=ambiente, codigo=CODIGO, casa=CASA) == Path(
        '/dados/myClub'
    )
