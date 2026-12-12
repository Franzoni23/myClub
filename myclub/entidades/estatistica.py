"""O que se conta de cada jogador numa partida: gols, assistências e cartões.

Esta tabela é o único lugar que lista as estatísticas. Os limites, as colunas
das tabelas, os rankings, os filtros e os campos do formulário de partida saem
daqui. Uma estatística nova (como foram as assistências) começa por uma linha a
mais nesta tabela e um campo a mais em `Presente` e em `Estatisticas`.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Estatistica:
    chave: str  # nome do campo em Presente e em Estatisticas
    nome: str  # como aparece nas mensagens
    sigla: str  # título curto da coluna nas tabelas
    maximo: int  # limite por jogador em uma partida
    ranking: str  # título do ranking na aba Estatísticas
    filtro: str  # opção no filtro do histórico do jogador


GOLS = Estatistica('gols', 'gols', 'Gols', 99, 'Artilharia', 'Com gol')
ASSISTENCIAS = Estatistica('assistencias', 'assistências', 'Ass', 99, 'Assistências', 'Com assistência')
CARTOES_AMARELOS = Estatistica(
    'cartoes_amarelos', 'cartões amarelos', 'CA', 2, 'Cartões amarelos', 'Com cartão amarelo'
)
CARTOES_VERMELHOS = Estatistica(
    'cartoes_vermelhos', 'cartões vermelhos', 'CV', 1, 'Cartões vermelhos', 'Com cartão vermelho'
)

ESTATISTICAS = (GOLS, ASSISTENCIAS, CARTOES_AMARELOS, CARTOES_VERMELHOS)
CHAVES = tuple(e.chave for e in ESTATISTICAS)


def estatistica(chave: str) -> Estatistica:
    for item in ESTATISTICAS:
        if item.chave == chave:
            return item
    raise ValueError(f'Estatística desconhecida: {chave}')
