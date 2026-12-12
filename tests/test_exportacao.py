import csv
import json
from hashlib import sha256

from myclub.dao.base import PASTA_RECUPERACAO
from myclub.exportacao import exportar_planilhas
from tests.test_clube_partidas import registrar


def ler(arquivo):
    with arquivo.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f, delimiter=';'))


def test_exporta_elenco_partidas_e_presencas_para_abrir_no_excel(clube, tmp_path):
    clube.cadastrar_jogador('João da Silva', '09', '15/03/1999', 'Atacante')
    registrar(clube, '04/10/2024', {'09': {'gols': 2, 'cartoes_amarelos': 1}}, adversario='Vila Nova')

    arquivos = exportar_planilhas(clube, tmp_path / 'planilhas')

    assert sorted(a.name for a in arquivos) == ['elenco.csv', 'partidas.csv', 'presencas.csv']
    elenco = ler(tmp_path / 'planilhas' / 'elenco.csv')
    assert elenco[0] == ['Nº', 'Nome', 'Nascimento', 'Posição', 'PJ', 'Gols', 'Ass', 'CA', 'CV']
    assert elenco[1] == ['="09"', 'João da Silva', '15/03/1999', 'Atacante', '1', '2', '0', '1', '0']
    partidas = ler(tmp_path / 'planilhas' / 'partidas.csv')
    assert partidas[1][:-1] == [
        '04/10/2024',
        'Casa',
        'Vila Nova',
        '2',
        '1',
        '0',
        'V',
        'Clube Exemplo 2 x 1 Vila Nova',
    ]
    presencas = ler(tmp_path / 'planilhas' / 'presencas.csv')
    assert presencas[1][:-1] == ['04/10/2024', 'Vila Nova', '="09"', 'João da Silva', '2', '0', '1', '0']
    assert partidas[0][-1] == presencas[0][-1] == 'ID da partida'
    assert partidas[1][-1] == presencas[1][-1] == clube.partidas()[0].id
    assert (tmp_path / 'planilhas' / 'elenco.csv').read_bytes().startswith(b'\xef\xbb\xbf')  # acentos no Excel


def test_exporta_so_a_temporada_escolhida(clube, tmp_path):
    clube.cadastrar_jogador('João da Silva', '09', '15/03/1999', 'Atacante')
    registrar(clube, '04/10/2024', {'09': {'gols': 2}})
    registrar(clube, '04/10/2025', {'09': {'gols': 1}})

    exportar_planilhas(clube, tmp_path, temporada=2025)
    exportar_planilhas(clube, tmp_path, temporada=2024)  # não apaga a de 2025

    assert len(ler(tmp_path / 'partidas-2025.csv')) == 2
    assert ler(tmp_path / 'elenco-2025.csv')[1][5] == '1'
    assert ler(tmp_path / 'elenco-2024.csv')[1][5] == '2'


def test_exportacao_recupera_planilhas_interrompidas_de_outra_temporada(clube, tmp_path):
    anterior = b'planilha anterior'
    nome = 'elenco-2025.csv'
    pendente = tmp_path / PASTA_RECUPERACAO
    copias = pendente / 'anteriores'
    copias.mkdir(parents=True)
    (copias / nome).write_bytes(anterior)
    (pendente / 'manifesto.json').write_text(json.dumps({nome: sha256(anterior).hexdigest()}), encoding='utf-8')
    (tmp_path / nome).write_text('exportação interrompida', encoding='utf-8')

    arquivos = exportar_planilhas(clube, tmp_path, temporada=2024)

    assert {arquivo.name for arquivo in arquivos} == {'elenco-2024.csv', 'partidas-2024.csv', 'presencas-2024.csv'}
    assert all(arquivo.is_file() for arquivo in arquivos)
    assert (tmp_path / nome).read_bytes() == anterior
    assert not pendente.exists()


def test_textos_que_o_excel_leria_como_formula_ganham_apostrofo(tmp_path):
    from myclub.dao.planilhas import gravar_csv

    gravar_csv(
        tmp_path / 't.csv', ['A', 'B', 'C', 'D'], [['=HYPERLINK("x")', '+3', '@soma', 'Vila Nova'], [-2, 0, '', '-']]
    )

    assert ler(tmp_path / 't.csv')[1:] == [
        ['\'=HYPERLINK("x")', '+3', "'@soma", 'Vila Nova'],
        ['-2', '0', '', "'-"],
    ]


def test_camisa_vai_como_texto_para_o_excel_nao_virar_numero(tmp_path):
    from myclub.dao.planilhas import TextoNoExcel, gravar_csv

    gravar_csv(tmp_path / 't.csv', ['Nº'], [[TextoNoExcel('07')], [TextoNoExcel('a"b')]])
    assert (tmp_path / 't.csv').read_text(encoding='utf-8-sig').splitlines() == ['Nº', '"=""07"""', '"=""a""""b"""']


def test_csv_preserva_texto_com_espacamento_e_sinal_unicode(tmp_path):
    from myclub.dao.planilhas import gravar_csv

    caminho = gravar_csv(tmp_path / 't.csv', ['Texto'], [['  + Projeto'], ['\u00a0＋ Projeto'], ['\nProjeto']])
    assert ler(caminho)[1:] == [["'  + Projeto"], ["'\u00a0＋ Projeto"], ["'\nProjeto"]]
