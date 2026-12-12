"""Fluxos das janelas, testados com telas falsas (sem abrir janelas)."""

import pytest

from myclub.apresentacao import TODAS
from myclub.controladores.controlador_dados import ControladorDados
from myclub.controladores.controlador_identidade import ControladorIdentidade
from myclub.controladores.controlador_jogadores import ControladorJogadores
from myclub.controladores.controlador_partidas import ControladorPartidas
from myclub.controladores.controlador_principal import ControladorPrincipal
from myclub.dao.base import PASTA_RECUPERACAO
from myclub.erros import ErroValidacao
from myclub.limites.formulario_partida import CAMPOS as CAMPOS_PARTIDA
from tests.telas_falsas import FabricaDeTelas, TelaFalsa


@pytest.fixture
def elenco(clube):
    clube.cadastrar_jogador('Artilheiro', '09', '01/01/2000', 'Atacante')
    clube.cadastrar_jogador('Volante Bravo', '05', '01/01/1995', 'Volante')
    return clube


def id_de(clube, numero):
    return next(j.id for j in clube.jogadores() if j.numero == numero)


# ------------------------------------------------------------------ partidas

CAMPOS_VALIDOS = {
    'data': '04/10/2020',
    'adversario': 'rival',
    'gols_adversario': '1',
    'gols_contra_do_adversario': '0',
    'local': 'Casa',
}


def valores(disponiveis=(), presentes=(), gols=0, assistencias=0, cartoes_amarelos=0, cartoes_vermelhos=0, **campos):
    """O que a tela de partida devolve em `ler()`: campos, seleção das listas e contadores."""
    return {
        **CAMPOS_VALIDOS,
        **campos,
        'disponiveis': list(disponiveis),
        'presentes': list(presentes),
        'gols': gols,
        'assistencias': assistencias,
        'cartoes_amarelos': cartoes_amarelos,
        'cartoes_vermelhos': cartoes_vermelhos,
    }


def fabrica_de_partida(*roteiro):
    return FabricaDeTelas(
        roteiro,
        fim=('cancelar', None),
        respostas={'campos': lambda v: {campo: str(v[campo]) for campo in CAMPOS_PARTIDA}},
    )


def test_nova_partida_com_presentes_mostra_o_placar_e_salva(elenco):
    # Elenco disponível em ordem de posição: 0 = Volante Bravo, 1 = Artilheiro.
    telas = fabrica_de_partida(
        ('adiciona', valores(disponiveis=[1], gols=2)),
        ('disponiveis', valores(disponiveis=[0], cartoes_amarelos=1)),
        ('salvar', valores()),
    )
    mensagem = ControladorPartidas(elenco, nova_tela=telas).formulario(None)

    assert mensagem == 'Partida contra Rival salva.'
    [partida] = elenco.partidas()
    assert (partida.gols_pro, partida.gols_adversario) == (2, 1)
    assert elenco.estatisticas(id_de(elenco, '05')).cartoes_amarelos == 1
    assert telas.tela.mostrado('mostrar_placar')[-1] == ('Clube Exemplo 2 x 1 Rival',)
    assert telas.tela.mostrado('mostrar_jogadores')[-1][2] == 2  # dois presentes
    assert telas.tela.mostrado('fechar') == [()]


def test_gol_contra_digitado_aparece_na_previa_do_placar(elenco):
    telas = fabrica_de_partida(('gols_contra_do_adversario', valores(gols_contra_do_adversario='1')))
    ControladorPartidas(elenco, nova_tela=telas, confirmar=lambda *a: True).formulario(None)
    assert telas.tela.mostrado('mostrar_placar')[-1] == ('Clube Exemplo 1 x 1 Rival',)


def test_adicionar_sem_selecionar_mostra_erro_e_cancelar_nao_salva_nada(elenco):
    telas = fabrica_de_partida(('adiciona', valores()), ('cancelar', None))
    assert ControladorPartidas(elenco, nova_tela=telas, confirmar=lambda *a: True).formulario(None) == ''
    assert ('Selecione um jogador do elenco para adicionar.', '') in telas.tela.mostrado('mostrar_erro')
    assert elenco.partidas() == []


def test_erro_ao_salvar_aponta_o_campo_e_a_janela_continua_aberta(elenco):
    telas = fabrica_de_partida(('salvar', valores(data='')), ('salvar', valores()))
    ControladorPartidas(elenco, nova_tela=telas).formulario(None)
    assert ('Escolha uma data válida.', 'data') in telas.tela.mostrado('mostrar_erro')
    assert len(elenco.partidas()) == 1


