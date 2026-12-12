from datetime import date

import pytest

from myclub.erros import ErroValidacao


@pytest.fixture
def elenco(clube):
    clube.cadastrar_jogador('Artilheiro', '09', '01/01/2000', 'Atacante')
    clube.cadastrar_jogador('Volante Bravo', '05', '01/01/1995', 'Volante')
    return clube


def id_de(clube, numero):
    return next(j.id for j in clube.jogadores() if j.numero == numero)


def registrar(clube, data, presentes, adversario='Rival', gols_adversario='1', local='Casa'):
    partida = clube.nova_partida()
    for numero, stats in presentes.items():
        clube.adicionar_presente(partida, id_de(clube, numero), **stats)
    return clube.salvar_partida(partida, data=data, adversario=adversario, gols_adversario=gols_adversario, local=local)


def test_salvar_partida_normaliza_os_campos(elenco):
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 2}}, adversario='  vila  nova ', gols_adversario=' 3 ')
    salva = elenco.partida(partida.id)
    assert salva.data == date(2020, 10, 4)
    assert salva.adversario == 'Vila Nova'
    assert salva.gols_adversario == 3
    assert salva.gols_pro == 2


@pytest.mark.parametrize(
    ('campos', 'campo_com_erro'),
    [
        ({'data': ''}, 'data'),
        ({'data': '31/02/2020'}, 'data'),
        ({'adversario': ' '}, 'adversario'),
        ({'gols_adversario': ''}, 'gols_adversario'),
        ({'gols_adversario': '-1'}, 'gols_adversario'),
        ({'gols_adversario': 'dois'}, 'gols_adversario'),
        ({'local': ''}, 'local'),
        ({'gols_adversario': '100'}, 'gols_adversario'),
        ({'data': '01/01/1949'}, 'data'),
        ({'data': '01/01/2999'}, 'data'),
    ],
)
def test_salvar_partida_rejeita_dados_invalidos(elenco, campos, campo_com_erro):
    dados = {'data': '04/10/2020', 'adversario': 'Rival', 'gols_adversario': '1', 'local': 'Casa'}
    dados.update(campos)
    with pytest.raises(ErroValidacao) as erro:
        elenco.salvar_partida(elenco.nova_partida(), **dados)
    assert erro.value.campo == campo_com_erro
    assert elenco.partidas() == []


def test_duas_partidas_no_mesmo_dia_sao_aceitas(elenco):
    """Festivais e torneios têm mais de um jogo por dia."""
    registrar(elenco, '04/10/2020', {'09': {'gols': 1}}, adversario='Rival')
    registrar(elenco, '04/10/2020', {'09': {'gols': 2}}, adversario='Outro Time')
    assert [p.adversario for p in elenco.partidas()] == ['Rival', 'Outro Time']
    assert elenco.estatisticas(id_de(elenco, '09')).gols == 3


def test_partida_devolvida_e_uma_copia(elenco):
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    copia = elenco.partida(partida.id)
    copia.gols_adversario = 50
    copia.retirar_presente(id_de(elenco, '09'))
    salva = elenco.partida(partida.id)
    assert (salva.gols_adversario, len(salva.presentes)) == (1, 1)


def test_jogador_excluido_continua_nos_rankings_com_o_nome_do_historico(elenco):
    registrar(elenco, '04/10/2020', {'09': {'gols': 2}, '05': {'gols': 1}})
    excluido = id_de(elenco, '09')
    elenco.excluir_jogador(excluido)

    [(gols, jogador), (outro, _)] = [linha for linha in elenco.ranking('gols') if linha[0] > 0]
    assert (gols, jogador.id, jogador.nome, outro) == (2, excluido, 'Artilheiro (saiu)', 1)
    assert sum(valor for valor, _ in elenco.ranking('gols')) == elenco.campanha().gols_pro
    assert elenco.jogador_excluido(excluido).numero == '09'
    assert elenco.jogador_excluido('nao-existe') is None


