"""Lê e confere imagens PNG e GIF usadas como escudo."""

import math
import struct
import zlib
from io import BytesIO
from pathlib import Path
from typing import Tuple

from PIL import Image

ASSINATURA_PNG = b'\x89PNG\r\n\x1a\n'
ASSINATURAS_GIF = (b'GIF87a', b'GIF89a')
# Canais por tipo de cor do PNG: cinza, RGB, paleta, cinza com alfa, RGB com alfa.
CANAIS_PNG = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
PROFUNDIDADES_PNG = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
# Passadas do entrelaçamento Adam7: (coluna inicial, linha inicial, passo na coluna, passo na linha).
ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
# Um escudo não precisa de mais que isso. Um PNG pequeno pode descompactar para gigabytes
# (só zeros comprimem muito), e a janela abriria a imagem inteira na memória.
MAXIMO_DE_PIXELS = 4096 * 4096
TAMANHO_MAXIMO_ESCUDO = 2 * 1024 * 1024
SOBRA_ACEITA = 64 * 1024  # bytes a mais depois dos pixels, que alguns programas deixam


def tamanho_imagem(caminho) -> Tuple[int, int]:
    """(largura, altura), lidos só do cabeçalho. Levanta ValueError se não for PNG nem GIF."""
    with Path(caminho).open('rb') as arquivo:
        cabecalho = arquivo.read(32)
    if len(cabecalho) >= 24 and cabecalho.startswith(ASSINATURA_PNG) and cabecalho[12:16] == b'IHDR':
        return struct.unpack('>II', cabecalho[16:24])
    if cabecalho[:6] in ASSINATURAS_GIF and len(cabecalho) >= 10:
        return struct.unpack('<HH', cabecalho[6:10])
    raise ValueError('não é uma imagem PNG ou GIF')


def conferir_imagem(caminho) -> Tuple[int, int]:
    """Como `tamanho_imagem`, mas lê o arquivo inteiro e recusa imagens estragadas.

    Um PNG com o cabeçalho certo e o resto corrompido passaria por `tamanho_imagem` e só
    falharia ao abrir a janela, todas as vezes. Aqui ele é recusado antes de virar escudo.
    """
    _, _, tamanho = ler_imagem_conferida(caminho)
    return tamanho


def ler_imagem_conferida(caminho) -> tuple[bytes, str, tuple[int, int]]:
    """Devolve os bytes validados, a extensão real e as dimensões da imagem."""
    with Path(caminho).open('rb') as arquivo:
        dados = arquivo.read(TAMANHO_MAXIMO_ESCUDO + 1)
    if len(dados) > TAMANHO_MAXIMO_ESCUDO:
        raise ValueError('o escudo pode ter no máximo 2 MB')
    if dados.startswith(ASSINATURA_PNG):
        extensao = '.png'
        tamanho = _conferir_png(dados)
    elif dados[:6] in ASSINATURAS_GIF:
        extensao = '.gif'
        tamanho = _conferir_gif(dados)
    else:
        raise ValueError('não é uma imagem PNG ou GIF')
    try:
        with Image.open(BytesIO(dados)) as imagem:
            _conferir_tamanho(*imagem.size)
            imagem.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as erro:
        raise ValueError('não foi possível decodificar a imagem') from erro
    return dados, extensao, tamanho


def _conferir_png(dados: bytes) -> Tuple[int, int]:
    posicao, blocos = len(ASSINATURA_PNG), []
    while True:
        if posicao + 12 > len(dados):
            raise ValueError('PNG cortado no meio')
        (tamanho,) = struct.unpack('>I', dados[posicao : posicao + 4])
        tipo = dados[posicao + 4 : posicao + 8]
        conteudo = dados[posicao + 8 : posicao + 8 + tamanho]
        fim = posicao + 8 + tamanho
        if fim + 4 > len(dados):
            raise ValueError('PNG cortado no meio')
        (crc,) = struct.unpack('>I', dados[fim : fim + 4])
        if zlib.crc32(tipo + conteudo) != crc:
            raise ValueError(f'PNG com o bloco {tipo!r} corrompido')
        blocos.append((tipo, conteudo))
        posicao = fim + 4
        if tipo == b'IEND':
            break
    if blocos[0][0] != b'IHDR' or len(blocos[0][1]) != 13:
        raise ValueError('PNG sem cabeçalho')
    largura, altura, profundidade, cor, compressao, filtro, entrelacamento = struct.unpack('>IIBBBBB', blocos[0][1])
    if not largura or not altura or profundidade not in PROFUNDIDADES_PNG.get(cor, ()):
        raise ValueError('PNG com cabeçalho inválido')
    if compressao or filtro or entrelacamento not in (0, 1):
        raise ValueError('PNG com cabeçalho inválido')
    _conferir_tamanho(largura, altura)

    bits = profundidade * CANAIS_PNG[cor]
    passadas = [(0, 0, 1, 1)] if entrelacamento == 0 else ADAM7
    esperado = 0
    for coluna, linha, passo_coluna, passo_linha in passadas:
        colunas = math.ceil((largura - coluna) / passo_coluna) if largura > coluna else 0
        linhas = math.ceil((altura - linha) / passo_linha) if altura > linha else 0
        if colunas and linhas:
            esperado += linhas * (1 + math.ceil(colunas * bits / 8))

    comprimido = b''.join(conteudo for tipo, conteudo in blocos if tipo == b'IDAT')
    try:
        descompactador = zlib.decompressobj()
        # Nunca descompacta muito mais do que a imagem precisa, por menor que seja o arquivo.
        pixels = descompactador.decompress(comprimido, esperado)
        descompactador.decompress(descompactador.unconsumed_tail, SOBRA_ACEITA)
    except zlib.error as erro:
        raise ValueError('PNG com a imagem corrompida') from erro
    if len(pixels) < esperado or not descompactador.eof:
        raise ValueError('PNG com a imagem incompleta')
    return largura, altura


def _conferir_gif(dados: bytes) -> Tuple[int, int]:
    if len(dados) < 14:
        raise ValueError('GIF cortado no meio')
    largura, altura = struct.unpack('<HH', dados[6:10])
    if not largura or not altura:
        raise ValueError('GIF com cabeçalho inválido')
    _conferir_tamanho(largura, altura)
    if b',' not in dados[13:] or not dados.rstrip(b'\x00').endswith(b';'):
        raise ValueError('GIF cortado no meio')
    return largura, altura


def _conferir_tamanho(largura: int, altura: int) -> None:
    if largura * altura > MAXIMO_DE_PIXELS:
        raise ValueError(f'imagem grande demais ({largura}x{altura} pixels)')
