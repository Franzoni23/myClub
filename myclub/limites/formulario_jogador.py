import PySimpleGUI as sg

from myclub.entidades.jogador import POSICOES
from myclub.entidades.partida import FORMATO_DATA

from . import tema
from .tema import botao, mensagem_erro, rotulo, titulo_secao

CAMPOS = ('nome', 'numero', 'nascimento', 'posicao')


class FormularioJogador:
    def __init__(self, titulo, campos, numeros_livres):
        self.__titulo = titulo
        self.__campos = campos
        self.__numeros = numeros_livres
        self.__janela: sg.Window  # criada em abrir()

    def abrir(self):
        c = self.__campos
        layout = [
            [titulo_secao(self.__titulo)],
            [rotulo('Nome completo')],
            [sg.Input(c['nome'], key='nome', size=(36, 1))],
            [
                sg.Column(
                    [
                        [rotulo('Número')],
                        [sg.Combo(self.__numeros, default_value=c['numero'], key='numero', size=(6, 1))],
                    ],
                    pad=(0, 0),
                ),
                sg.Column(
                    [
                        [rotulo('Posição')],
                        [
                            sg.Combo(
                                list(POSICOES), default_value=c['posicao'], key='posicao', readonly=True, size=(12, 1)
                            )
                        ],
                    ],
                    pad=(0, 0),
                ),
            ],
            [rotulo('Nascimento (dd/mm/aaaa)')],
            [
                sg.Input(c['nascimento'], key='nascimento', size=(12, 1)),
                sg.CalendarButton(
                    'Calendário',
                    target='nascimento',
                    format=FORMATO_DATA,
                    default_date_m_d_y=(1, 1, 2000),
                    button_color=(tema.CORES.titulo, tema.BRANCO),
                    border_width=0,
                    font=tema.FONTE_PEQUENA,
                ),
            ],
            [mensagem_erro()],
            [sg.Push(), botao('Cancelar', 'cancelar', 'secundario'), botao('Salvar', 'salvar', bind_return_key=True)],
        ]
        self.__janela = tema.janela(
            self.__titulo, layout, modal=True, margins=(16, 12), enable_close_attempted_event=True
        )
        self.__janela.bind('<Escape>', 'cancelar')
        self.__janela['nome'].set_focus()

    def ler(self):
        """Devolve (evento, campos). Fechar no X, Esc ou Cancelar devolvem o evento 'cancelar'.

        A janela só fecha em `fechar()`, para o controlador poder perguntar se descarta o que foi digitado.
        """
        evento, valores = self.__janela.read()
        if valores is None:  # a janela já foi fechada
            return 'cancelar', None
        campos = {campo: str(valores[campo] or '') for campo in CAMPOS}
        if evento in ('cancelar', sg.WINDOW_CLOSE_ATTEMPTED_EVENT):
            return 'cancelar', campos
        return evento, campos

    def mostrar_erro(self, mensagem, campo):
        self.__janela['erro'].update(mensagem)
        if campo in CAMPOS:
            self.__janela[campo].set_focus()

    def fechar(self):
        self.__janela.close()