def test_estatisticas_acompanham_partidas_salvas_e_excluidas(elenco):
    """As contas ficam guardadas entre chamadas, mas mudam quando uma partida muda."""
    artilheiro = id_de(elenco, '09')
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    assert elenco.estatisticas(artilheiro).gols == 1
    registrar(elenco, '05/10/2020', {'09': {'gols': 2}})
    assert elenco.estatisticas(artilheiro).gols == 3
    elenco.excluir_partida(partida.id)
    assert elenco.estatisticas(artilheiro).gols == 2
    elenco.estatisticas_do_elenco().clear()  # devolve uma cópia: limpar não apaga as contas
    assert elenco.estatisticas(artilheiro).gols == 2


def test_alterar_uma_partida_nao_conflita_com_ela_mesma(elenco):
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    rascunho = elenco.rascunho_de(partida.id)
    rascunho.retirar_presente(id_de(elenco, '09'))
    elenco.salvar_partida(rascunho, data='04/10/2020', adversario='Rival', gols_adversario='5', local='Fora')

    assert len(elenco.partidas()) == 1
    alterada = elenco.partida(partida.id)
    assert (alterada.gols_pro, alterada.gols_adversario, alterada.local) == (0, 5, 'Fora')


def test_rascunho_nao_altera_a_partida_salva_antes_de_confirmar(elenco):
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    rascunho = elenco.rascunho_de(partida.id)
    rascunho.retirar_presente(id_de(elenco, '09'))
    assert elenco.partida(partida.id).gols_pro == 1


def test_estatisticas_somam_todas_as_partidas(elenco):
    registrar(elenco, '04/10/2020', {'09': {'gols': 2, 'cartoes_amarelos': 1}, '05': {}})
    registrar(elenco, '11/10/2020', {'09': {'gols': 1, 'cartoes_vermelhos': 1}})

    est = elenco.estatisticas(id_de(elenco, '09'))
    assert (est.partidas, est.gols, est.cartoes_amarelos, est.cartoes_vermelhos) == (2, 3, 1, 1)
    assert elenco.estatisticas(id_de(elenco, '05')).partidas == 1


def test_ranking_do_maior_para_o_menor(elenco):
    registrar(elenco, '04/10/2020', {'09': {'gols': 2}, '05': {'gols': 3}})
    ranking = elenco.ranking('gols')
    assert [(valor, j.numero) for valor, j in ranking] == [(3, '05'), (2, '09')]


def test_partidas_em_ordem_de_data_e_filtradas_por_jogador(elenco):
    registrar(elenco, '11/10/2020', {'09': {'gols': 1}})
    registrar(elenco, '04/10/2020', {'09': {}, '05': {'cartoes_amarelos': 1}})

    assert [p.data.day for p in elenco.partidas()] == [4, 11]
    artilheiro, volante = id_de(elenco, '09'), id_de(elenco, '05')
    assert [p.data.day for p in elenco.partidas(jogador_id=artilheiro)] == [4, 11]
    assert [p.data.day for p in elenco.partidas(jogador_id=artilheiro, com_estatistica='gols')] == [11]
    assert [p.data.day for p in elenco.partidas(jogador_id=volante, com_estatistica='cartoes_amarelos')] == [4]


def test_adicionar_presente_inexistente_ou_repetido(elenco):
    partida = elenco.nova_partida()
    with pytest.raises(ErroValidacao):
        elenco.adicionar_presente(partida, 'nao-existe')
    elenco.adicionar_presente(partida, id_de(elenco, '09'))
    with pytest.raises(ErroValidacao):
        elenco.adicionar_presente(partida, id_de(elenco, '09'))