def test_retirar_presente_na_edicao_so_vale_depois_de_salvar(elenco):
    partida = elenco.nova_partida()
    elenco.adicionar_presente(partida, id_de(elenco, '09'), gols=1)
    elenco.salvar_partida(partida, data='04/10/2020', adversario='Rival', gols_adversario='0', local='Casa')

    cancelada = fabrica_de_partida(('presentes', valores(presentes=[0])), ('cancelar', None))
    ControladorPartidas(elenco, nova_tela=cancelada, confirmar=lambda *a: True).formulario(partida.id)
    assert len(elenco.partida(partida.id).presentes) == 1

    salva = fabrica_de_partida(('retira', valores(presentes=[0])), ('salvar', valores()))
    ControladorPartidas(elenco, nova_tela=salva).formulario(partida.id)
    assert elenco.partida(partida.id).presentes == []


def test_janela_de_partida_fechada_nao_pergunta_se_descarta(elenco):
    def nao_deveria_perguntar(*args):
        raise AssertionError('perguntou com a janela já fechada')

    telas = fabrica_de_partida(('adversario', valores(adversario='Outro time')), ('cancelar', None))
    assert ControladorPartidas(elenco, nova_tela=telas, confirmar=nao_deveria_perguntar).formulario(None) == ''
    assert elenco.partidas() == []


def test_cancelar_partida_com_presente_novo_pede_para_descartar(elenco):
    perguntas = []
    respostas = iter([False, True])

    def confirmar(mensagem, acao):
        perguntas.append((mensagem, acao))
        return next(respostas)

    telas = fabrica_de_partida(
        ('adiciona', valores(disponiveis=[1], gols=1)),
        ('cancelar', valores()),  # recusa descartar: continua no formulário
        ('cancelar', valores()),
    )
    ControladorPartidas(elenco, nova_tela=telas, confirmar=confirmar).formulario(None)

    assert perguntas == [('Descartar as alterações desta partida?', 'Descartar')] * 2
    assert telas.tela.mostrado('fechar') == [()]
    assert elenco.partidas() == []


def test_cancelar_partida_com_campo_mudado_pede_para_descartar(elenco):
    partida = elenco.salvar_partida(
        elenco.nova_partida(), data='04/10/2020', adversario='Rival', gols_adversario='1', local='Casa'
    )
    perguntas = []
    telas = fabrica_de_partida(('cancelar', valores(gols_adversario='3')))
    ControladorPartidas(elenco, nova_tela=telas, confirmar=lambda *a: perguntas.append(a) or True).formulario(
        partida.id
    )
    assert len(perguntas) == 1


def test_cancelar_partida_sem_mudancas_nao_pergunta(elenco):
    partida = elenco.salvar_partida(
        elenco.nova_partida(), data='04/10/2020', adversario='Rival', gols_adversario='1', local='Casa'
    )
    telas = fabrica_de_partida(('cancelar', valores(adversario='Rival')))
    ControladorPartidas(elenco, nova_tela=telas, confirmar=pytest.fail).formulario(partida.id)


def test_excluir_partida_so_depois_de_confirmar(elenco):
    partida = elenco.salvar_partida(
        elenco.nova_partida(), data='04/10/2020', adversario='Rival', gols_adversario='0', local='Casa'
    )
    assert ControladorPartidas(elenco, confirmar=lambda mensagem: False).excluir(partida.id) == ''
    assert len(elenco.partidas()) == 1
    assert ControladorPartidas(elenco, confirmar=lambda mensagem: True).excluir(partida.id) == 'Partida excluída.'
    assert elenco.partidas() == []


# ----------------------------------------------------------------- jogadores

NOVO = {'nome': 'pedro de souza', 'numero': '21', 'nascimento': '28/02/2001', 'posicao': 'Meia'}


def test_cadastro_com_erro_mostra_a_mensagem_e_depois_salva(clube):
    telas = FabricaDeTelas([('salvar', {**NOVO, 'nascimento': '31/02/2001'}), ('salvar', NOVO)], fim=('cancelar', None))
    mensagem = ControladorJogadores(clube, novo_formulario=telas).formulario(None)
    assert mensagem == 'Pedro de Souza salvo.'
    assert telas.tela.mostrado('mostrar_erro') == [('Data de nascimento inválida. Use dd/mm/aaaa.', 'nascimento')]
    assert [j.nome for j in clube.jogadores()] == ['Pedro de Souza']


