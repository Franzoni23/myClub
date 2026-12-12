import PySimpleGUI as sg

from myclub.apresentacao import COLUNAS_HISTORICO, SIGLAS
from myclub.entidades.estatistica import ESTATISTICAS

from . import tema
from .tema import botao, tabela, titulo_secao

FILTROS_HISTORICO = {'Todas as partidas': None, **{e.filtro: e.chave for e in ESTATISTICAS}}


def confirmar(mensagem, acao='Excluir'):
    layout = [
        [sg.Text(mensagem, font=tema.FONTE, pad=(16, (16, 8)))],
        [sg.Push(), botao('Cancelar', 'nao', 'secundario'), botao(acao, 'sim'), sg.Push()],
    ]
    janela = tema.janela('Confirmação', layout, modal=True, element_justification='center')
    janela.bind('<Escape>', 'nao')
    evento, _ = janela.read()
    janela.close()
    return evento == 'sim'


class HistoricoJogador:
    """Partidas de um jogador, com filtro por gols e cartões."""

    def __init__(self, nome, resumo, filtro_inicial=None):
        self.__nome = nome
        self.__resumo = resumo
        self.__filtro_inicial = next(
            (rotulo for rotulo, chave in FILTROS_HISTORICO.items() if chave == filtro_inicial),
            'Todas as partidas',
        )
        self.__janela: sg.Window  # criada em abrir()

    def abrir(self):
        layout = [
            [titulo_secao(self.__nome)],
            [sg.Text(self.__resumo, text_color=tema.TEXTO_SUAVE)],
            [
                sg.Text('Mostrar'),
                sg.Combo(
                    list(FILTROS_HISTORICO),
                    default_value=self.__filtro_inicial,
                    key='filtro',
                    readonly=True,
                    enable_events=True,
                    size=(20, 1),
                ),
            ],
            [
                tabela(
                    'historico',
                    COLUNAS_HISTORICO,
                    [11, 6, 40, 5, *[4] * len(SIGLAS)],
                    'lllc' + 'c' * len(SIGLAS),
                    linhas=12,
                    expand_x=True,
                    expand_y=True,
                )
            ],
            [sg.Push(), botao('Fechar', 'fechar', 'secundario')],
        ]
        self.__janela = tema.janela(f'Partidas de {self.__nome}', layout, modal=True, resizable=True)
        self.__janela.bind('<Escape>', 'fechar')

    def filtro(self):
        return FILTROS_HISTORICO[self.__janela['filtro'].get()]

    def mostrar(self, linhas):
        self.__janela['historico'].update(values=linhas)

    def ler(self):
        return self.__janela.read()

    def fechar(self):
        self.__janela.close()
