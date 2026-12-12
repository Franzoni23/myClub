import csv
import json
import zipfile
from dataclasses import replace

import pytest

from myclub.clube import Clube
from myclub.dao.backup import DADOS, VAZIOS
from myclub.entidades.elenco import PRINCIPAL
from myclub.erros import ErroDados, ErroValidacao
from myclub.exportacao import exportar_planilhas
from myclub.relatorio import secoes_do_relatorio
from tests.test_clube_partidas import registrar
from tests.test_dados_invalidos import JOGADOR, PARTIDA
from tests.test_identidade import png


def _jogador(clube, nome='Ana', numero=9):
    return clube.cadastrar_jogador(nome, numero, '15/03/1999', 'Meia')


def _salvar(clube, partida):
    return clube.salvar_partida(partida, data='04/10/2024', adversario='Rival', gols_adversario='1', local='Casa')


def _linhas(arquivo):
    with arquivo.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))


def test_elencos_isolam_camisas_historico_edicao_e_estatisticas(clube):
    jogador_a = _jogador(clube)
    jogo_a = registrar(clube, '02/10/2024', {'09': {'gols': 3}}, 'Rival A')
    assert clube.estatisticas(jogador_a.id).gols == 3

    equipe_b = clube.criar_elenco('  Elenco    B  ')
    assert clube.elenco_ativo() == equipe_b
    assert clube.jogadores() == clube.partidas() == []
    assert clube.estatisticas(jogador_a.id).gols == 0
    assert clube.numeros_livres()[8] == '09'
    assert clube.jogador(jogador_a.id) is None
    assert clube.partida(jogo_a.id) is None
    with pytest.raises(ErroValidacao, match='Jogador não encontrado'):
        clube.alterar_jogador(jogador_a.id, 'Outro', 10, '15/03/1999', 'Meia')
    with pytest.raises(ErroValidacao, match='Partida não encontrada'):
        clube.rascunho_de(jogo_a.id)
    clube.excluir_jogador(jogador_a.id)
    clube.excluir_partida(jogo_a.id)

    jogador_b = _jogador(clube)
    jogo_b = registrar(clube, '02/10/2025', {'09': {'gols': 1}}, 'Rival B')
    assert clube.temporadas() == [2025]
    assert clube.ranking('gols')[0][1] == jogador_b
    assert clube.jogador_excluido(jogador_b.id) is None
    assert clube.retrospecto()[0][0] == 'Rival B'
    clube.alterar_jogador(jogador_b.id, 'Beatriz', 10, '15/03/1999', 'Meia')
    assert clube.rascunho_de(jogo_b.id).presentes[0].nome == 'Beatriz'
    clube.excluir_jogador(jogador_b.id)
    assert clube.ranking('gols')[0][1].nome == 'Beatriz (saiu)'
    _salvar(clube, clube.rascunho_de(jogo_b.id))
    clube.selecionar_elenco('Principal')

    assert clube.temporadas() == [2024]
    assert clube.jogadores() == [jogador_a]
    assert clube.partida(jogo_a.id).presentes[0].nome == 'Ana'
    assert clube.estatisticas(jogador_a.id).gols == 3
    assert clube.estatisticas(jogador_b.id).gols == 0
    assert clube.jogador_excluido(jogador_b.id) is None


def test_gravacao_preserva_rascunhos_e_vinculos_de_elencos(clube):
    jogador_a = _jogador(clube)
    jogo_a = registrar(clube, '02/10/2024', {'09': {'gols': 1}})
    clube.criar_elenco('B')
    jogador_b = _jogador(clube)
    with pytest.raises(ErroValidacao, match='outro elenco'):
        clube.adicionar_presente(jogo_a, jogador_b.id)
    with pytest.raises(ErroValidacao, match='outro elenco'):
        _salvar(clube, jogo_a)
    jogo_b = clube.nova_partida()
    with pytest.raises(ErroValidacao, match='Jogador não encontrado'):
        clube.adicionar_presente(jogo_b, jogador_a.id)
    with pytest.raises(ErroValidacao, match='outro elenco'):
        _salvar(clube, replace(jogo_b, id=jogo_a.id))
    with pytest.raises(ErroValidacao, match='não pertence ao elenco'):
        _salvar(clube, replace(jogo_b, presentes=jogo_a.presentes))
    clube.adicionar_presente(jogo_b, jogador_b.id)
    jogador = jogo_b.presentes[0]
    jogo_b.presentes[0] = replace(jogador, cartoes_vermelhos=10)
    with pytest.raises(ErroValidacao, match='cartoes_vermelhos'):
        _salvar(clube, jogo_b)
    jogo_b.presentes[0] = replace(jogador, gols='1')
    with pytest.raises(ErroValidacao, match='gols'):
        _salvar(clube, jogo_b)
    assert jogo_b.data is None
    jogo_b.presentes[0] = jogador
    _salvar(clube, jogo_b)
    assert clube.campanha().partidas == 1


