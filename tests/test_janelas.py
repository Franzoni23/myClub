"""Abre as janelas de verdade e passa por elas com um roteiro.

Os outros testes usam telas falsas. Estes montam os layouts reais do PySimpleGUI,
então pegam chave errada, elemento que não existe e valor que a tela devolve num
formato inesperado. Cada passo do roteiro lê a janela de verdade, ajusta os campos
como um usuário faria e devolve o evento escolhido.

Precisam de uma tela: no CI rodam com `xvfb-run`. Sem tela, são pulados.
"""

import tkinter

import PySimpleGUI as sg
import pytest

from myclub.clube import Clube
from myclub.controladores.controlador_principal import ControladorPrincipal
from myclub.entidades.identidade import Identidade
from myclub.limites import tema
from myclub.limites.formulario_jogador import FormularioJogador
from myclub.limites.formulario_partida import FormularioPartida
from myclub.limites.janela_principal import JanelaPrincipal
from tests.test_controladores import CAMPOS_VALIDOS, NOVO
from tests.test_identidade import png

try:
    tkinter.Tk().destroy()
except tkinter.TclError:
    pytest.skip('sem tela para abrir janelas', allow_module_level=True)

pytestmark = pytest.mark.janelas


class Roteiro:
    """Substitui `sg.Window.read`: cada leitura consome um passo (titulo, ajustes, evento)."""

    def __init__(self, monkeypatch, passos):
        self.passos = list(passos)
        self.titulos = []
        ler_de_verdade = sg.Window.read

        def ler(janela, timeout=None, **kwargs):
            assert self.passos, f'o roteiro acabou, mas a janela "{janela.Title}" pediu mais um evento'
            titulo, ajustes, evento = self.passos.pop(0)
            ler_de_verdade(janela, timeout=0)
            self.titulos.append(janela.Title)
            assert titulo in janela.Title
            for chave, valor in ajustes.items():
                elemento = janela[chave]
                if chave.startswith('aba_'):
                    elemento.select()
                elif isinstance(elemento, sg.Table):
                    elemento.update(select_rows=[valor])
                else:
                    elemento.update(value=valor)
            # A leitura não bloqueante coleta os valores atuais dos widgets, sem depender de um timer.
            _, valores = ler_de_verdade(janela, timeout=0)
            return evento, valores

        monkeypatch.setattr(sg.Window, 'read', ler)


def executar(clube, monkeypatch, passos):
    roteiro = Roteiro(monkeypatch, passos)
    ControladorPrincipal(clube).executar()
    assert roteiro.passos == [], 'a janela fechou antes do fim do roteiro'
    return roteiro


def test_seletor_criacao_e_exclusao_de_elencos_na_janela_real(clube, monkeypatch):
    clube.cadastrar_jogador('Ana', 9, '01/01/2000', 'Meia')
    executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', {}, 'novo_elenco'),
            ('Novo elenco', {'-INPUT-': 'Elenco B'}, 'Ok'),
            ('Clube Exemplo', {'elenco_ativo': 'Principal'}, 'elenco_ativo'),
            ('Clube Exemplo', {'elenco_ativo': 'Elenco B'}, 'elenco_ativo'),
            ('Clube Exemplo', {}, 'excluir_elenco'),
            ('Confirmação', {}, 'nao'),
            ('Clube Exemplo', {}, 'excluir_elenco'),
            ('Confirmação', {}, 'sim'),
            ('Clube Exemplo', {}, None),
        ],
    )
    assert clube.elenco_ativo().nome == 'Principal'
    assert [elenco.nome for elenco in clube.elencos()] == ['Principal']
    assert [j.nome for j in clube.jogadores()] == ['Ana']


def test_janelas_exibem_erros_de_campo_e_tratam_janela_ja_fechada(monkeypatch):
    jogador = FormularioJogador('Novo jogador', NOVO, ['21'])
    partida = FormularioPartida('Nova partida', CAMPOS_VALIDOS)
    for formulario, campo in ((jogador, 'nascimento'), (partida, 'gols_adversario')):
        formulario.abrir()
        try:
            formulario.mostrar_erro('Campo inválido', campo)
            formulario.mostrar_erro('Erro geral', '')
            monkeypatch.setattr(sg.Window, 'read', lambda *args, **kwargs: (None, None))
            assert formulario.ler() == ('cancelar', None)
        finally:
            formulario.fechar()