def test_cancelar_cadastro_com_algo_digitado_pede_para_descartar(clube):
    perguntas = []
    respostas = iter([False, True])

    def confirmar(mensagem, acao):
        perguntas.append((mensagem, acao))
        return next(respostas)

    digitado = {'nome': 'pedro', 'numero': '', 'nascimento': '', 'posicao': ''}
    telas = FabricaDeTelas([('cancelar', digitado), ('cancelar', digitado)])
    assert ControladorJogadores(clube, novo_formulario=telas, confirmar=confirmar).formulario(None) == ''
    assert perguntas == [('Descartar as alterações deste jogador?', 'Descartar')] * 2
    assert clube.jogadores() == []


def test_cancelar_sem_mudancas_ou_com_a_janela_ja_fechada_nao_pergunta(elenco):
    jogador = id_de(elenco, '09')
    sem_mudancas = {'nome': 'Artilheiro', 'numero': '09', 'nascimento': '01/01/2000', 'posicao': 'Atacante'}
    for fim in [('cancelar', sem_mudancas), ('cancelar', None)]:
        telas = FabricaDeTelas([fim])
        ControladorJogadores(elenco, novo_formulario=telas, confirmar=pytest.fail).formulario(jogador)


def test_edicao_oferece_o_proprio_numero_como_livre(elenco):
    telas = FabricaDeTelas(fim=('cancelar', None))
    ControladorJogadores(elenco, novo_formulario=telas).formulario(id_de(elenco, '09'))
    titulo, campos, livres = telas.criadas[0][0]
    assert titulo == 'Editar jogador'
    assert campos['nome'] == 'Artilheiro'
    assert '09' in livres and '05' not in livres


def test_historico_filtra_as_partidas_pela_estatistica_escolhida(elenco):
    for dia, gols in (('04/10/2020', 0), ('11/10/2020', 2)):
        partida = elenco.nova_partida()
        elenco.adicionar_presente(partida, id_de(elenco, '09'), gols=gols)
        elenco.salvar_partida(partida, data=dia, adversario='Rival', gols_adversario='0', local='Casa')

    telas = FabricaDeTelas([('fechar', None)], respostas={'filtro': 'gols'})
    ControladorJogadores(elenco, novo_historico=telas).historico(id_de(elenco, '09'), filtro='gols')

    nome, resumo = telas.criadas[0][0]
    assert nome == 'Artilheiro'
    assert '2 partidas' in resumo and '2 Gols' in resumo
    assert telas.tela.criada_com == {'filtro_inicial': 'gols'}
    [(linhas,)] = telas.tela.mostrado('mostrar')
    assert [linha[0] for linha in linhas] == ['11/10/2020']


# ------------------------------------------------------------ janela principal


def janela_principal(roteiro, **respostas):
    return TelaFalsa(roteiro, respostas={'filtros': ('', 'Todas'), 'clicou_numa_linha': True, **respostas})


def test_calendario_apenas_preenche_e_enter_da_tabela_abre_edicao(elenco):
    jogador = id_de(elenco, '05')
    campos = {'nome': 'Volante Novo', 'numero': '05', 'nascimento': '01/01/1995', 'posicao': 'Volante'}
    formularios = FabricaDeTelas([('Calendário', {**campos, 'nome': 'Não salvar'}), ('salvar', campos)])
    ctrl_jogadores = ControladorJogadores(elenco, novo_formulario=formularios)
    tela = janela_principal(
        [('elenco', {'elenco': [0]}), ('elenco+ENTER+', {'elenco': [0]})],
        clicou_numa_linha=False,
    )
    ControladorPrincipal(elenco, tela=tela, jogadores=ctrl_jogadores, aplicar_tema=lambda *a: None).executar()
    assert elenco.jogador(jogador).nome == 'Volante Novo'
    assert len(formularios.criadas) == 1


def test_excluir_jogador_confirmado_e_historico_de_id_inexistente(elenco):
    jogador = id_de(elenco, '05')
    assert ControladorJogadores(elenco, confirmar=lambda *_: False).excluir(jogador) == ''
    assert elenco.jogador(jogador) is not None
    ctrl = ControladorJogadores(elenco, confirmar=lambda *_: True)
    assert 'excluído' in ctrl.excluir(jogador)
    assert elenco.jogador(jogador) is None
    assert ctrl.historico(jogador) == 'Jogador não encontrado.'