@pytest.mark.parametrize('nome', ['   ', 'B' * 41, 'principal', ' Ｂ ', 'B\x00'])
def test_nome_de_elenco_vazio_longo_ou_repetido_e_recusado(clube, nome):
    ativo = clube.criar_elenco('B')
    with pytest.raises(ErroValidacao, match='caracteres|já existe|Já existe'):
        clube.criar_elenco(nome)
    assert clube.elenco_ativo() == ativo
    assert len(clube.elencos()) == 2


def test_falha_de_gravacao_na_criacao_mantem_elenco_e_dados(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path)
    jogador = _jogador(clube)
    destino = tmp_path / 'clube.json'

    def falhar(self, alvo):
        assert alvo == destino
        raise PermissionError('pasta somente para leitura')

    with monkeypatch.context() as remendo:
        remendo.setattr('myclub.dao.base.Path.replace', falhar)
        with pytest.raises(PermissionError):
            clube.criar_elenco('B')
    assert clube.elenco_ativo().nome == 'Principal'
    assert Clube.em_pasta(tmp_path).jogadores() == [jogador]
    assert len(clube.elencos()) == 1


def test_excluir_elenco_vazio_preserva_arquivos_e_libera_nome(tmp_path):
    clube = Clube.em_pasta(tmp_path)
    _jogador(clube)
    registrar(clube, '02/10/2024', {'09': {'gols': 1}})
    reservas = clube.criar_elenco('Reservas')
    colecoes = {nome: (tmp_path / nome).read_bytes() for nome in DADOS[:2]}
    rascunho = clube.nova_partida()

    clube.excluir_elenco(reservas.id)

    assert clube.elenco_ativo() == PRINCIPAL
    assert Clube.em_pasta(tmp_path).elencos() == (PRINCIPAL,)
    assert {nome: (tmp_path / nome).read_bytes() for nome in colecoes} == colecoes
    with pytest.raises(ErroValidacao, match='Principal'):
        clube.excluir_elenco(PRINCIPAL.id)
    with pytest.raises(ErroValidacao, match='não encontrado'):
        clube.excluir_elenco(reservas.id)
    novo = clube.criar_elenco('Reservas')
    assert novo.id != reservas.id
    with pytest.raises(ErroValidacao, match='outro elenco'):
        _salvar(clube, rascunho)


@pytest.mark.parametrize(('tem_jogadores', 'tem_partidas'), [(True, False), (False, True), (True, True)])
def test_excluir_elenco_com_dados_isola_outros_elencos_e_permite_restaurar(tmp_path, tem_jogadores, tem_partidas):
    pasta = tmp_path / 'dados'
    clube = Clube.em_pasta(pasta)
    principal = _jogador(clube)
    jogo_principal = registrar(clube, '02/10/2024', {'09': {'gols': 3}})
    reservas = clube.criar_elenco('Reservas')
    jogador = _jogador(clube, 'Bruna')
    if tem_partidas:
        jogo = registrar(clube, '02/10/2025', {'09': {'gols': 1}})
    if not tem_jogadores:
        clube.excluir_jogador(jogador.id)
        assert clube.ranking('gols')[0][1].nome == 'Bruna (saiu)'
    sub20 = clube.criar_elenco('Sub-20')
    jovem = _jogador(clube, 'Clara')
    jogo_sub20 = registrar(clube, '02/10/2023', {'09': {'gols': 2}})
    assert clube.campanha().gols_pro == 2
    escudo = png(tmp_path / 'escudo.png')
    clube.salvar_identidade('Unidos', '#224466', '#eeeeee', str(escudo))
    anterior = clube.fazer_backup(tmp_path / 'anterior.zip')

    clube.excluir_elenco(reservas.id)

    assert clube.elenco_ativo() == sub20
    assert clube.elencos() == (PRINCIPAL, sub20)
    assert clube.jogadores() == [jovem] and clube.partidas() == [jogo_sub20]
    assert clube.estatisticas(jovem.id).gols == 2
    reaberto = Clube.em_pasta(pasta)
    assert reaberto.identidade().nome == 'Unidos'
    assert reaberto.caminho_escudo().read_bytes() == escudo.read_bytes()
    assert reaberto.jogadores() == [principal] and reaberto.partidas() == [jogo_principal]
    posterior = clube.fazer_backup(tmp_path / 'posterior.zip')
    with zipfile.ZipFile(posterior) as arquivo:
        assert all(reservas.id.encode() not in arquivo.read(nome) for nome in DADOS)
    reaberto.restaurar_backup(anterior)
    reaberto.selecionar_elenco(reservas.nome)
    assert reaberto.jogadores() == ([jogador] if tem_jogadores else [])
    assert reaberto.partidas() == ([jogo] if tem_partidas else [])
    reaberto.restaurar_backup(posterior)
    assert reaberto.elenco_ativo() == PRINCIPAL
    assert reaberto.elencos() == (PRINCIPAL, sub20)


