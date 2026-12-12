import PySimpleGUI as sg

from myclub.apresentacao import COLUNAS_DISPONIVEIS, COLUNAS_PRESENTES, SIGLAS
from myclub.entidades.estatistica import ESTATISTICAS
from myclub.entidades.partida import CASA, FORA, FORMATO_DATA

from . import tema
from .tema import botao, dica, mensagem_erro, rotulo, tabela, titulo_secao

CAMPOS = ('data', 'adversario', 'gols_adversario', 'gols_contra_do_adversario', 'local')


def _campos_de_estatistica():
    """Um contador para cada estatística (Gols, Ass, CA, CV), de 0 até o limite por partida."""
    campos = []
    for item in ESTATISTICAS:
        campos += [
            sg.Text(item.sigla),
            sg.Spin(list(range(item.maximo + 1)), initial_value=0, key=item.chave, size=(len(str(item.maximo)) + 1, 1)),
        ]
    return campos


class FormularioPartida:
    def __init__(self, titulo, campos):
        self.__titulo = titulo
        self.__campos = campos
        self.__janela: sg.Window  # criada em abrir()

    def abrir(self):
        c = self.__campos
        dados = [
            sg.Column(
                [
                    [rotulo('Data')],
                    [
                        sg.Input(c['data'], key='data', size=(11, 1)),
                        sg.CalendarButton(
                            'Calendário',
                            target='data',
                            format=FORMATO_DATA,
                            button_color=(tema.CORES.titulo, tema.BRANCO),
                            border_width=0,
                            font=tema.FONTE_PEQUENA,
                        ),
                    ],
                ],
                pad=(0, 0),
            ),
            sg.Column(
                [
                    [rotulo('Local')],
                    [
                        sg.Radio(CASA, 'local', key='casa', default=c['local'] == CASA, enable_events=True),
                        sg.Radio(FORA, 'local', key='fora', default=c['local'] == FORA, enable_events=True),
                    ],
                ],
                pad=((16, 0), 0),
            ),
            sg.Column(
                [
                    [rotulo('Adversário')],
                    [sg.Input(c['adversario'], key='adversario', size=(24, 1), enable_events=True)],
                ],
                pad=((16, 0), 0),
            ),
            sg.Column(
                [
                    [rotulo('Gols do adversário')],
                    [sg.Input(c['gols_adversario'], key='gols_adversario', size=(5, 1), enable_events=True)],
                ],
                pad=((16, 0), 0),
            ),
            sg.Column(
                [
                    [rotulo('Gols contra deles')],
                    [
                        sg.Input(
                            c['gols_contra_do_adversario'],
                            key='gols_contra_do_adversario',
                            size=(5, 1),
                            enable_events=True,
                            tooltip='Gols contra feitos pelo adversário. Contam para o nosso placar.',
                        )
                    ],
                ],
                pad=((16, 0), 0),
            ),
        ]
        placar = sg.Text(
            '',
            key='placar',
            font=tema.FONTE_NUMERO,
            text_color=tema.CORES.texto_sobre_principal,
            background_color=tema.CORES.principal,
            pad=(0, 0),
            expand_x=True,
            justification='center',
        )
        elenco = sg.Column(
            [
                [titulo_secao('Elenco')],
                [tabela('disponiveis', COLUNAS_DISPONIVEIS, [5, 24, 10], 'cll', linhas=11)],
                [*_campos_de_estatistica(), sg.Push(), botao('Adicionar  ▶', 'adiciona')],
            ],
            pad=(0, 0),
        )
        presentes = sg.Column(
            [
                [titulo_secao('Presentes', chave='titulo_presentes')],
                [
                    tabela(
                        'presentes', COLUNAS_PRESENTES, [5, 24, *[4] * len(SIGLAS)], 'cl' + 'c' * len(SIGLAS), linhas=11
                    )
                ],
                [sg.Push(), botao('◀  Retirar', 'retira', 'secundario')],
            ],
            pad=((16, 0), 0),
        )

        layout = [
            [titulo_secao(self.__titulo)],
            dados,
            [sg.Column([[placar]], background_color=tema.CORES.principal, expand_x=True, pad=(0, (12, 4)))],
            [elenco, presentes],
            [dica('Dois cliques num jogador também adicionam ou retiram. Dois amarelos já contam um vermelho.')],
            [dica('O placar do time soma os gols dos presentes e os gols contra feitos pelo adversário.')],
            [mensagem_erro()],
            [sg.Push(), botao('Cancelar', 'cancelar', 'secundario'), botao('Salvar partida', 'salvar')],
        ]
        self.__janela = tema.janela(
            self.__titulo, layout, modal=True, margins=(16, 12), enable_close_attempted_event=True
        )
        self.__janela.bind('<Escape>', 'cancelar')
        for chave in ('disponiveis', 'presentes'):
            self.__janela[chave].bind('<Return>', tema.EVENTO_ENTER_TABELA)

    def ler(self):
        """Devolve (evento, valores). Fechar no X, Esc ou Cancelar devolvem o evento 'cancelar'.

        A janela só fecha em `fechar()`, para o controlador poder perguntar se descarta as alterações.
        """
        evento, valores = self.__janela.read()
        if valores is None:  # a janela já foi fechada
            return 'cancelar', None
        valores['local'] = CASA if valores['casa'] else FORA
        if evento in ('cancelar', sg.WINDOW_CLOSE_ATTEMPTED_EVENT):
            return 'cancelar', valores
        if isinstance(evento, tuple):  # clique simples numa tabela: só seleção
            evento = 'clique'
        elif isinstance(evento, str) and evento.endswith(tema.EVENTO_ENTER_TABELA):
            evento = evento.removesuffix(tema.EVENTO_ENTER_TABELA)
        elif evento in ('disponiveis', 'presentes'):
            linha, _ = self.__janela[evento].get_last_clicked_position()
            if linha is None or linha < 0:  # duplo clique no título ou fora das linhas
                evento = 'clique'
        return evento, valores

    def campos(self, valores):
        return {campo: str(valores[campo]) for campo in CAMPOS}

    def mostrar_jogadores(self, disponiveis, presentes, qtd_presentes):
        self.__janela['disponiveis'].update(values=disponiveis)
        self.__janela['presentes'].update(values=presentes)
        self.__janela['titulo_presentes'].update(f'Presentes ({qtd_presentes})')
        for item in ESTATISTICAS:
            self.__janela[item.chave].update(0)

    def mostrar_placar(self, texto):
        self.__janela['placar'].update(texto)

    def mostrar_erro(self, mensagem, campo=''):
        self.__janela['erro'].update(mensagem)
        if campo in ('data', 'adversario', 'gols_adversario', 'gols_contra_do_adversario'):
            self.__janela[campo].set_focus()

    def fechar(self):
        self.__janela.close()