def test_busca_atualiza_a_tabela_do_elenco(elenco):
    buscas = iter([('', 'Todas'), ('volante', 'Todas')])
    tela = janela_principal([('busca', {})], filtros=lambda: next(buscas))
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()
    tabelas = [linhas for nome, linhas in tela.mostrado('mostrar_tabela') if nome == 'elenco']
    assert len(tabelas[0]) == 2
    assert [linha[1] for linha in tabelas[1]] == ['Volante Bravo']


def test_retirar_presente_sem_selecao_mostra_erro(elenco):
    fabrica = fabrica_de_partida(('retira', valores(presentes=[-1])))
    ControladorPartidas(elenco, nova_tela=fabrica).formulario(None)
    assert fabrica.tela.mostrado('mostrar_erro')[0][0] == 'Selecione um jogador da lista de presentes para retirar.'


def test_operacoes_canceladas_e_backup_recusado_sao_tratados(clube, monkeypatch):
    tela = TelaFalsa(
        respostas={
            'escolher_arquivo_de_backup': 'copia.zip',
            'escolher_pasta_para_exportar': None,
            'escolher_arquivo_do_relatorio': None,
        }
    )

    def recusar(_):
        raise ErroValidacao('backup não restaurável')

    monkeypatch.setattr(clube, 'fazer_backup', recusar)
    ctrl = ControladorDados(clube, tela)
    assert ctrl.tratar('fazer_backup') == ('backup não restaurável', False)
    assert ctrl.tratar('exportar_planilhas') == ctrl.tratar('relatorio_pdf') == ctrl.tratar('outro') == ('', False)


def test_relatorio_com_extensao_errada_exibe_aviso_e_preserva_dados(clube, tmp_path):
    destino = tmp_path / 'clube.json'
    destino.write_text('{}', encoding='utf-8')
    tela = TelaFalsa(respostas={'escolher_arquivo_do_relatorio': destino})
    mensagem, reabrir = ControladorDados(clube, tela).tratar('relatorio_pdf')
    assert '.pdf' in mensagem
    assert not reabrir
    assert destino.read_text(encoding='utf-8') == '{}'


def test_clicar_no_titulo_ordena_o_elenco_e_clicar_de_novo_inverte(elenco):
    tela = janela_principal([(('elenco', '+CLICKED+', (-1, 1)), {}), (('elenco', '+CLICKED+', (-1, 1)), {})])
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()
    nomes = [[linha[1] for linha in linhas] for chave, linhas in tela.mostrado('mostrar_tabela') if chave == 'elenco']
    assert nomes[-2] == ['Artilheiro', 'Volante Bravo']
    assert nomes[-1] == ['Volante Bravo', 'Artilheiro']
    assert tela.mostrado('indicar_ordem')[-2:] == [(1, True), (1, False)]
    assert tela.mostrado('mostrar_contagem_elenco')[-1] == ('2 jogadores',)


def test_clique_em_celula_do_elenco_nao_altera_ordem(elenco):
    tela = janela_principal([(('elenco', '+CLICKED+', (0, 1)), {})])
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert tela.mostrado('indicar_ordem') == []


def test_identidade_ignora_evento_desconhecido(clube):
    assert not ControladorIdentidade(clube, TelaFalsa()).tratar('outro')


def test_historico_atualiza_ao_trocar_filtro(elenco):
    telas = FabricaDeTelas([('filtro', None), ('fechar', None)], respostas={'filtro': 'gols'})
    ControladorJogadores(elenco, novo_historico=telas).historico(id_de(elenco, '09'))
    assert len(telas.tela.mostrado('mostrar')) == 2


def test_acao_sem_jogador_selecionado_avisa_na_barra_de_status(elenco):
    tela = janela_principal([('editar_jogador', {'elenco': []})])
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert ('Selecione um jogador na tabela primeiro.',) in tela.mostrado('status')


