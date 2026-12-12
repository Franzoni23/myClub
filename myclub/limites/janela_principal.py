from datetime import date

import PySimpleGUI as sg

from myclub.apresentacao import (
    COLUNAS_ELENCO,
    COLUNAS_PARTIDAS,
    COLUNAS_RANKING,
    COLUNAS_RETROSPECTO,
    SIGLAS,
    TODAS,
)
from myclub.cores import legivel_no_fundo_claro, texto_sobre
from myclub.entidades.elenco import PRINCIPAL
from myclub.entidades.estatistica import ESTATISTICAS
from myclub.entidades.identidade import Identidade
from myclub.entidades.jogador import POSICOES
from myclub.entidades.validacao import COR_HEX

from . import desenho_graficos, tema
from .tema import botao, dica, rotulo, tabela, titulo_secao

RANKINGS = {e.chave: e.ranking for e in ESTATISTICAS}
TAMANHO_GOLS = (640, 400)
TAMANHO_ARTILHARIA = (400, 400)


def _numero_do_topo(titulo, chave):
    return sg.Column(
        [
            [
                sg.Text(
                    '0',
                    key=chave,
                    font=tema.FONTE_NUMERO,
                    text_color=tema.CORES.texto_sobre_principal,
                    background_color=tema.CORES.principal,
                )
            ],
            [
                sg.Text(
                    titulo,
                    font=tema.FONTE_PEQUENA,
                    text_color=tema.CORES.suave_sobre_principal,
                    background_color=tema.CORES.principal,
                )
            ],
        ],
        background_color=tema.CORES.principal,
        element_justification='center',
        pad=(14, 0),
    )


def _topo(nome):
    marca = sg.Column(
        [
            [
                sg.Text(
                    nome,
                    font=tema.FONTE_TITULO,
                    text_color=tema.CORES.texto_sobre_principal,
                    background_color=tema.CORES.principal,
                )
            ],
            [
                sg.Text(
                    'Elenco, partidas e estatísticas do time',
                    font=tema.FONTE_PEQUENA,
                    text_color=tema.CORES.suave_sobre_principal,
                    background_color=tema.CORES.principal,
                )
            ],
        ],
        background_color=tema.CORES.principal,
    )
    escudo = (
        [tema.imagem_escudo(tema.ESCUDO, background_color=tema.CORES.principal, pad=((10, 0), 8))]
        if tema.ESCUDO
        else []
    )
    numeros = [
        _numero_do_topo('Jogos', 'topo_jogos'),
        _numero_do_topo('Vitórias', 'topo_vitorias'),
        _numero_do_topo('Empates', 'topo_empates'),
        _numero_do_topo('Derrotas', 'topo_derrotas'),
        _numero_do_topo('Gols pró', 'topo_gols_pro'),
        _numero_do_topo('Gols contra', 'topo_gols_contra'),
    ]
    return sg.Column(
        [[*escudo, marca, sg.Push(background_color=tema.CORES.principal), *numeros]],
        background_color=tema.CORES.principal,
        expand_x=True,
        pad=(0, 0),
        element_justification='left',
    )


def _aba_elenco():
    return [
        [
            sg.Text('Buscar'),
            sg.Input(key='busca', size=(24, 1), enable_events=True, tooltip='Nome ou número da camisa'),
            sg.Text('Posição'),
            sg.Combo(
                [TODAS, *POSICOES],
                default_value=TODAS,
                key='filtro_posicao',
                readonly=True,
                enable_events=True,
                size=(10, 1),
            ),
            sg.Push(),
            botao('Ver partidas', 'historico', 'secundario'),
            botao('Editar', 'editar_jogador', 'secundario'),
            botao('Excluir', 'excluir_jogador', 'perigo'),
            botao('+ Novo jogador', 'novo_jogador'),
        ],
        [
            tabela(
                'elenco',
                COLUNAS_ELENCO,
                [5, 30, 7, 11, 6, *[6] * len(SIGLAS)],
                'clclc' + 'c' * len(SIGLAS),
                linhas=16,
                expand_x=True,
                expand_y=True,
            )
        ],
        [
            dica(
                'Clique no título de uma coluna para ordenar. Dois cliques num jogador abrem a edição. '
                'PJ = partidas jogadas, Ass = assistências, CA/CV = cartões amarelos/vermelhos.'
            ),
            sg.Push(),
            sg.Text(
                '',
                key='contagem_elenco',
                font=tema.FONTE_PEQUENA,
                text_color=tema.TEXTO_SUAVE,
                size=(18, 1),
                justification='right',
            ),
        ],
    ]