def test_clube_edita_campos_e_elenco_indica_ordem(tmp_path, monkeypatch):
    imagem = png(tmp_path / 'escudo.png')
    identidade = Identidade(nome='Unidos', escudo=imagem.name)
    tela = JanelaPrincipal()
    tema.aplicar(identidade, imagem)
    tela.abrir(identidade, 'aba_clube')
    try:
        botao_excluir = tela._JanelaPrincipal__janela['excluir_elenco'].Widget
        assert str(botao_excluir['state']) == 'disabled'
        tela.mostrar_elencos(['Principal', 'Reservas'], 'Reservas')
        assert str(botao_excluir['state']) == 'normal'
        tela.mostrar_elencos(['Principal', 'Reservas'], 'Principal')
        assert str(botao_excluir['state']) == 'disabled'
        assert tela.escudo_digitado() == 'escudo.png'
        tela.limpar_escudo()
        assert tela.escudo_digitado() == ''
        tela.preencher_identidade(Identidade(nome='Outro'))
        assert tela.identidade_digitada()['nome'] == 'Outro'
        tela.erro_clube('Cor inválida', 'cor_principal')
        tela.erro_clube('Escudo inválido', 'escudo')
        tela.atualizar_previa('', '#1', '')
        tela.atualizar_previa('Unidos', '#1', '#112233')
        tela.indicar_ordem(1, True)
        monkeypatch.setattr(sg.Table, 'get_last_clicked_position', lambda _: (0, 0))
        assert tela.clicou_numa_linha('elenco')
        monkeypatch.setattr(sg.Table, 'get_last_clicked_position', lambda _: (None, None))
        assert not tela.clicou_numa_linha('elenco')
    finally:
        tela.fechar()
        tema.aplicar()
    assert isinstance(tema.imagem_escudo(tmp_path / 'ausente.png'), sg.Text)


def test_clique_simples_e_duplo_no_cabecalho_nao_adicionam_jogador(monkeypatch):
    formulario = FormularioPartida('Nova partida', CAMPOS_VALIDOS)
    formulario.abrir()
    try:
        monkeypatch.setattr(sg.Table, 'get_last_clicked_position', lambda _: (-1, 0))
        eventos = iter([('disponiveis', '+CLICKED+', (-1, 0)), 'disponiveis', 'disponiveis'])
        monkeypatch.setattr(sg.Window, 'read', lambda _: (next(eventos), {'casa': True}))
        assert formulario.ler()[0] == formulario.ler()[0] == 'clique'
        monkeypatch.setattr(sg.Table, 'get_last_clicked_position', lambda _: (0, 0))
        assert formulario.ler()[0] == 'disponiveis'
    finally:
        formulario.fechar()


def test_enter_na_linha_selecionada_sem_clique_adiciona_jogador(monkeypatch):
    formulario = FormularioPartida('Nova partida', CAMPOS_VALIDOS)
    janelas = []
    criar = tema.janela
    ler = sg.Window.read

    def gravar_janela(*args, **kwargs):
        janela = criar(*args, **kwargs)
        janelas.append(janela)
        return janela

    monkeypatch.setattr(tema, 'janela', gravar_janela)
    monkeypatch.setattr(
        sg.Window, 'read', lambda janela, **kwargs: ler(janela, timeout=kwargs.pop('timeout', 1500), **kwargs)
    )
    formulario.abrir()
    try:
        formulario.mostrar_jogadores([['07', 'Ana', 'Meia']], [], 0)
        [janela] = janelas
        widget = janela['disponiveis'].Widget
        janela.refresh()

        def usar_teclado():
            [item] = widget.get_children()
            widget.focus_force()
            widget.focus(item)
            widget.selection_set(item)
            widget.after_idle(lambda: widget.event_generate('<Return>', when='tail'))

        janela.TKroot.after(40, usar_teclado)
        evento, valores = formulario.ler()
        assert evento == 'disponiveis'
        assert valores['disponiveis'] == [0]
    finally:
        formulario.fechar()


def test_cadastra_jogador_e_partida_pelas_janelas(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path)
    jogador = {'nome': 'João da Silva', 'numero': '09', 'nascimento': '01/02/1990', 'posicao': 'Atacante'}
    partida = {'data': '07/06/2025', 'adversario': 'Vila Nova', 'gols_adversario': '1'}
    executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', {}, 'novo_jogador'),
            ('Novo jogador', jogador, 'salvar'),
            ('Clube Exemplo', {}, 'nova_partida'),
            ('Nova partida', {'disponiveis': 0, 'gols': 2}, 'adiciona'),
            ('Nova partida', partida, 'salvar'),
            ('Clube Exemplo', {'elenco': 0}, 'historico'),
            ('João da Silva', {}, 'fechar'),
            ('Clube Exemplo', {'aba_estatisticas': None, 'temporada': '2025'}, 'temporada'),
            ('Clube Exemplo', {'aba_adversarios': None}, 'retrospecto'),
            ('Clube Exemplo', {'aba_graficos': None}, None),
        ],
    )

    [salvo] = clube.jogadores()
    [jogo] = clube.partidas()
    assert (salvo.nome, salvo.numero, salvo.posicao) == ('João da Silva', '09', 'Atacante')
    assert (jogo.adversario, jogo.gols_pro, jogo.gols_adversario, jogo.resultado) == ('Vila Nova', 2, 1, 'V')


