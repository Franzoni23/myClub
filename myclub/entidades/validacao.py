"""Conferência do que vem dos arquivos JSON (dados gravados, editados à mão ou de um backup).

As regras de cadastro moram no `Clube`, mas valem só para o que o usuário digita. Estas
funções barram, na leitura, valores que quebrariam o app depois (uma cor que não é cor,
uma posição desconhecida). Levantam `ValueError`, que o `DAO` transforma em `ErroDados`.
"""

import dataclasses
import re
from datetime import date
from typing import Any, Collection

NUMERO_DA_CAMISA = re.compile(r'(0[1-9]|[1-9][0-9])')
COR_HEX = re.compile(r'#[0-9a-fA-F]{6}')
ANO_MINIMO = 1950


def texto(dados: dict, campo: str, *, vazio: bool = False) -> str:
    valor = dados[campo]
    if not isinstance(valor, str) or (not vazio and not valor.strip()):
        raise ValueError(f'{campo} inválido: {valor!r}')
    try:
        valor.encode('utf-8')
    except UnicodeError as erro:
        raise ValueError(f'{campo} contém texto que não pode ser gravado em UTF-8') from erro
    return valor


def inteiro(dados: dict, campo: str, maximo: int, padrao: Any = None) -> int:
    valor = dados[campo] if padrao is None else dados.get(campo, padrao)
    if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor <= maximo:
        raise ValueError(f'{campo} inválido: {valor!r} (de 0 a {maximo})')
    return valor


def data_iso(dados: dict, campo: str) -> date:
    valor = date.fromisoformat(texto(dados, campo))
    if valor.year < ANO_MINIMO or valor > date.today():
        raise ValueError(f'{campo} fora do intervalo aceito: {valor}')
    return valor


def um_de(dados: dict, campo: str, opcoes: Collection[str]) -> str:
    valor = dados[campo]
    if valor not in opcoes:
        raise ValueError(f'{campo} inválido: {valor!r}')
    return valor


def numero_da_camisa(dados: dict) -> str:
    valor = texto(dados, 'numero')
    if not NUMERO_DA_CAMISA.fullmatch(valor):
        raise ValueError(f'numero inválido: {valor!r} (de 01 a 99)')
    return valor


def cor(dados: dict, campo: str) -> str:
    valor = dados[campo]
    if not isinstance(valor, str) or not COR_HEX.fullmatch(valor):
        raise ValueError(f'{campo} inválida: {valor!r}')
    return valor


def sem_campos_desconhecidos(dados: dict, classe: type) -> None:
    """Recusa campos que a classe não tem: sinal de arquivo editado à mão ou de outro programa."""
    desconhecidos = set(dados) - {campo.name for campo in dataclasses.fields(classe)}
    if desconhecidos:
        raise ValueError(f'campos desconhecidos: {", ".join(sorted(desconhecidos))}')