def test_salvar_a_identidade_reabre_a_janela_com_as_cores_novas(clube):
    digitada = {'nome': 'Unidos da Vila', 'cor_principal': '#1a5c2e', 'cor_destaque': '#f2c94c'}
    tela = janela_principal([('salvar_clube', {})], identidade_digitada=digitada)
    temas = []
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda identidade, escudo: temas.append(identidade)).executar()

    assert clube.identidade().nome == 'Unidos da Vila'
    assert [args[1] for args in tela.mostrado('abrir')] == ['aba_elenco', 'aba_clube']
    assert [t.cor_principal for t in temas] == ['#0f2340', '#1a5c2e']
    assert ('Identidade de Unidos da Vila salva.',) in tela.mostrado('status')


def test_identidade_invalida_mostra_o_erro_na_aba_clube(clube):
    digitada = {'nome': 'Unidos da Vila', 'cor_principal': 'verde', 'cor_destaque': '#f2c94c'}
    tela = janela_principal([('salvar_clube', {})], identidade_digitada=digitada)
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert ('Cor principal inválida. Use o formato #rrggbb.', 'cor_principal') in tela.mostrado('erro_clube')
    assert clube.identidade().nome == 'Clube Exemplo'


def test_aba_clube_mostra_previa_troca_e_remove_o_escudo(clube, tmp_path):
    from myclub.entidades.identidade import Identidade
    from tests.test_identidade import png

    digitada = {'nome': 'Unidos da Vila', 'cor_principal': '#1a5c2e', 'cor_destaque': '#f2c94c'}
    escudo = png(tmp_path / 'escudo-novo.png')
    tela = janela_principal(
        [
            ('clube_nome', {}),
            ('clube_escudo', {}),
            ('salvar_clube', {}),
            ('remover_escudo', {}),
            ('padrao_clube', {}),
            ('salvar_clube', {}),
        ],
        identidade_digitada=digitada,
        escudo_digitado=str(escudo),
    )
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None).executar()

    assert tela.mostrado('atualizar_previa') == [()]  # prévia pedida ao digitar o nome
    assert tela.chamadas[[c[0] for c in tela.chamadas].index('atualizar_previa')][2] == digitada
    assert tela.mostrado('limpar_escudo') == [()]
    assert tela.mostrado('preencher_identidade') == [(Identidade(),)]
    assert len(tela.mostrado('abrir')) == 3  # as duas gravações deram certo e reabriram a janela
    assert tela.mostrado('erro_clube') == [('',)]
    assert clube.identidade().escudo == ''  # salvo de novo depois de restaurar o padrão
    assert clube.caminho_escudo() is None


# --------------------------------------------------- temporadas e gráficos


def test_escolher_a_temporada_filtra_campanha_partidas_e_graficos(elenco):
    from tests.test_clube_partidas import registrar

    registrar(elenco, '04/10/2024', {'09': {'gols': 3}}, gols_adversario='0')
    registrar(elenco, '11/10/2025', {'09': {'gols': 1}}, gols_adversario='2')
    tela = janela_principal([('temporada', {'temporada': '2025'})])
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()

    assert tela.mostrado('mostrar_temporadas')[-1] == (['Todas', '2025', '2024'], '2025')
    assert [c[0].partidas for c in tela.mostrado('mostrar_campanha')][-2:] == [2, 1]
    partidas = [linhas for chave, linhas in tela.mostrado('mostrar_tabela') if chave == 'partidas']
    assert [linha[0] for linha in partidas[-1]] == ['11/10/2025']
    gols, artilheiros = tela.mostrado('mostrar_graficos')[-1]
    assert gols == (['11/10'], [1], [2])
    assert artilheiros == [('Artilheiro', 1)]
    elenco_mostrado = [linhas for chave, linhas in tela.mostrado('mostrar_tabela') if chave == 'elenco']
    artilheiro = next(linha for linha in elenco_mostrado[-1] if linha[0] == '09')
    assert artilheiro[5] == 1  # gols do artilheiro só em 2025


def test_aba_adversarios_mostra_o_retrospecto_da_temporada(elenco):
    from tests.test_clube_partidas import registrar

    registrar(elenco, '04/10/2024', {'09': {'gols': 3}}, adversario='Vila Nova', gols_adversario='0')
    registrar(elenco, '11/10/2025', {'09': {'gols': 1}}, adversario='Vila Nova', gols_adversario='2')
    tela = janela_principal([('temporada', {'temporada': '2025'})])
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()

    retrospectos = [linhas for chave, linhas in tela.mostrado('mostrar_tabela') if chave == 'retrospecto']
    assert retrospectos[0] == [['Vila Nova', 2, 1, 0, 1, 4, 2, '+2']]
    assert retrospectos[-1] == [['Vila Nova', 1, 0, 0, 1, 1, 2, '-1']]