def test_salvar_identidade_reabre_a_janela_com_o_nome_novo(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path)
    principal = clube.cadastrar_jogador('Ana', 9, '01/01/2000', 'Meia')
    clube.criar_elenco('Elenco B')
    reserva = clube.cadastrar_jogador('Bruna', 9, '01/01/2000', 'Meia')
    identidade = {'aba_clube': None, 'clube_nome': 'Unidos da Vila', 'clube_cor_principal': '#1a5c2e'}
    roteiro = executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', identidade, 'salvar_clube'),
            ('Unidos da Vila', {}, None),
        ],
    )

    assert clube.identidade().nome == 'Unidos da Vila'
    assert roteiro.titulos[-1].endswith('Unidos da Vila')
    assert clube.elenco_ativo().nome == 'Elenco B'

    reaberto = Clube.em_pasta(tmp_path)
    assert reaberto.identidade().nome == 'Unidos da Vila'
    assert reaberto.jogadores() == [principal]
    reaberto.selecionar_elenco('Elenco B')
    assert reaberto.identidade().nome == 'Unidos da Vila'
    assert reaberto.jogadores() == [reserva]


def test_backup_planilhas_e_relatorio_pelos_botoes(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    backup = tmp_path / 'copia.zip'
    planilhas = tmp_path / 'planilhas'
    planilhas.mkdir()
    relatorio = tmp_path / 'relatorio.pdf'
    monkeypatch.setattr(
        sg, 'popup_get_file', lambda *a, **k: str(relatorio if k.get('default_extension') == '.pdf' else backup)
    )
    monkeypatch.setattr(sg, 'popup_get_folder', lambda *a, **k: str(planilhas))
    executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', {'aba_clube': None}, 'fazer_backup'),
            ('Clube Exemplo', {}, 'exportar_planilhas'),
            ('Clube Exemplo', {}, 'relatorio_pdf'),
            ('Clube Exemplo', {}, 'restaurar_backup'),
            ('Confirmação', {}, 'sim'),
            ('Clube Exemplo', {}, None),
        ],
    )

    assert backup.exists()
    assert relatorio.read_bytes().startswith(b'%PDF')
    assert sorted(p.name for p in planilhas.iterdir()) == ['elenco.csv', 'partidas.csv', 'presencas.csv']


def test_fechar_formulario_com_algo_digitado_pergunta_antes_de_descartar(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path)
    executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', {}, 'novo_jogador'),
            ('Novo jogador', {'nome': 'Pedro'}, 'cancelar'),
            ('Confirmação', {}, 'nao'),
            ('Novo jogador', {}, sg.WINDOW_CLOSE_ATTEMPTED_EVENT),
            ('Confirmação', {}, 'sim'),
            ('Clube Exemplo', {}, 'nova_partida'),
            ('Nova partida', {}, 'cancelar'),  # nada mudou: fecha sem perguntar
            ('Clube Exemplo', {}, None),
        ],
    )
    assert clube.jogadores() == []


def test_verificacao_do_executavel_abre_a_janela_e_grava_ok(tmp_path):
    from myclub.verificacao import verificar

    assert verificar(tmp_path).read_text(encoding='utf-8').startswith('ok\n')


def test_escudo_estragado_fica_de_fora_e_a_janela_abre(tmp_path):
    """Um escudo estragado gravado por fora do app (backup antigo, edição à mão) não trava a abertura."""
    from myclub.limites import tema
    from myclub.verificacao import abrir_e_fechar_a_janela
    from tests.test_escudo_e_trava import png_com

    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff')
    (tmp_path / 'dados' / 'escudo.png').write_bytes(png_com(idat=b'lixo'))
    texto = (tmp_path / 'dados' / 'clube.json').read_text(encoding='utf-8')
    (tmp_path / 'dados' / 'clube.json').write_text(texto.replace('"escudo": ""', '"escudo": "escudo.png"'), 'utf-8')

    assert Clube.em_pasta(tmp_path / 'dados').caminho_escudo() is None
    abrir_e_fechar_a_janela(tmp_path)
    assert tema.ESCUDO is None


def test_temporada_escolhida_continua_no_topo_depois_de_reabrir_a_janela(tmp_path, monkeypatch):
    from myclub.limites.janela_principal import JanelaPrincipal
    from tests.test_clube_partidas import registrar

    clube = Clube.em_pasta(tmp_path)
    clube.cadastrar_jogador('Artilheiro', '09', '01/01/2000', 'Atacante')
    registrar(clube, '04/10/2024', {'09': {'gols': 3}})
    registrar(clube, '11/10/2025', {'09': {'gols': 1}})
    mostradas = []
    ler = JanelaPrincipal.ler

    def ler_e_anotar(janela):
        evento, valores = ler(janela)
        mostradas.append(valores['temporada'] if valores else None)
        return evento, valores

    monkeypatch.setattr(JanelaPrincipal, 'ler', ler_e_anotar)
    executar(
        clube,
        monkeypatch,
        [
            ('Clube Exemplo', {'temporada': '2025'}, 'temporada'),
            ('Clube Exemplo', {'aba_clube': None, 'clube_nome': 'Unidos da Vila'}, 'salvar_clube'),
            ('Unidos da Vila', {}, None),
        ],
    )
    assert mostradas[-1] == '2025'