@pytest.mark.parametrize(
    'stats',
    [{'gols': -1}, {'gols': 100}, {'gols': 'dois'}, {'cartoes_amarelos': 3}, {'cartoes_vermelhos': 2}],
)
def test_adicionar_presente_rejeita_numeros_fora_do_limite(elenco, stats):
    partida = elenco.nova_partida()
    with pytest.raises(ErroValidacao):
        elenco.adicionar_presente(partida, id_de(elenco, '09'), **stats)
    assert partida.presentes == []


def test_excluir_partida(elenco):
    partida = registrar(elenco, '04/10/2020', {})
    elenco.excluir_partida(partida.id)
    assert elenco.partidas() == []


def test_campanha_conta_vitorias_empates_derrotas_e_gols(elenco):
    registrar(elenco, '04/10/2020', {'09': {'gols': 2}}, gols_adversario='1')
    registrar(elenco, '11/10/2020', {'09': {'gols': 1}}, gols_adversario='1', local='Fora')
    registrar(elenco, '18/10/2020', {}, gols_adversario='3')

    campanha = elenco.campanha()
    assert (campanha.vitorias, campanha.empates, campanha.derrotas) == (1, 1, 1)
    assert (campanha.gols_pro, campanha.gols_contra) == (3, 5)
    assert campanha.partidas == 3


@pytest.mark.parametrize('valor', ['²', '³', '١'])
def test_digitos_que_nao_sao_0_a_9_sao_rejeitados_sem_travar(elenco, valor):
    with pytest.raises(ErroValidacao):
        elenco.adicionar_presente(elenco.nova_partida(), id_de(elenco, '09'), gols=valor)
    with pytest.raises(ErroValidacao):
        elenco.salvar_partida(
            elenco.nova_partida(), data='04/10/2020', adversario='Rival', gols_adversario=valor, local='Casa'
        )


def test_gol_contra_do_adversario_entra_no_placar_e_na_campanha_sem_autor(elenco):
    partida = elenco.nova_partida()
    elenco.adicionar_presente(partida, id_de(elenco, '09'), gols=1)
    elenco.salvar_partida(
        partida,
        data='04/10/2020',
        adversario='Rival',
        gols_adversario='1',
        local='Casa',
        gols_contra_do_adversario=' 1 ',
    )
    assert elenco.partida(partida.id).gols_pro == 2
    assert elenco.campanha().vitorias == 1
    assert elenco.estatisticas(id_de(elenco, '09')).gols == 1


def test_gol_contra_do_adversario_vazio_vale_zero(elenco):
    partida = registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    assert elenco.partida(partida.id).gols_contra_do_adversario == 0


@pytest.mark.parametrize('valor', ['-1', 'um', '100'])
def test_gol_contra_do_adversario_invalido(elenco, valor):
    with pytest.raises(ErroValidacao) as erro:
        elenco.salvar_partida(
            elenco.nova_partida(),
            data='04/10/2020',
            adversario='Rival',
            gols_adversario='1',
            local='Casa',
            gols_contra_do_adversario=valor,
        )
    assert erro.value.campo == 'gols_contra_do_adversario'


def test_retirar_presente_pelo_clube(elenco):
    partida = elenco.nova_partida()
    elenco.adicionar_presente(partida, id_de(elenco, '09'), gols=2)
    elenco.retirar_presente(partida, id_de(elenco, '09'))
    assert partida.presentes == []


def test_previa_mostra_o_placar_digitado_sem_validar_nem_mudar_o_rascunho(elenco):
    partida = elenco.nova_partida()
    elenco.adicionar_presente(partida, id_de(elenco, '09'), gols=2)
    previa = elenco.previa_da_partida(
        partida, adversario='  vila nova', gols_adversario='x', local='Fora', gols_contra_do_adversario='1'
    )
    assert (previa.adversario, previa.gols_adversario, previa.local, previa.gols_pro) == ('Vila Nova', 0, 'Fora', 3)
    assert partida.adversario == ''
    vazia = elenco.previa_da_partida(partida, adversario='', gols_adversario='', local='Casa')
    assert vazia.adversario == 'Adversário'