def test_criar_elenco_pela_janela_trata_cancelamento_nome_repetido_e_troca(clube):
    respostas = iter((None, 'Principal', 'Reserva'))
    tela = janela_principal(
        [
            ('novo_elenco', {}),
            ('novo_elenco', {}),
            ('novo_elenco', {}),
            ('elenco_ativo', {'elenco_ativo': 'Principal'}),
        ],
        pedir_nome_do_elenco=lambda: next(respostas),
    )
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert tela.mostrado('mostrar_elencos') == [
        (['Principal'], 'Principal'),
        (['Principal', 'Reserva'], 'Reserva'),
        (['Principal', 'Reserva'], 'Principal'),
    ]
    assert tela.mostrado('status') == [
        ('Já existe um elenco com esse nome.',),
        ('Elenco ativo: Reserva.',),
        ('Elenco ativo: Principal.',),
    ]


def test_excluir_elenco_so_remove_apos_confirmar_e_reinicia_temporada(clube):
    from tests.test_clube_partidas import registrar

    registrar(clube, '11/10/2024', {})
    registrar(clube, '11/10/2025', {})
    clube.criar_elenco('Reserva')
    registrar(clube, '02/10/2025', {})
    confirmacoes = []

    def confirmar(mensagem, acao):
        confirmacoes.append((mensagem, acao))
        assert clube.elenco_ativo().nome == 'Reserva'
        assert len(clube.partidas()) == 1
        return len(confirmacoes) > 1

    tela = janela_principal(
        [
            ('temporada', {'temporada': '2025'}),
            ('excluir_elenco', {}),
            ('excluir_elenco', {}),
            ('excluir_elenco', {}),
        ]
    )
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None, confirmar=confirmar).executar()
    assert len(confirmacoes) == 2
    assert all('Reserva' in mensagem and acao == 'Excluir elenco' for mensagem, acao in confirmacoes)
    assert tela.mostrado('mostrar_elencos')[-1] == (['Principal'], 'Principal')
    assert tela.mostrado('mostrar_temporadas')[-1] == ([TODAS, '2025', '2024'], TODAS)
    assert tela.mostrado('mostrar_campanha')[-1][0].partidas == 2
    assert tela.mostrado('status') == [
        ('Elenco “Reserva” excluído. Elenco ativo: Principal.',),
        ('O elenco Principal não pode ser excluído.',),
    ]


def test_nome_sugerido_do_relatorio_inclui_o_elenco(clube):
    elenco = clube.criar_elenco('Reserva')
    tela = janela_principal([('relatorio_pdf', {})])
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert tela.mostrado('escolher_arquivo_do_relatorio') == [(f'relatorio-{elenco.destino_exportacao()}-geral.pdf',)]


# ------------------------------------------------------- backup e planilhas


def test_fazer_backup_e_exportar_planilhas(elenco, tmp_path):
    tela = janela_principal(
        [('fazer_backup', {}), ('exportar_planilhas', {})],
        escolher_arquivo_de_backup=str(tmp_path / 'copia.zip'),
        escolher_pasta_para_exportar=str(tmp_path / 'planilhas'),
    )
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()

    assert (tmp_path / 'copia.zip').is_file()
    assert sorted(p.name for p in (tmp_path / 'planilhas').iterdir()) == ['elenco.csv', 'partidas.csv', 'presencas.csv']
    mensagens = [m for (m,) in tela.mostrado('status')]
    assert f'Backup salvo em {tmp_path / "copia.zip"}.' in mensagens
    assert f'Planilhas salvas em {tmp_path / "planilhas"}.' in mensagens


def test_exportacao_com_recuperacao_invalida_permite_continuar_e_tentar_outra_pasta(clube, tmp_path):
    defeituosa = tmp_path / 'defeituosa'
    pendente = defeituosa / PASTA_RECUPERACAO
    pendente.mkdir(parents=True)
    outra = tmp_path / 'planilhas'
    pastas = iter((str(defeituosa), str(outra)))
    tela = janela_principal(
        [('exportar_planilhas', {}), ('exportar_planilhas', {})], escolher_pasta_para_exportar=lambda: next(pastas)
    )
    ControladorPrincipal(clube, tela=tela, aplicar_tema=lambda *a: None).executar()
    erro, sucesso = [mensagem for (mensagem,) in tela.mostrado('status')]
    assert 'Não foi possível exportar as planilhas' in erro and str(pendente) in erro
    assert sucesso == f'Planilhas salvas em {outra}.'
    assert pendente.is_dir()
    assert (outra / 'elenco.csv').is_file()