@pytest.mark.parametrize('arquivo', DADOS)
def test_falha_ao_excluir_elenco_preserva_disco_selecao_e_estatisticas(tmp_path, monkeypatch, arquivo):
    clube = Clube.em_pasta(tmp_path)
    reservas = clube.criar_elenco('Reservas')
    jogador = _jogador(clube)
    jogo = registrar(clube, '02/10/2025', {'09': {'gols': 1}})
    originais = {nome: (tmp_path / nome).read_bytes() for nome in DADOS}
    assert clube.estatisticas(jogador.id).gols == 1
    replace_original = type(tmp_path).replace

    def falhar(origem, destino):
        if destino == tmp_path / arquivo:
            raise PermissionError('arquivo bloqueado')
        return replace_original(origem, destino)

    with monkeypatch.context() as remendo:
        remendo.setattr('myclub.dao.base.Path.replace', falhar)
        with pytest.raises(PermissionError, match='arquivo bloqueado'):
            clube.excluir_elenco(reservas.id)

    assert clube.elenco_ativo() == reservas
    assert clube.jogadores() == [jogador] and clube.partidas() == [jogo]
    assert clube.estatisticas(jogador.id).gols == 1
    assert {nome: (tmp_path / nome).read_bytes() for nome in DADOS} == originais
    assert Clube.em_pasta(tmp_path).elencos() == (PRINCIPAL, reservas)
    clube.excluir_elenco(reservas.id)
    assert Clube.em_pasta(tmp_path).elencos() == (PRINCIPAL,)


def test_interrupcao_no_meio_da_exclusao_recupera_elenco_na_reabertura(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path)
    reservas = clube.criar_elenco('Reservas')
    jogador = _jogador(clube)
    jogo = registrar(clube, '02/10/2025', {'09': {'gols': 1}})
    replace_original = type(tmp_path).replace

    def interromper(origem, destino):
        if destino == tmp_path / 'partidas.json':
            raise KeyboardInterrupt
        return replace_original(origem, destino)

    with monkeypatch.context() as remendo:
        remendo.setattr('myclub.dao.base.Path.replace', interromper)
        with pytest.raises(KeyboardInterrupt):
            clube.excluir_elenco(reservas.id)

    reaberto = Clube.em_pasta(tmp_path)
    reaberto.selecionar_elenco(reservas.nome)
    assert reaberto.jogadores() == [jogador] and reaberto.partidas() == [jogo]
    reaberto.excluir_elenco(reservas.id)
    assert Clube.em_pasta(tmp_path).elencos() == (PRINCIPAL,)


def test_falha_ao_gravar_partida_do_elenco_b_preserva_rascunho_e_permite_repetir(clube, monkeypatch):
    clube.criar_elenco('B')
    jogador = _jogador(clube)
    partida = clube.nova_partida()
    clube.adicionar_presente(partida, jogador.id, gols=1)
    estado = partida.para_dict()

    def falhar(self, alvo):
        assert alvo.name == 'partidas.json'
        raise PermissionError('arquivo ocupado')

    with monkeypatch.context() as remendo:
        remendo.setattr('myclub.dao.base.Path.replace', falhar)
        with pytest.raises(PermissionError):
            _salvar(clube, partida)
    assert clube.partidas() == []
    assert partida.para_dict() == estado
    _salvar(clube, partida)
    assert clube.partida(partida.id).gols_pro == 1


def test_backup_antigo_e_novo_cobrem_todos_os_elencos(tmp_path):
    raiz = tmp_path / 'dados'
    clube = Clube.em_pasta(raiz)
    _jogador(clube)
    antiga = clube.fazer_backup(tmp_path / 'antiga.zip')
    b = clube.criar_elenco('B')
    _jogador(clube, 'Beatriz')
    registrar(clube, '02/10/2025', {'09': {'gols': 1}})
    clube.criar_elenco('Sub-20')
    escudo = png(tmp_path / 'escudo.png')
    clube.salvar_identidade('Unidos', '#000000', '#ffffff', str(escudo))
    clube.selecionar_elenco('B')
    completa = clube.fazer_backup(tmp_path / 'completa.zip')

    outro = Clube.em_pasta(tmp_path / 'outro')
    outro.restaurar_backup(completa)
    assert [e.nome for e in outro.elencos()] == ['Principal', 'B', 'Sub-20']
    assert outro.jogadores()[0].nome == 'Ana'
    outro.selecionar_elenco('B')
    assert outro.elenco_ativo() == b
    assert outro.jogadores()[0].nome == 'Beatriz'
    assert outro.campanha().gols_pro == 1
    assert outro.identidade().nome == 'Unidos'
    assert outro.caminho_escudo().read_bytes() == escudo.read_bytes()
    outro.restaurar_backup(completa)
    assert outro.elenco_ativo() == b
    outro.restaurar_backup(antiga)
    assert len(outro.elencos()) == 1
    assert outro.elenco_ativo().nome == 'Principal'
    assert outro.jogadores()[0].nome == 'Ana'
    assert outro.partidas() == []
    with pytest.raises(ErroValidacao, match='Elenco não encontrado'):
        outro.selecionar_elenco('B')


