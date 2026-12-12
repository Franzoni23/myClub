"""Gera e restaura o ZIP com os dados e o escudo do clube."""

import json
import os
import shutil
import zipfile
import zlib
from pathlib import Path
from typing import List

from myclub.dao.base import VERSAO, arquivo_atomico, atualizar_arquivos, validar_destino
from myclub.entidades.identidade import ARQUIVOS_DE_ESCUDO, Identidade
from myclub.erros import ErroDados, ErroValidacao
from myclub.imagens import TAMANHO_MAXIMO_ESCUDO, ler_imagem_conferida

COLECOES = ('jogadores.json', 'partidas.json')
DADOS = (*COLECOES, 'clube.json')
TAMANHO_MAXIMO = 20 * 1024 * 1024  # por arquivo de dentro do zip, depois de descompactado
TAMANHO_MAXIMO_ZIP = len(DADOS) * TAMANHO_MAXIMO + len(ARQUIVOS_DE_ESCUDO) * TAMANHO_MAXIMO_ESCUDO + 1024 * 1024
PERMITIDOS = DADOS + ARQUIVOS_DE_ESCUDO
VAZIOS = {'jogadores.json': '[]', 'partidas.json': '[]', 'clube.json': '{}'}


def arquivos_do_clube(pasta) -> List[Path]:
    pasta = Path(pasta)
    return [pasta / nome for nome in PERMITIDOS if (pasta / nome).is_file()]


def criar(pasta, destino, identidade: Identidade, *, copia_local: bool = False) -> Path:
    """Junta o elenco, as partidas, a identidade e o escudo em um ZIP restaurável."""
    pasta, destino = Path(pasta), validar_destino(destino, '.zip')
    escudo = identidade.escudo
    clube = json.dumps({'versao': VERSAO, 'conteudo': identidade.para_dict()}, ensure_ascii=False).encode('utf-8')
    if not copia_local and len(clube) > TAMANHO_MAXIMO:
        raise ErroValidacao('clube.json é grande demais para gerar um backup restaurável.')
    with arquivo_atomico(destino) as temporario:
        with zipfile.ZipFile(temporario, 'w', compression=zipfile.ZIP_DEFLATED) as arquivo_zip:
            arquivo_zip.writestr('clube.json', clube)
            for nome in (*COLECOES, escudo) if escudo else COLECOES:
                arquivo = pasta / nome
                if arquivo.is_file():
                    if not copia_local and arquivo.stat().st_size > TAMANHO_MAXIMO:
                        raise ErroValidacao(f'{nome} é grande demais para gerar um backup restaurável.')
                    if nome == escudo:
                        try:
                            dados, _, _ = ler_imagem_conferida(arquivo)
                        except ValueError as erro:
                            raise ErroValidacao(f'O escudo {nome} está inválido. Troque ou remova a imagem.') from erro
                        arquivo_zip.writestr(nome, dados)
                    else:
                        arquivo_zip.write(arquivo, nome)
                elif nome in VAZIOS:
                    arquivo_zip.writestr(nome, VAZIOS[nome])
                else:
                    raise ErroValidacao(f'O escudo {nome} está ausente. Substitua ou remova o escudo antes do backup.')
    return destino


def extrair(origem, pasta) -> None:
    """Extrai um backup em `pasta`. Recusa o que não for um backup do myClub."""
    try:
        with Path(origem).open('rb') as entrada:
            if os.fstat(entrada.fileno()).st_size > TAMANHO_MAXIMO_ZIP:
                raise ErroDados(f'{Path(origem).name} excede o limite de tamanho do ZIP.')
            with zipfile.ZipFile(entrada) as arquivo_zip:
                nomes = arquivo_zip.namelist()
                if set(nomes) - set(PERMITIDOS) or len(nomes) != len(set(nomes)) or not set(DADOS).issubset(nomes):
                    raise ErroDados(f'{Path(origem).name} não é um backup completo e válido do myClub.')
                arquivos = arquivo_zip.infolist()
                if any(
                    info.file_size > (TAMANHO_MAXIMO if info.filename in DADOS else TAMANHO_MAXIMO_ESCUDO)
                    for info in arquivos
                ):
                    raise ErroDados(f'{Path(origem).name} tem um arquivo grande demais para ser um backup do myClub.')
                if any(info.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED) for info in arquivos):
                    raise ErroDados(f'{Path(origem).name} usa um método de compactação incompatível.')
                Path(pasta).mkdir(parents=True, exist_ok=True)
                for info in arquivos:
                    with arquivo_zip.open(info) as dentro, (Path(pasta) / info.filename).open('wb') as saida:
                        shutil.copyfileobj(dentro, saida)
    except ErroDados:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, EOFError, zlib.error) as erro:
        raise ErroDados(f'Não foi possível abrir {Path(origem).name}: {erro}') from erro


def substituir(origem, destino) -> None:
    """Troca os dados do clube, incluindo a remoção de um escudo ausente no backup."""
    with atualizar_arquivos(Path(destino), PERMITIDOS) as novos:
        for arquivo in arquivos_do_clube(origem):
            shutil.copyfile(arquivo, novos / arquivo.name)


def apagar_antigos(pasta, padrao: str, manter: int) -> None:
    """Deixa só os `manter` arquivos mais recentes de `pasta` que casam com `padrao` (pelo nome, que leva a data)."""
    for arquivo in sorted(Path(pasta).glob(padrao), reverse=True)[manter:]:
        arquivo.unlink(missing_ok=True)