def test_relatorio_em_pdf_da_temporada_escolhida(elenco, tmp_path):
    from tests.test_clube_partidas import registrar

    registrar(elenco, '11/10/2025', {'09': {'gols': 1}})
    sugestoes = []

    def escolher(nome_sugerido):
        sugestoes.append(nome_sugerido)
        return str(tmp_path / nome_sugerido)

    tela = janela_principal(
        [('temporada', {'temporada': '2025'}), ('relatorio_pdf', {})], escolher_arquivo_do_relatorio=escolher
    )
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()

    assert sugestoes == ['relatorio-2025.pdf']
    assert (tmp_path / 'relatorio-2025.pdf').read_bytes().startswith(b'%PDF')
    assert f'Relatório salvo em {tmp_path / "relatorio-2025.pdf"}.' in [m for (m,) in tela.mostrado('status')]


def test_cancelar_a_escolha_do_arquivo_nao_faz_nada(elenco):
    tela = janela_principal([('fazer_backup', {}), ('restaurar_backup', {})], escolher_arquivo_de_backup='')
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None).executar()
    assert len(tela.mostrado('abrir')) == 1


def test_restaurar_backup_pede_confirmacao_e_reabre_a_janela(elenco, tmp_path):
    from myclub.clube import Clube

    vazio = Clube.em_pasta(tmp_path / 'vazio').fazer_backup(tmp_path / 'vazio.zip')
    respostas = []
    tela = janela_principal(
        [('restaurar_backup', {}), ('restaurar_backup', {})], escolher_backup_para_restaurar=str(vazio)
    )
    ControladorPrincipal(
        elenco,
        tela=tela,
        aplicar_tema=lambda *a: None,
        confirmar=lambda texto, acao: respostas.append((texto, acao)) or len(respostas) > 1,
    ).executar()

    assert len(respostas) == 2  # a primeira foi recusada
    assert all(acao == 'Restaurar backup' for _, acao in respostas)
    assert elenco.jogadores() == []
    assert len(tela.mostrado('abrir')) == 2
    assert ('Backup restaurado. Os dados anteriores foram guardados na pasta backups.',) in tela.mostrado('status')


def test_backup_estragado_mostra_o_erro_e_nao_muda_nada(elenco, tmp_path):
    ruim = tmp_path / 'ruim.zip'
    ruim.write_text('não sou zip', encoding='utf-8')
    tela = janela_principal([('restaurar_backup', {})], escolher_backup_para_restaurar=str(ruim))
    ControladorPrincipal(elenco, tela=tela, aplicar_tema=lambda *a: None, confirmar=lambda *_: True).executar()
    assert len(elenco.jogadores()) == 2
    assert any('ruim.zip' in m for (m,) in tela.mostrado('status'))


# ------------------------------------------------------- erros ao gravar


def test_erro_ao_gravar_avisa_na_barra_de_status_e_o_app_continua(elenco, tmp_path, monkeypatch):
    def arquivo_aberto_no_excel(*args, **kwargs):
        raise PermissionError(13, 'Permission denied', str(tmp_path / 'planilhas' / 'elenco.csv'))

    monkeypatch.setattr('myclub.controladores.controlador_dados.exportar_planilhas', arquivo_aberto_no_excel)
    tela = janela_principal(
        [('exportar_planilhas', {}), ('excluir_jogador', {'elenco': [0]})],
        escolher_pasta_para_exportar=str(tmp_path / 'planilhas'),
    )
    jogadores = ControladorJogadores(elenco, confirmar=lambda *a: True)
    ControladorPrincipal(elenco, tela=tela, jogadores=jogadores, aplicar_tema=lambda *a: None).executar()

    mensagens = [m for (m,) in tela.mostrado('status')]
    assert any(
        m.startswith('Não foi possível gravar') and 'elenco.csv' in m and 'Feche o arquivo' in m for m in mensagens
    )
    assert len(elenco.jogadores()) == 1  # o evento seguinte ainda foi tratado


