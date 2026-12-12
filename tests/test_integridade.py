"""Regressões de integridade dos dados, backup e exportação."""

import json
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from myclub.clube import Clube
from myclub.dao import backup
from myclub.dao.base import atualizar_arquivos
from myclub.entidades.estatistica import estatistica
from myclub.erros import ErroDados, ErroValidacao
from myclub.exportacao import exportar_planilhas
from myclub.graficos import escala
from myclub.limites.desenho_graficos import gols_por_partida
from myclub.relatorio import gerar_relatorio
from tests.test_backup import preencher
from tests.test_clube_partidas import registrar
from tests.test_dados_invalidos import JOGADOR, PARTIDA, PRESENTE
from tests.test_exportacao import ler
from tests.test_identidade import png


def gravar(arquivo, dados):
    arquivo.write_text(json.dumps(dados), encoding='utf-8')


@pytest.mark.parametrize('dados', [None, False, '', 0, {}, {'versao': False, 'conteudo': []}])
def test_json_de_lista_exige_estrutura_valida(tmp_path, dados):
    arquivo = tmp_path / 'jogadores.json'
    gravar(arquivo, dados)
    anterior = arquivo.read_bytes()
    with pytest.raises(ErroDados, match='jogadores.json'):
        Clube.em_pasta(tmp_path)
    assert arquivo.read_bytes() == anterior


@pytest.mark.parametrize(
    ('outro', 'erro'),
    [
        ({'nome': 'Outro', 'numero': '12'}, 'identificador repetido'),
        ({'id': 'a2', 'nome': 'Outro'}, 'camisa repetidos'),
        ({'id': 'a2', 'numero': '12', 'nome': 'FULANO'}, 'nomes de jogadores repetidos'),
    ],
)
def test_elenco_recusa_duplicatas(tmp_path, outro, erro):
    gravar(tmp_path / 'jogadores.json', [JOGADOR, {**JOGADOR, **outro}])
    with pytest.raises(ErroDados, match=erro):
        Clube.em_pasta(tmp_path)


@pytest.mark.parametrize(
    'campos',
    [
        {'presentes': {}},
        {'data': ''},
        {'data': '1948-01-01'},
        {'presentes': [{**PRESENTE, 'gols': 0, 'assistencias': 1}]},
    ],
)
def test_partida_importada_obedece_as_regras(tmp_path, campos):
    gravar(tmp_path / 'partidas.json', [{**PARTIDA, **campos}])
    with pytest.raises(ErroDados, match='partidas.json'):
        Clube.em_pasta(tmp_path)


def test_importar_dois_amarelos_normaliza_o_vermelho(tmp_path):
    gravar(tmp_path / 'partidas.json', [{**PARTIDA, 'presentes': [{**PRESENTE, 'cartoes_amarelos': 2}]}])
    assert Clube.em_pasta(tmp_path).estatisticas('a1').cartoes_vermelhos == 1


@pytest.mark.parametrize('arquivos', [{'clube.json': '{}'}, {**backup.VAZIOS, 'clube.json': '{"escudo":"escudo.png"}'}])
def test_backup_incompleto_e_recusado(tmp_path, arquivos):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    origem = tmp_path / 'incompleto.zip'
    with zipfile.ZipFile(origem, 'w') as zipado:
        for nome, texto in arquivos.items():
            zipado.writestr(nome, texto)
    with pytest.raises(ErroValidacao, match='incompleto.zip'):
        clube.restaurar_backup(origem)
    assert len(clube.partidas()) == 1
    assert not (tmp_path / 'dados' / 'backups').exists()


def test_backup_com_compressao_incompativel_avisa(tmp_path, clube):
    origem = tmp_path / 'copia.zip'
    with zipfile.ZipFile(origem, 'w', compression=zipfile.ZIP_BZIP2) as zipado:
        for nome, texto in backup.VAZIOS.items():
            zipado.writestr(nome, texto)
    with pytest.raises(ErroValidacao, match='compactação incompatível'):
        clube.restaurar_backup(origem)