def _aba_partidas():
    return [
        [
            dica('Mais recentes primeiro.'),
            sg.Push(),
            botao('Editar', 'editar_partida', 'secundario'),
            botao('Excluir', 'excluir_partida', 'perigo'),
            botao('+ Nova partida', 'nova_partida'),
        ],
        [tabela('partidas', COLUNAS_PARTIDAS, [11, 6, 38, 5, 40], 'lllcl', linhas=16, expand_x=True, expand_y=True)],
        [dica('Res.: V = vitória, E = empate, D = derrota. Dois cliques numa partida abrem a edição.')],
    ]


def _aba_estatisticas():
    colunas = [
        sg.Column(
            [
                [titulo_secao(titulo)],
                [
                    tabela(
                        f'ranking_{chave}', COLUNAS_RANKING, [4, 15, 5], 'llc', linhas=15, expand_x=True, expand_y=True
                    )
                ],
            ],
            expand_x=True,
            expand_y=True,
        )
        for chave, titulo in RANKINGS.items()
    ]
    return [
        colunas,
        [dica('Dois cliques num jogador mostram as partidas dele.')],
    ]


def _aba_adversarios():
    return [
        [dica('Campanha contra cada adversário, de quem mais enfrentamos para quem menos.')],
        [
            tabela(
                'retrospecto',
                COLUNAS_RETROSPECTO,
                [30, 5, 5, 5, 5, 5, 5, 7],
                'l' + 'c' * 7,
                linhas=16,
                expand_x=True,
                expand_y=True,
            )
        ],
        [dica('J = jogos, V/E/D = vitórias, empates e derrotas, GP/GC = gols pró e contra.')],
    ]


def _aba_graficos():
    def grafico(chave, titulo, tamanho):
        return sg.Column(
            [
                [titulo_secao(titulo)],
                [
                    sg.Graph(
                        tamanho,
                        (0, 0),
                        tamanho,
                        key=chave,
                        background_color=tema.BRANCO,
                        pad=(4, 4),
                    )
                ],
            ],
            vertical_alignment='top',
        )

    return [
        [
            grafico('grafico_gols', 'Gols por partida', TAMANHO_GOLS),
            grafico('grafico_artilharia', 'Artilharia', TAMANHO_ARTILHARIA),
        ],
        [dica('Os gráficos seguem a temporada escolhida no topo.')],
    ]


def _secao_dados():
    return [
        [titulo_secao('Dados')],
        [dica('O backup inclui todos os elencos. As planilhas e o relatório usam o elenco selecionado.')],
        [
            botao('Fazer backup', 'fazer_backup', 'secundario'),
            botao('Restaurar backup', 'restaurar_backup', 'secundario'),
        ],
        [
            botao('Exportar planilhas', 'exportar_planilhas', 'secundario'),
            botao('Relatório em PDF', 'relatorio_pdf', 'secundario'),
        ],
    ]


def _aba_clube(identidade):
    def campo_cor(chave, valor):
        return [
            sg.Input(valor, key=chave, size=(9, 1), enable_events=True),
            sg.ColorChooserButton(
                'Escolher cor',
                target=chave,
                button_color=(tema.CORES.titulo, tema.BRANCO),
                border_width=0,
                font=tema.FONTE_PEQUENA,
            ),
        ]

    formulario = sg.Column(
        [
            [titulo_secao('Identidade do clube')],
            [dica('O nome, as cores e o escudo aparecem no topo, nas tabelas, nos botões e nos placares.')],
            [rotulo('Nome do clube')],
            [sg.Input(identidade.nome, key='clube_nome', size=(32, 1), enable_events=True)],
            [rotulo('Cor principal (topo e títulos das tabelas)')],
            campo_cor('clube_cor_principal', identidade.cor_principal),
            [rotulo('Cor de destaque (botões de ação e aba selecionada)')],
            campo_cor('clube_cor_destaque', identidade.cor_destaque),
            [rotulo('Escudo (imagem PNG ou GIF, opcional)')],
            [
                sg.Input(
                    identidade.escudo,
                    key='clube_escudo',
                    size=(32, 1),
                    enable_events=True,
                    readonly=True,
                    disabled_readonly_background_color=tema.BRANCO,
                ),
                sg.FileBrowse(
                    'Procurar',
                    target='clube_escudo',
                    file_types=(('Imagens', '*.png *.gif'),),
                    button_color=(tema.CORES.titulo, tema.BRANCO),
                    font=tema.FONTE_PEQUENA,
                ),
            ],
            [botao('Remover escudo', 'remover_escudo', 'perigo')],
            [tema.mensagem_erro('clube_erro')],
            [botao('Restaurar padrão', 'padrao_clube', 'secundario'), botao('Salvar e aplicar', 'salvar_clube')],
            *_secao_dados(),
        ],
        pad=(10, 0),
        vertical_alignment='top',
    )

    previa = sg.Column(
        [
            [titulo_secao('Prévia')],
            [sg.Text('', key='previa_topo', font=tema.FONTE_SECAO, size=(26, 1), pad=(4, (4, 0)))],
            [sg.Text('', key='previa_cabecalho', font=tema.FONTE_NEGRITO, size=(32, 1), pad=(4, (10, 0)))],
            [
                sg.Text(
                    '  09   João da Silva             6',
                    key='previa_linha',
                    size=(32, 1),
                    pad=(4, 0),
                    background_color=tema.BRANCO,
                    text_color=tema.TEXTO,
                )
            ],
            [
                sg.Text('Elenco', key='previa_aba', font=tema.FONTE_NEGRITO, pad=(4, (12, 0))),
                sg.Text('  + Novo jogador  ', key='previa_botao', font=tema.FONTE_NEGRITO, pad=(12, (12, 0))),
            ],
            [dica('Com cores claras, o texto muda para escuro sozinho.')],
        ],
        pad=(30, 0),
        vertical_alignment='top',
    )
    return [[formulario, previa]]