def test_mensagem_de_erro_ao_gravar_sem_arquivo():
    from myclub.erros import mensagem_de_erro_ao_gravar

    assert mensagem_de_erro_ao_gravar(OSError(28, 'No space left on device')) == (
        'Não foi possível gravar: No space left on device.'
    )


# ------------------------------------------------- histórico e temporada


def test_historico_aberto_do_ranking_segue_a_temporada_escolhida(elenco):
    from tests.test_clube_partidas import registrar

    registrar(elenco, '04/10/2024', {'09': {'gols': 3}})
    registrar(elenco, '11/10/2025', {'09': {'gols': 1}})
    historicos = FabricaDeTelas([('fechar', None)], respostas={'filtro': 'gols'})
    jogadores = ControladorJogadores(elenco, novo_historico=historicos)
    tela = janela_principal([('temporada', {'temporada': '2025'}), ('ranking_gols', {'ranking_gols': [0]})])
    ControladorPrincipal(elenco, tela=tela, jogadores=jogadores, aplicar_tema=lambda *a: None).executar()

    nome, resumo = historicos.criadas[0][0]
    assert resumo.startswith('Temporada 2025 · Camisa 09')
    assert '1 partidas' in resumo and '1 Gols' in resumo
    [(linhas,)] = historicos.tela.mostrado('mostrar')
    assert [linha[0] for linha in linhas] == ['11/10/2025']


def test_historico_de_quem_saiu_do_elenco(elenco):
    from tests.test_clube_partidas import registrar

    registrar(elenco, '04/10/2024', {'09': {'gols': 3}})
    artilheiro = id_de(elenco, '09')
    elenco.excluir_jogador(artilheiro)
    telas = FabricaDeTelas([('fechar', None)])
    jogadores = ControladorJogadores(elenco, novo_historico=telas)

    assert jogadores.historico(artilheiro) == ''
    nome, resumo = telas.criadas[0][0]
    assert nome == 'Artilheiro'
    assert resumo.startswith('Todas as temporadas · Fora do elenco · 1 partidas')
    assert jogadores.historico('nao-existe') == 'Jogador não encontrado.'
    assert jogadores.excluir('nao-existe') == 'Jogador não encontrado.'
    assert ControladorPartidas(elenco).excluir('nao-existe') == 'Partida não encontrada.'


def test_erro_de_disco_ao_salvar_a_partida_mantem_o_formulario_aberto(elenco, monkeypatch):
    salvar = elenco.salvar_partida
    tentativas = []

    def falhar_na_primeira(*args, **kwargs):
        tentativas.append(1)
        if len(tentativas) == 1:
            raise PermissionError(13, 'Permission denied', 'partidas.json')
        return salvar(*args, **kwargs)

    monkeypatch.setattr(elenco, 'salvar_partida', falhar_na_primeira)
    telas = fabrica_de_partida(
        ('adiciona', valores(disponiveis=[1], gols=2)),
        ('salvar', valores()),
        ('salvar', valores()),
    )
    mensagem = ControladorPartidas(elenco, nova_tela=telas).formulario(None)

    assert mensagem == 'Partida contra Rival salva.'
    erros = [args[0] for args in telas.tela.mostrado('mostrar_erro')]
    assert any(e.startswith('Não foi possível gravar partidas.json') for e in erros)
    [partida] = elenco.partidas()
    assert partida.gols_pro == 2  # o gol digitado antes da falha não se perdeu


def test_erro_de_disco_ao_salvar_o_jogador_mantem_o_formulario_aberto(clube, monkeypatch):
    cadastrar = clube.cadastrar_jogador
    tentativas = []

    def falhar_na_primeira(**campos):
        tentativas.append(1)
        if len(tentativas) == 1:
            raise OSError(28, 'No space left on device')
        return cadastrar(**campos)

    monkeypatch.setattr(clube, 'cadastrar_jogador', falhar_na_primeira)
    campos = {'nome': 'Fulano', 'numero': '10', 'nascimento': '01/01/2000', 'posicao': 'Meia'}
    telas = FabricaDeTelas([('salvar', campos), ('salvar', campos)], fim=('cancelar', None))
    assert ControladorJogadores(clube, novo_formulario=telas).formulario(None) == 'Fulano salvo.'
    assert telas.tela.mostrado('mostrar_erro')[0] == ('Não foi possível gravar: No space left on device.', '')