@pytest.mark.parametrize(
    ('arquivos', 'mensagem'),
    [
        ({'clube.json': {'elencos': {}}}, 'elencos precisa ser uma lista'),
        ({'clube.json': {'elencos': [{'nome': 'B', 'id': 'inválido'}]}}, 'identificador de elenco inválido'),
        (
            {'clube.json': {'elencos': [{'nome': 'B', 'id': 'a' * 32}, {'nome': 'C', 'id': 'a' * 32}]}},
            'identificador de elenco repetido',
        ),
        (
            {'clube.json': {'elencos': [{'nome': 'B', 'id': 'a' * 32}, {'nome': 'b', 'id': 'b' * 32}]}},
            'nome de elenco repetido',
        ),
        ({'jogadores.json': [{**JOGADOR, 'elenco_id': 'b' * 32}]}, 'elenco inexistente'),
        ({'partidas.json': [{**PARTIDA, 'elenco_id': 'b' * 32}]}, 'elenco inexistente'),
        (
            {
                'clube.json': {'elencos': [{'nome': 'B', 'id': 'b' * 32}]},
                'jogadores.json': [JOGADOR],
                'partidas.json': [{**PARTIDA, 'elenco_id': 'b' * 32}],
            },
            'vinculado a mais de um elenco',
        ),
    ],
)
def test_dados_com_elencos_inconsistentes_sao_recusados_sem_tocar_em_dados_ativos(tmp_path, arquivos, mensagem):
    raiz = tmp_path / 'dados'
    analise = tmp_path / 'analise'
    analise.mkdir()
    app = Clube.em_pasta(raiz)
    _jogador(app)
    registrar(app, '02/10/2025', {'09': {'gols': 1}})
    app.criar_elenco('Reservas')
    originais = {nome: (raiz / nome).read_bytes() for nome in DADOS}
    zip_invalido = tmp_path / 'invalido.zip'
    with zipfile.ZipFile(zip_invalido, 'w') as zip_saida:
        for nome, texto in {**VAZIOS, **{n: json.dumps(valor) for n, valor in arquivos.items()}}.items():
            zip_saida.writestr(nome, texto)
            (analise / nome).write_text(texto, encoding='utf-8')
    with pytest.raises(ErroDados, match=mensagem):
        Clube.em_pasta(analise)
    with pytest.raises(ErroValidacao, match=mensagem):
        app.restaurar_backup(zip_invalido)
    assert {nome: (raiz / nome).read_bytes() for nome in DADOS} == originais
    assert app.elenco_ativo().nome == 'Reservas'


def test_exportacoes_do_principal_e_elenco_b_na_mesma_pasta(clube, tmp_path):
    _jogador(clube, 'Ana')
    registrar(clube, '02/10/2024', {'09': {'gols': 3}}, 'Rival A')
    elenco_a = exportar_planilhas(clube, tmp_path)[0]
    ativo = clube.criar_elenco('日本')
    _jogador(clube, 'Beatriz')
    jogo_b = registrar(clube, '02/10/2024', {'09': {'gols': 1}}, 'Rival B')
    elenco_b, partidas_b, presencas_b = exportar_planilhas(clube, tmp_path)
    assert elenco_a.parent == tmp_path
    assert elenco_b.parent == tmp_path / ativo.destino_exportacao()
    assert _linhas(elenco_a)[0]['Nome'] == 'Ana'
    assert _linhas(elenco_b)[0]['Nome'] == 'Beatriz'
    assert _linhas(partidas_b)[0]['ID da partida'] == _linhas(presencas_b)[0]['ID da partida'] == jogo_b.id

    _, subtitulo, secoes = secoes_do_relatorio(clube)
    assert 'Elenco 日本' in subtitulo
    jogos = next(secao.linhas for secao in secoes if secao.titulo == 'Partidas')
    assert len(jogos) == 1 and jogos[0][2].endswith('Rival B')