class JanelaPrincipal:
    def __init__(self):
        self.__janela: sg.Window  # criada em abrir()

    def abrir(self, identidade: Identidade, aba='aba_elenco'):
        abas = sg.TabGroup(
            [
                [
                    sg.Tab('  Elenco  ', _aba_elenco(), key='aba_elenco'),
                    sg.Tab('  Partidas  ', _aba_partidas(), key='aba_partidas'),
                    sg.Tab('  Estatísticas  ', _aba_estatisticas(), key='aba_estatisticas'),
                    sg.Tab('  Adversários  ', _aba_adversarios(), key='aba_adversarios'),
                    sg.Tab('  Gráficos  ', _aba_graficos(), key='aba_graficos'),
                    sg.Tab('  Clube  ', _aba_clube(identidade), key='aba_clube'),
                ]
            ],
            key='abas',
            font=tema.FONTE_NEGRITO,
            tab_background_color='#E4E8EE',
            selected_background_color=tema.FUNDO,
            title_color=tema.TEXTO_SUAVE,
            selected_title_color=tema.CORES.destaque_texto,
            border_width=0,
            expand_x=True,
            expand_y=True,
            pad=(10, 10),
        )
        filtros = [
            sg.Text('Elenco', text_color=tema.TEXTO_SUAVE),
            sg.Combo(
                [PRINCIPAL.nome],
                default_value=PRINCIPAL.nome,
                key='elenco_ativo',
                readonly=True,
                enable_events=True,
                size=(24, 1),
            ),
            botao('+ Novo elenco', 'novo_elenco', 'secundario'),
            botao('Excluir elenco', 'excluir_elenco', 'perigo', disabled=True),
            sg.Push(),
            sg.Text('Temporada', text_color=tema.TEXTO_SUAVE),
            sg.Combo([TODAS], default_value=TODAS, key='temporada', readonly=True, enable_events=True, size=(7, 1)),
        ]
        layout = [
            [_topo(identidade.nome)],
            [sg.Column([filtros], expand_x=True, pad=(10, (8, 0)))],
            [abas],
            [sg.Text('', key='status', font=tema.FONTE_PEQUENA, text_color=tema.TEXTO_SUAVE, pad=(14, (0, 8)))],
        ]
        self.__janela = tema.janela(identidade.nome, layout, size=(1140, 760), resizable=True, margins=(0, 0))
        for chave in ('elenco', 'partidas', *(f'ranking_{item}' for item in RANKINGS)):
            self.__janela[chave].bind('<Return>', tema.EVENTO_ENTER_TABELA)
        self.__janela.set_min_size((980, 600))
        self.__janela[aba].select()
        self.atualizar_previa(identidade.nome, identidade.cor_principal, identidade.cor_destaque)
        self.__janela['busca'].set_focus()

    def identidade_digitada(self):
        j = self.__janela
        return {
            'nome': j['clube_nome'].get(),
            'cor_principal': j['clube_cor_principal'].get(),
            'cor_destaque': j['clube_cor_destaque'].get(),
        }

    def escudo_digitado(self):
        return self.__janela['clube_escudo'].get()

    def preencher_identidade(self, identidade: Identidade):
        for campo in ('nome', 'cor_principal', 'cor_destaque', 'escudo'):
            self.__janela[f'clube_{campo}'].update(getattr(identidade, campo))
        self.atualizar_previa(identidade.nome, identidade.cor_principal, identidade.cor_destaque)

    def limpar_escudo(self):
        self.__janela['clube_escudo'].update('')

    def erro_clube(self, mensagem, campo=''):
        self.__janela['clube_erro'].update(mensagem)
        if campo in ('nome', 'cor_principal', 'cor_destaque'):
            self.__janela[f'clube_{campo}'].set_focus()

    def atualizar_previa(self, nome, cor_principal, cor_destaque):
        """Mostra as cores antes de salvar. Cores ainda incompletas são ignoradas."""
        j = self.__janela
        j['previa_topo'].update(f'  {nome.strip() or "Nome do clube"}')
        if COR_HEX.fullmatch(cor_principal or ''):
            texto = texto_sobre(cor_principal)
            j['previa_topo'].update(background_color=cor_principal, text_color=texto)
            j['previa_cabecalho'].update(
                '  Nº   Nome                    Gols', background_color=cor_principal, text_color=texto
            )
        if COR_HEX.fullmatch(cor_destaque or ''):
            j['previa_botao'].update(background_color=cor_destaque, text_color=texto_sobre(cor_destaque))
            titulo = cor_principal if COR_HEX.fullmatch(cor_principal or '') else tema.TEXTO
            j['previa_aba'].update(
                text_color=legivel_no_fundo_claro(
                    cor_destaque, alternativa=legivel_no_fundo_claro(titulo, alternativa=tema.TEXTO)
                )
            )

    def ler(self):
        return self.__janela.read()

    def fechar(self):
        self.__janela.close()

    def filtros(self):
        return self.__janela['busca'].get(), self.__janela['filtro_posicao'].get()

    def mostrar_tabela(self, chave, linhas):
        self.__janela[chave].update(values=linhas)

    def mostrar_contagem_elenco(self, texto):
        self.__janela['contagem_elenco'].update(texto)

    def mostrar_campanha(self, campanha):
        for campo in ('vitorias', 'empates', 'derrotas', 'gols_pro', 'gols_contra'):
            self.__janela[f'topo_{campo}'].update(getattr(campanha, campo))
        self.__janela['topo_jogos'].update(campanha.partidas)

    def indicar_ordem(self, coluna, crescente):
        """Mostra ▲ ou ▼ no título da coluna usada para ordenar o elenco."""
        arvore = self.__janela['elenco'].Widget
        for indice, titulo in enumerate(COLUNAS_ELENCO):
            seta = (' ▲' if crescente else ' ▼') if indice == coluna else ''
            arvore.heading(titulo, text=titulo + seta)

    def clicou_numa_linha(self, chave):
        """Falso quando o duplo clique foi no título ou no espaço vazio da tabela."""
        linha, _ = self.__janela[chave].get_last_clicked_position()
        return linha is not None and linha >= 0

    def status(self, mensagem):
        self.__janela['status'].update(mensagem)

    def mostrar_elencos(self, opcoes, escolhido):
        self.__janela['elenco_ativo'].update(values=opcoes, value=escolhido)
        self.__janela['excluir_elenco'].update(disabled=escolhido == PRINCIPAL.nome)

    def pedir_nome_do_elenco(self):
        return sg.popup_get_text('Nome do novo elenco', title='myClub · Novo elenco', modal=True)

    def mostrar_temporadas(self, opcoes, escolhida):
        """Atualiza a lista de temporadas e mostra a `escolhida` pelo controlador.

        A escolha vem do controlador, e não do que a caixa mostra: ao reabrir a janela (depois de
        salvar a identidade ou restaurar um backup) a caixa nova começaria em "Todas".
        """
        self.__janela['temporada'].update(values=opcoes, value=escolhida if escolhida in opcoes else opcoes[0])

    def mostrar_graficos(self, gols, artilheiros):
        desenho_graficos.gols_por_partida(self.__janela['grafico_gols'], *TAMANHO_GOLS, gols)
        desenho_graficos.artilharia(self.__janela['grafico_artilharia'], *TAMANHO_ARTILHARIA, artilheiros)

    def escolher_arquivo_de_backup(self):
        return sg.popup_get_file(
            'Onde salvar o backup?',
            title='myClub · Fazer backup',
            save_as=True,
            no_window=True,
            default_extension='.zip',
            file_types=(('Backup do myClub', '*.zip'),),
            default_path=f'myclub-backup-{date.today():%Y-%m-%d}.zip',
        )

    def escolher_backup_para_restaurar(self):
        return sg.popup_get_file(
            'Qual backup restaurar?',
            title='myClub · Restaurar backup',
            no_window=True,
            file_types=(('Backup do myClub', '*.zip'),),
        )

    def escolher_arquivo_do_relatorio(self, nome_sugerido):
        return sg.popup_get_file(
            'Onde salvar o relatório?',
            title='myClub · Relatório em PDF',
            save_as=True,
            no_window=True,
            default_extension='.pdf',
            file_types=(('PDF', '*.pdf'),),
            default_path=nome_sugerido,
        )

    def escolher_pasta_para_exportar(self):
        return sg.popup_get_folder('Em qual pasta salvar as planilhas?', title='myClub · Exportar', no_window=True)
