from datetime import date

from fpdf import FPDF

from myclub.relatorio import gerar_relatorio, secoes_do_relatorio
from tests.test_clube_partidas import registrar

HOJE = date(2026, 12, 6)


def _clube_com_jogos(clube):
    clube.cadastrar_jogador('João da Silva', '09', '15/03/1999', 'Atacante')
    clube.cadastrar_jogador('André Ávila', '11', '01/10/1994', 'Atacante')
    registrar(clube, '04/10/2025', {'09': {'gols': 1}}, adversario='Vila Nova', gols_adversario='0')
    registrar(clube, '04/10/2026', {'09': {'gols': 2}, '11': {'assistencias': 1}}, adversario='Vila Nova')
    return clube


def test_relatorio_da_temporada_tem_campanha_partidas_destaques_elenco_e_adversarios(clube):
    titulo, subtitulo, secoes = secoes_do_relatorio(_clube_com_jogos(clube), temporada=2026, hoje=HOJE)

    assert titulo == 'Clube Exemplo'
    assert subtitulo == 'Temporada 2026 · gerado em 06/12/2026'
    por_titulo = {s.titulo: s for s in secoes}
    assert list(por_titulo) == ['Campanha', 'Partidas', 'Artilharia', 'Assistências', 'Elenco', 'Adversários']
    assert por_titulo['Campanha'].linhas == [[1, 1, 0, 0, 2, 1, '+1']]
    assert por_titulo['Partidas'].linhas == [['04/10/2026', 'Casa', 'Clube Exemplo 2 x 1 Vila Nova', 'V']]
    assert por_titulo['Artilharia'].linhas == [['1º', 'João da Silva', 2]]
    assert por_titulo['Elenco'].colunas == ['Nº', 'Nome', 'Posição', 'PJ', 'Gols', 'Ass', 'CA', 'CV']


def test_relatorio_de_todas_as_temporadas(clube):
    _, subtitulo, secoes = secoes_do_relatorio(_clube_com_jogos(clube), hoje=HOJE)
    assert subtitulo == 'Todas as temporadas · gerado em 06/12/2026'
    assert len(next(s for s in secoes if s.titulo == 'Partidas').linhas) == 2


def test_gera_o_arquivo_pdf(clube, tmp_path):
    arquivo = gerar_relatorio(_clube_com_jogos(clube), tmp_path / 'relatorios' / 'temporada.pdf', temporada=2026)
    assert arquivo.read_bytes().startswith(b'%PDF')


def test_relatorio_sem_partidas_ainda_gera_o_arquivo(clube, tmp_path):
    _, _, secoes = secoes_do_relatorio(clube, hoje=HOJE)
    assert [s.titulo for s in secoes] == ['Campanha', 'Partidas', 'Elenco', 'Adversários']
    assert gerar_relatorio(clube, tmp_path / 'vazio.pdf').exists()


def test_relatorio_aceita_nomes_fora_do_portugues(clube, tmp_path):
    clube.cadastrar_jogador('Łukasz Šimić', '10', '01/01/2000', 'Meia')
    registrar(clube, '01/02/2025', {'10': {'gols': 1}}, adversario='São Paulo – B “Reservas”')
    arquivo = gerar_relatorio(clube, tmp_path / 'relatorio.pdf')
    assert arquivo.read_bytes().startswith(b'%PDF')


def test_cabecalho_quebra_nome_largo_sem_sobrepor_o_subtitulo(clube, tmp_path, monkeypatch):
    faixas = []

    class PdfMedido(FPDF):
        def multi_cell(self, *args, **kwargs):
            inicio = self.get_y()
            saida = super().multi_cell(*args, **kwargs)
            if kwargs.get('fill') and kwargs.get('w') == self.w:
                faixas.append((kwargs['text'], inicio, self.get_y() - inicio))
            return saida

    monkeypatch.setattr('myclub.dao.pdf.FPDF', PdfMedido)
    nome = 'W' * 40
    clube.salvar_identidade(nome, '#0f2340', '#c8102e')
    clube.criar_elenco('Sub-20')
    gerar_relatorio(clube, tmp_path / 'relatorio.pdf')

    titulo, subtitulo = faixas
    assert titulo[0] == nome and titulo[2] > 8
    assert subtitulo[0].startswith('Elenco Sub-20')
    assert subtitulo[1] == titulo[1] + titulo[2]
