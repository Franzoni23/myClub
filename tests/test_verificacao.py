import pytest

from myclub.clube import Clube
from myclub.verificacao import verificar, verificar_dados


def test_verificacao_usa_cada_forma_de_gravar_numa_pasta_temporaria(tmp_path):
    arquivos = verificar_dados(tmp_path)
    nomes = sorted(a.name for a in arquivos)
    assert nomes == ['backup.zip', 'elenco.csv', 'partidas.csv', 'presencas.csv', 'relatorio.pdf']
    assert all(a.stat().st_size > 0 for a in arquivos)
    restaurado = Clube.em_pasta(tmp_path / 'restaurado')
    restaurado.restaurar_backup(tmp_path / 'backup.zip')
    assert [j.nome for j in restaurado.jogadores()] == ['João da Silva']
    restaurado.selecionar_elenco('Reservas')
    assert [j.nome for j in restaurado.jogadores()] == ['Beatriz Lima']


def test_verificacao_pode_rodar_duas_vezes(tmp_path, monkeypatch):
    chamadas = []
    monkeypatch.setattr('myclub.verificacao.abrir_e_fechar_a_janela', chamadas.append)
    assert verificar(tmp_path).read_text(encoding='utf-8').startswith('ok\n')
    assert verificar(tmp_path).read_text(encoding='utf-8').startswith('ok\n')
    assert len(chamadas) == 2
    assert not (tmp_path / 'dados').exists()


def test_verificacao_registra_falha(tmp_path, monkeypatch):
    def falhar(_):
        raise RuntimeError('janela indisponível')

    monkeypatch.setattr('myclub.verificacao.abrir_e_fechar_a_janela', falhar)
    with pytest.raises(RuntimeError, match='janela indisponível'):
        verificar(tmp_path)
    assert (tmp_path / 'verificacao.txt').read_text(encoding='utf-8').startswith('erro:')