def test_adicionar_presente_rejeita_estatistica_desconhecida(elenco):
    with pytest.raises(ValueError, match='defesas'):
        elenco.adicionar_presente(elenco.nova_partida(), id_de(elenco, '09'), defesas=1)


def test_dois_amarelos_contam_como_dois_ca_e_um_cv(elenco):
    registrar(elenco, '04/10/2020', {'05': {'cartoes_amarelos': 2}})
    estatisticas = elenco.estatisticas(id_de(elenco, '05'))
    assert (estatisticas.cartoes_amarelos, estatisticas.cartoes_vermelhos) == (2, 1)


def test_um_amarelo_nao_vira_vermelho(elenco):
    registrar(elenco, '04/10/2020', {'05': {'cartoes_amarelos': 1}})
    assert elenco.estatisticas(id_de(elenco, '05')).cartoes_vermelhos == 0


def test_partida_guarda_o_nome_do_clube_da_epoca(elenco):
    antiga = registrar(elenco, '04/10/2020', {})
    elenco.salvar_identidade('Unidos da Vila', '#0f2340', '#c8102e')
    nova = registrar(elenco, '11/10/2020', {})
    assert elenco.partida(antiga.id).nome_do_clube == 'Clube Exemplo'
    assert elenco.partida(nova.id).nome_do_clube == 'Unidos da Vila'


def test_alterar_partida_antiga_mantem_o_nome_do_clube_da_epoca(elenco):
    antiga = registrar(elenco, '04/10/2020', {})
    elenco.salvar_identidade('Unidos da Vila', '#0f2340', '#c8102e')
    rascunho = elenco.rascunho_de(antiga.id)
    elenco.salvar_partida(rascunho, data='04/10/2020', adversario='Outro', gols_adversario='2', local='Fora')
    assert elenco.partida(antiga.id).nome_do_clube == 'Clube Exemplo'


@pytest.mark.parametrize(
    'digitado, esperado',
    [
        ('PSG', 'PSG'),
        ('são paulo FC', 'São Paulo FC'),
        ('EC Bahia', 'EC Bahia'),
        ('ABC FC', 'ABC FC'),
        ('EC BAHIA', 'EC Bahia'),
        ('VILA NOVA', 'Vila Nova'),
        ('AVAÍ', 'Avaí'),
        ('Real CRUZ', 'Real CRUZ'),
        ('união DA vila', 'União da Vila'),
        ('SÃO PAULO FC', 'São Paulo FC'),
        ('RIO BRANCO', 'Rio Branco'),
        ('UNIÃO SÃO JOÃO', 'União São João'),
        ('SE PALMEIRAS', 'SE Palmeiras'),
    ],
)
def test_adversario_mantem_siglas(elenco, digitado, esperado):
    assert registrar(elenco, '04/10/2020', {}, adversario=digitado).adversario == esperado


def test_jogador_nao_mantem_siglas(elenco):
    assert elenco.cadastrar_jogador('ANA PAULA', '10', '01/01/2000', 'Meia').nome == 'Ana Paula'


def test_renomear_jogador_que_falha_ao_gravar_as_partidas_volta_o_nome(elenco, monkeypatch):
    from myclub.dao.base import DAO

    registrar(elenco, '04/10/2020', {'09': {'gols': 1}})
    artilheiro = id_de(elenco, '09')
    gravar = DAO.add

    def falhar_nas_partidas(dao, *objetos):
        if any(hasattr(o, 'presentes') for o in objetos):
            raise OSError(28, 'No space left on device')
        gravar(dao, *objetos)

    monkeypatch.setattr(DAO, 'add', falhar_nas_partidas)
    with pytest.raises(OSError):
        elenco.alterar_jogador(artilheiro, 'Goleador', '09', '01/01/2000', 'Atacante')

    assert elenco.jogador(artilheiro).nome == 'Artilheiro'
    assert elenco.partidas()[0].presentes[0].nome == 'Artilheiro'