def test_duas_restauracoes_no_mesmo_instante_tem_copias_distintas(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    intermedio = Clube.em_pasta(tmp_path / 'outro')
    intermedio.cadastrar_jogador('Ciclano', 11, '15/03/1999', 'Zagueiro')
    primeiro = intermedio.fazer_backup(tmp_path / 'outro.zip')
    segundo = Clube.em_pasta(tmp_path / 'vazio').fazer_backup(tmp_path / 'vazio.zip')
    instante = datetime(2026, 1, 1, 12, 0)
    monkeypatch.setattr('myclub.clube.datetime', SimpleNamespace(now=lambda: instante))
    clube.restaurar_backup(primeiro)
    clube.restaurar_backup(segundo)

    nomes = []
    for copia in (tmp_path / 'dados' / 'backups').glob('*.zip'):
        with zipfile.ZipFile(copia) as zipado:
            [jogador] = json.loads(zipado.read('jogadores.json'))['conteudo']
            nomes.append(jogador['nome'])
    assert sorted(nomes) == ['Ciclano', 'Fulano']


def test_falha_na_limpeza_de_backups_nao_mascara_a_restauracao(tmp_path, monkeypatch, caplog):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    vazio = Clube.em_pasta(tmp_path / 'vazio').fazer_backup(tmp_path / 'vazio.zip')

    def pasta_travada(*args):
        raise PermissionError('pasta travada')

    monkeypatch.setattr(backup, 'apagar_antigos', pasta_travada)
    clube.restaurar_backup(vazio)
    assert not clube.jogadores()
    assert 'remover cópias antigas' in caplog.text


def test_backup_recusa_dados_grandes_sem_substituir_copia_anterior(tmp_path, monkeypatch):
    clube = Clube.em_pasta(tmp_path / 'dados')
    preencher(clube)
    destino = clube.fazer_backup(tmp_path / 'copia.zip')
    anterior = destino.read_bytes()
    monkeypatch.setattr(backup, 'TAMANHO_MAXIMO', 15)
    with pytest.raises(ErroValidacao, match='grande demais'):
        clube.fazer_backup(destino)
    assert destino.read_bytes() == anterior


def test_backup_avisa_se_escudo_referenciado_esta_ausente(tmp_path):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    clube.salvar_identidade('Clube', '#000000', '#ffffff', str(png(tmp_path / 'original.png')))
    escudo = dados / 'escudo.png'
    escudo.unlink()
    assert clube.caminho_escudo() is None
    with pytest.raises(ErroValidacao, match='escudo escudo.png está ausente'):
        clube.fazer_backup(tmp_path / 'copia.zip')


def test_backup_recusa_escudo_modificado_depois_de_salvar(tmp_path):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    clube.salvar_identidade('Clube', '#000000', '#ffffff', str(png(tmp_path / 'original.png')))
    (dados / 'escudo.png').write_bytes(b'incompleto')
    with pytest.raises(ErroValidacao, match='escudo.png está inválido'):
        clube.fazer_backup(tmp_path / 'copia.zip')


def test_restauracao_ainda_protege_os_dados_quando_o_escudo_atual_sumiu(tmp_path):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    preencher(clube)
    clube.salvar_identidade('Clube', '#000000', '#ffffff', str(png(tmp_path / 'original.png')))
    (dados / 'escudo.png').unlink()
    origem = Clube.em_pasta(tmp_path / 'origem').fazer_backup(tmp_path / 'vazio.zip')

    clube.restaurar_backup(origem)
    assert not clube.jogadores()

    [copia] = (dados / 'backups').glob('*.zip')
    recuperado = Clube.em_pasta(tmp_path / 'recuperado')
    recuperado.restaurar_backup(copia)
    assert [j.nome for j in recuperado.jogadores()] == ['Fulano']
    assert recuperado.identidade().escudo == ''


def test_backup_so_grava_com_extensao_zip(tmp_path):
    clube = Clube.em_pasta(tmp_path)
    preencher(clube)
    jogadores = tmp_path / 'jogadores.json'
    anterior = jogadores.read_bytes()
    with pytest.raises(ErroValidacao, match=r'\.zip'):
        clube.fazer_backup(jogadores)
    assert jogadores.read_bytes() == anterior


def test_escudo_pode_ser_selecionado_da_propria_pasta(tmp_path):
    clube = Clube.em_pasta(tmp_path / 'dados')
    clube.salvar_identidade('Clube', '#000000', '#ffffff', str(png(tmp_path / 'original.png')))
    escudo = clube.caminho_escudo()
    assert escudo is not None
    clube.salvar_identidade('Clube novo', '#000000', '#ffffff', str(escudo))
    assert clube.caminho_escudo() == escudo


def test_escudo_acima_do_limite_recebe_mensagem_do_campo(tmp_path, clube, monkeypatch):
    imagem = png(tmp_path / 'escudo.png')
    monkeypatch.setattr('myclub.clube.TAMANHO_MAXIMO_ESCUDO', 10)
    with pytest.raises(ErroValidacao, match='no máximo 2 MB') as erro:
        clube.salvar_identidade('Clube', '#000000', '#ffffff', str(imagem))
    assert erro.value.campo == 'escudo'


def test_falha_ao_apagar_escudo_obsoleto_nao_desfaz_gravacao(tmp_path, monkeypatch, caplog):
    dados = tmp_path / 'dados'
    clube = Clube.em_pasta(dados)
    clube.salvar_identidade('Clube', '#000000', '#ffffff', str(png(tmp_path / 'original.png')))
    unlink = Path.unlink

    def travar_escudo(self, *args, **kwargs):
        if self == dados / 'escudo.png':
            raise PermissionError('arquivo ocupado')
        return unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', travar_escudo)
    clube.salvar_identidade('Novo clube', '#000000', '#ffffff', '')
    assert Clube.em_pasta(dados).identidade().nome == 'Novo clube'
    assert clube.caminho_escudo() is None
    with zipfile.ZipFile(clube.fazer_backup(tmp_path / 'copia.zip')) as arquivo:
        assert 'escudo.png' not in arquivo.namelist()
    assert 'remover o escudo anterior' in caplog.text


def test_editar_partida_preserva_camisa_historica(clube):
    jogador = clube.cadastrar_jogador('Ana', 7, '01/01/1996', 'Meia')
    original = registrar(clube, '04/10/2024', {'07': {'gols': 1}})
    clube.alterar_jogador(jogador.id, 'Ana', 8, '01/01/1996', 'Meia')
    partida = clube.rascunho_de(original.id)
    clube.retirar_presente(partida, jogador.id)
    clube.adicionar_presente(partida, jogador.id, gols=2)
    salvo = clube.salvar_partida(partida, data='04/10/2024', adversario='Rival', gols_adversario='0', local='Casa')
    assert (salvo.presentes[0].numero, salvo.gols_pro) == ('07', 2)


def test_lista_de_partidas_nao_da_acesso_ao_cache(clube):
    preencher(clube)
    [jogador] = clube.jogadores()
    assert clube.estatisticas(jogador.id).gols == 2
    clube.partidas()[0].presentes.clear()
    assert clube.campanha().gols_pro == clube.estatisticas(jogador.id).gols == 2
    with pytest.raises(ErroValidacao, match='Partida não encontrada'):
        clube.rascunho_de('ausente')


def test_ranking_ignora_jogador_excluido_sem_gols(clube):
    jogador = clube.cadastrar_jogador('Ana', 7, '01/01/1996', 'Meia')
    registrar(clube, '04/10/2024', {'07': {'gols': 0}})
    clube.excluir_jogador(jogador.id)
    assert clube.ranking('gols') == []


def test_campo_numerico_muito_longo_e_ignorado_na_previa_e_recusado_ao_gravar(clube):
    partida = clube.nova_partida()
    campos = {'adversario': 'Rival', 'local': 'Casa', 'gols_adversario': '9' * 5000}
    assert clube.previa_da_partida(partida, **campos).gols_adversario == 0
    with pytest.raises(ErroValidacao, match='placar do adversário'):
        clube.salvar_partida(partida, data='04/10/2024', **campos)


def test_exportacao_identifica_duas_partidas_com_mesma_data_e_adversario(tmp_path, clube):
    clube.cadastrar_jogador('Ana', 7, '01/01/1996', 'Meia')
    for _ in range(2):
        registrar(clube, '04/10/2024', {'07': {'gols': 1}})
    _, partidas, presencas = exportar_planilhas(clube, tmp_path)
    ids_partidas = {linha[-1] for linha in ler(partidas)[1:]}
    assert len(ids_partidas) == 2
    assert {linha[-1] for linha in ler(presencas)[1:]} == ids_partidas


def test_falha_da_exportacao_mantem_a_planilha_anterior(tmp_path, clube):
    preencher(clube)
    existente = tmp_path / 'elenco.csv'
    existente.write_text('exportação anterior', encoding='utf-8')
    (tmp_path / 'partidas.csv').mkdir()
    with pytest.raises(OSError):
        exportar_planilhas(clube, tmp_path)
    assert existente.read_text(encoding='utf-8') == 'exportação anterior'
    assert not (tmp_path / 'presencas.csv').exists()


def test_falha_na_troca_remove_arquivo_novo(tmp_path, monkeypatch):
    replace = Path.replace

    def falhar_no_segundo(self, destino):
        if destino.name == 'segundo':
            raise PermissionError('arquivo ocupado')
        return replace(self, destino)

    monkeypatch.setattr(Path, 'replace', falhar_no_segundo)
    with pytest.raises(PermissionError), atualizar_arquivos(tmp_path, ('primeiro', 'segundo')) as novos:
        for nome in ('primeiro', 'segundo'):
            (novos / nome).write_text(nome, encoding='utf-8')
    assert list(tmp_path.iterdir()) == []


def test_pdf_com_nome_cjk_e_linha_longa(tmp_path, clube, caplog):
    clube.cadastrar_jogador('山田太郎', 7, '01/01/1996', 'Meia')
    clube.cadastrar_jogador('Nome ' * 800, 8, '01/01/1996', 'Meia')
    pdf = gerar_relatorio(clube, tmp_path / 'relatorio.pdf').read_bytes()
    assert pdf.startswith(b'%PDF')
    assert b'NotoSansJP' in pdf
    assert 'missing the following glyphs' not in caplog.text


def test_pdf_exibe_emoji_e_identifica_caractere_sem_fonte(tmp_path, clube, caplog):
    from myclub.dao.pdf import _texto

    clube.cadastrar_jogador('Jogador 🥅', 7, '01/01/1996', 'Meia')
    clube.cadastrar_jogador('Sem glifo \U000f0000', 8, '01/01/1996', 'Meia')
    pdf = gerar_relatorio(clube, tmp_path / 'caracteres.pdf').read_bytes()
    assert b'NotoEmoji' in pdf
    assert 'missing the following glyphs' not in caplog.text
    assert _texto('A\U000f0000', {ord('A')}) == 'A[U+F0000]'


def test_escala_para_muitos_gols_e_chave_desconhecida():
    assert escala(1550) == (2000, [0, 1000, 2000])
    with pytest.raises(ValueError, match='Estatística desconhecida'):
        estatistica('chutes')


def test_grafico_respeita_o_espaco_de_cada_partida():
    grafico = Mock()
    rotulos = [f'10/12/25 ({numero + 1})' for numero in range(120)]
    gols_por_partida(grafico, 640, 400, (rotulos, [1] * 120, [2] * 120))
    barras = grafico.draw_rectangle.call_args_list[2:]
    intervalos = [(chamada.args[0][0], chamada.args[1][0]) for chamada in barras]
    assert len(intervalos) == 240
    assert all(final < inicial for (_, final), (inicial, _) in zip(intervalos[:-1], intervalos[1:], strict=True))


def test_grafico_exibe_o_zero_sem_desenhar_barra_de_altura_nula():
    grafico = Mock()
    gols_por_partida(grafico, 640, 400, (['10/12'], [0], [1]))
    assert grafico.draw_rectangle.call_count == 3  # duas legendas e uma barra
    assert '0' in [chamada.args[0] for chamada in grafico.draw_text.call_args_list]
