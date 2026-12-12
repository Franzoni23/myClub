import sys

from myclub.clube import Clube
from myclub.controladores.controlador_principal import ControladorPrincipal
from myclub.erros import ErroDados
from myclub.pastas import pasta_de_dados
from myclub.registro import configurar_registro, log, tratar_erro_inesperado
from myclub.trava import AppJaAberto, travar

PASTA_DADOS = pasta_de_dados()


class SistemaGeral:
    def __init__(self, pasta_dados=PASTA_DADOS):
        self.controlador_principal = ControladorPrincipal(Clube.em_pasta(pasta_dados))

    def inicio(self):
        self.controlador_principal.executar()


def main():
    import PySimpleGUI as sg

    if len(sys.argv) == 3 and sys.argv[1] == '--verificar':  # usado pelo CI no .exe; ver myclub/verificacao.py
        from myclub.verificacao import verificar

        verificar(sys.argv[2])
        return

    # A trava vem antes do log: uma segunda cópia do app sai sem mexer em nada da pasta de dados.
    trava = None
    try:
        trava = travar(PASTA_DADOS)  # fica aberta até o app fechar
        arquivo_log = configurar_registro(PASTA_DADOS)
    except AppJaAberto as erro:
        sg.popup_error(f'{erro}\n\nUse a janela que já está aberta.', title='myClub já está aberto')
        sys.exit(1)
    except OSError as erro:  # pasta de dados sem permissão de escrita, por exemplo
        if trava is not None:
            trava.close()
        sg.popup_error(f'Não foi possível usar a pasta de dados {PASTA_DADOS}:\n{erro}', title='myClub: erro nos dados')
        sys.exit(1)
    try:
        SistemaGeral(PASTA_DADOS).inicio()
    except ErroDados as erro:
        log.error('Erro nos dados: %s', erro)
        sg.popup_error(str(erro), title='myClub: erro nos dados')
        sys.exit(1)
    except Exception as erro:
        tratar_erro_inesperado(erro, arquivo_log, lambda texto: sg.popup_error(texto, title='myClub: erro inesperado'))
        sys.exit(1)
    finally:
        trava.close()


if __name__ == '__main__':
    main()
