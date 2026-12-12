"""Regras do clube: cadastro do elenco, registro de partidas e estatísticas.

As telas e os controladores só conversam com `Clube`. Toda validação,
normalização de nomes e cálculo de estatística mora aqui, então pode ser
testada sem abrir nenhuma janela.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from myclub.dao import backup
from myclub.dao.base import DAO, DAOUnico, assegurar_sem_recuperacao, atualizar_arquivos, recuperar_arquivos
from myclub.entidades.elenco import PRINCIPAL, Elenco, nome_comparavel, validar_nome
from myclub.entidades.estatistica import CARTOES_AMARELOS, CARTOES_VERMELHOS, CHAVES, ESTATISTICAS, estatistica
from myclub.entidades.identidade import ARQUIVOS_DE_ESCUDO, Identidade
from myclub.entidades.identificador import novo_id
from myclub.entidades.jogador import POSICOES, Jogador
from myclub.entidades.partida import CASA, DERROTA, EMPATE, FORMATO_DATA, LOCAIS, MAXIMO_GOLS, VITORIA, Partida
from myclub.entidades.presente import Presente
from myclub.entidades.validacao import ANO_MINIMO, COR_HEX
from myclub.erros import ErroDados, ErroValidacao
from myclub.imagens import TAMANHO_MAXIMO_ESCUDO, conferir_imagem, ler_imagem_conferida
from myclub.registro import log

TAMANHO_MAXIMO_NOME_CLUBE = 40
BACKUPS_GUARDADOS = 10  # cópias automáticas mantidas em `backups/` antes de cada restauração
# Valores de `escudo` em salvar_identidade, além do caminho de uma imagem nova.
MANTER_ESCUDO, REMOVER_ESCUDO = None, ''
PREPOSICOES = {'da', 'das', 'de', 'di', 'do', 'dos', 'du', 'e', 'para'}
SEPARADORES_DO_NOME = re.compile(r"([-'’])")
# Siglas com vogal que aparecem em nomes de times. Num nome todo em maiúsculas, só elas e as
# palavras sem vogal ('FC', 'PSG') continuam em maiúsculas; 'SÃO' e 'RIO' viram 'São' e 'Rio'.
SIGLAS_COM_VOGAL = {'AA', 'ABC', 'AC', 'AD', 'AS', 'CA', 'CE', 'CR', 'EC', 'RB', 'SE', 'UD'}
VOGAIS = set('aeiouy')


@dataclass(frozen=True)
class Estatisticas:
    partidas: int = 0
    gols: int = 0
    assistencias: int = 0
    cartoes_amarelos: int = 0
    cartoes_vermelhos: int = 0


SUFIXO_EXCLUIDO = ' (saiu)'


@dataclass(frozen=True)
class JogadorExcluido:
    """Quem já saiu do elenco mas tem Presentes nas partidas: aparece nos rankings com o nome do histórico.

    O `nome` leva o sufixo ' (saiu)', para não se confundir com alguém do elenco de mesmo nome
    (um jogador que voltou e foi cadastrado de novo, por exemplo).
    """

    id: str
    nome: str
    numero: str


Colocado = Union[Jogador, JogadorExcluido]


@dataclass(frozen=True)
class Campanha:
    partidas: int = 0
    vitorias: int = 0
    empates: int = 0
    derrotas: int = 0
    gols_pro: int = 0
    gols_contra: int = 0


def so_digitos(texto: str) -> bool:
    """Só 0-9. `str.isdigit()` aceita '²' e outros dígitos que quebram o `int()`."""
    return re.fullmatch(r'[0-9]+', texto) is not None


def _numero_limitado(valor, maximo: int) -> Optional[int]:
    texto = str(valor).strip()
    if not so_digitos(texto):
        return None
    texto = texto.lstrip('0') or '0'
    if len(texto) > len(str(maximo)):
        return None
    numero = int(texto)
    return numero if numero <= maximo else None


def _capitalizar(palavra: str) -> str:
    """'joão-pedro' -> 'João-Pedro', "d'ávila" -> "D'Ávila". 'McDonald' (já misturado) fica como está."""
    if palavra[:1].isupper() and any(c.isupper() for c in palavra[1:]) and any(c.islower() for c in palavra):
        return palavra
    partes = SEPARADORES_DO_NOME.split(palavra.lower())
    return ''.join(parte if SEPARADORES_DO_NOME.fullmatch(parte) else parte[:1].upper() + parte[1:] for parte in partes)


def _sigla(palavra: str, nome_todo_em_maiusculas: bool) -> bool:
    """'FC', 'PSG', 'EC': até 4 letras em maiúsculas.

    Num nome todo em maiúsculas não dá para saber o que o usuário quis destacar, então só
    valem as siglas conhecidas e as palavras sem vogal.
    """
    letras = [c for c in palavra if c.isalpha()]
    if not letras or not all(c.isupper() for c in letras) or len(letras) > 4:
        return False
    if not nome_todo_em_maiusculas:
        return True
    sem_vogal = not any(c in VOGAIS for c in sem_acentos(''.join(letras)))
    return sem_vogal or ''.join(letras) in SIGLAS_COM_VOGAL


def normalizar_nome(nome: str, manter_siglas: bool = False) -> str:
    """'  joão DA silva ' -> 'João da Silva'. A primeira palavra sempre começa com maiúscula.

    Com `manter_siglas` (nomes de times), 'são paulo FC' -> 'São Paulo FC' e 'PSG' fica 'PSG'.
    """
    palavras = nome.split()
    todo_em_maiusculas = not any(c.islower() for c in nome)
    normalizadas = []
    for i, p in enumerate(palavras):
        if i > 0 and p.lower() in PREPOSICOES:
            normalizadas.append(p.lower())
        elif manter_siglas and _sigla(p, todo_em_maiusculas):
            normalizadas.append(p)
        else:
            normalizadas.append(_capitalizar(p))
    return ' '.join(normalizadas)


def sem_acentos(texto: str) -> str:
    """'Grêmio' -> 'gremio': para comparar nomes sem diferenciar acentos nem maiúsculas."""
    decomposto = unicodedata.normalize('NFKD', texto)
    return ''.join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def _campanha_de(partidas: List[Partida]) -> Campanha:
    resultados = [p.resultado for p in partidas]
    return Campanha(
        partidas=len(partidas),
        vitorias=resultados.count(VITORIA),
        empates=resultados.count(EMPATE),
        derrotas=resultados.count(DERROTA),
        gols_pro=sum(p.gols_pro for p in partidas),
        gols_contra=sum(p.gols_adversario for p in partidas),
    )


class Clube:
    def __init__(self, jogadores: DAO[Jogador], partidas: DAO[Partida], identidade: DAOUnico[Identidade], pasta):
        self.__jogadores = jogadores
        self.__partidas = partidas
        self.__identidade = identidade
        self.__pasta = Path(pasta)  # onde fica a imagem do escudo
        self.__elenco_ativo = PRINCIPAL
        # Estatísticas por temporada, recalculadas só quando uma partida muda.
        self.__estatisticas: Dict[Optional[int], Dict[str, Estatisticas]] = {}

    @classmethod
    def em_pasta(cls, pasta) -> Clube:
        recuperar_arquivos(Path(pasta), backup.PERMITIDOS)
        return cls(*cls.__daos(Path(pasta)), pasta)

    @staticmethod
    def __daos(pasta: Path) -> Tuple[DAO[Jogador], DAO[Partida], DAOUnico[Identidade]]:
        jogadores = DAO(pasta / 'jogadores.json', Jogador, chave='id')
        partidas = DAO(pasta / 'partidas.json', Partida, chave='id')
        identidade = DAOUnico(pasta / 'clube.json', Identidade)
        elencos = {PRINCIPAL.id, *(elenco.id for elenco in identidade.get().elencos)}
        elenco = list(jogadores.get_all())
        if len({(j.elenco_id, j.numero) for j in elenco}) != len(elenco):
            raise ErroDados(f'{pasta / "jogadores.json"} contém números de camisa repetidos.')
        if len({(j.elenco_id, j.nome.lower()) for j in elenco}) != len(elenco):
            raise ErroDados(f'{pasta / "jogadores.json"} contém nomes de jogadores repetidos.')
        grupos = {j.id: j.elenco_id for j in elenco}
        if not set(grupos.values()).issubset(elencos):
            raise ErroDados(f'{pasta / "jogadores.json"} aponta para um elenco inexistente.')
        for partida in partidas.get_all():
            if partida.elenco_id not in elencos:
                raise ErroDados(f'{pasta / "partidas.json"} aponta para um elenco inexistente.')
            for presente in partida.presentes:
                if grupos.setdefault(presente.jogador_id, partida.elenco_id) != partida.elenco_id:
                    raise ErroDados(f'{pasta / "partidas.json"} contém um jogador vinculado a mais de um elenco.')
        return jogadores, partidas, identidade

    # ---------------------------------------------------------------- backup

    def fazer_backup(self, destino) -> Path:
        """Grava elenco, partidas, identidade e escudo num arquivo .zip."""
        assegurar_sem_recuperacao(self.__pasta)
        return backup.criar(self.__pasta, destino, self.identidade())

    def restaurar_backup(self, origem) -> None:
        """Troca todos os dados pelos do backup.

        O backup é conferido antes; se estiver estragado, nada muda. Os dados atuais
        ficam guardados em `backups/` dentro da pasta de dados.
        """
        assegurar_sem_recuperacao(self.__pasta)
        with tempfile.TemporaryDirectory() as temporaria:
            try:
                backup.extrair(origem, temporaria)
                pasta_extraida = Path(temporaria)
                *_, identidade = self.__daos(pasta_extraida)
                nome_escudo = identidade.get().escudo
                if nome_escudo:
                    escudo = pasta_extraida / nome_escudo
                    if not escudo.is_file():
                        raise ErroDados(f'{Path(origem).name} está sem o escudo indicado em clube.json.')
                    conferir_imagem(escudo)
                for sobra in ARQUIVOS_DE_ESCUDO:
                    if sobra != nome_escudo:
                        (pasta_extraida / sobra).unlink(missing_ok=True)
            except ErroDados as erro:
                # Mostra 'backup.zip/clube.json' no lugar do caminho da pasta temporária.
                mensagem = str(erro).replace(str(Path(temporaria)) + os.sep, f'{Path(origem).name}/')
                raise ErroValidacao(mensagem) from erro
            except (OSError, ValueError):
                raise ErroValidacao(f'{Path(origem).name} traz um escudo que não é uma imagem PNG ou GIF.') from None
            momento = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            pasta_backups = self.__pasta / 'backups'
            identidade_anterior = self.identidade()
            if identidade_anterior.escudo and self.caminho_escudo() is None:
                log.warning('Cópia automática criada sem o escudo anterior porque a imagem está ausente ou inválida')
                identidade_anterior = replace(identidade_anterior, escudo='')
            backup.criar(
                self.__pasta,
                pasta_backups / f'antes-de-restaurar-{momento}-{novo_id()}.zip',
                identidade_anterior,
                copia_local=True,
            )
            backup.substituir(temporaria, self.__pasta)
            self.__recarregar()
            try:
                backup.apagar_antigos(pasta_backups, 'antes-de-restaurar-*.zip', BACKUPS_GUARDADOS)
            except OSError:
                log.warning('Não foi possível remover cópias antigas do backup', exc_info=True)

    def __recarregar(self) -> None:
        self.__jogadores, self.__partidas, self.__identidade = self.__daos(self.__pasta)
        anterior = self.__elenco_ativo.id
        self.__elenco_ativo = next((elenco for elenco in self.elencos() if elenco.id == anterior), PRINCIPAL)
        self.__estatisticas.clear()

    # ------------------------------------------------------------- identidade

    def identidade(self) -> Identidade:
        return self.__identidade.get()

    def caminho_escudo(self) -> Optional[Path]:
        """O escudo para mostrar, ou None se não houver um que abra.

        O escudo é conferido ao ser escolhido, mas o arquivo pode ter sido trocado por fora
        (edição à mão, cópia de outra pasta). Uma imagem estragada faria o PySimpleGUI mostrar
        uma janela de erro no lugar da janela principal, a cada abertura; assim o app abre sem
        o escudo e o motivo vai para o log.
        """
        escudo = self.identidade().escudo
        if escudo not in ARQUIVOS_DE_ESCUDO:  # nunca um caminho fora da pasta de dados
            return None
        caminho = self.__pasta / escudo
        if not caminho.is_file():
            return None
        try:
            conferir_imagem(caminho)
        except (OSError, ValueError) as erro:
            log.warning('Escudo %s não abre: %s', caminho, erro)
            return None
        return caminho

    def salvar_identidade(self, nome, cor_principal, cor_destaque, escudo: Optional[str] = MANTER_ESCUDO) -> Identidade:
        """`escudo`: MANTER_ESCUDO, REMOVER_ESCUDO ou o caminho de uma imagem PNG ou GIF."""
        nome = ' '.join(str(nome).split())
        if not nome:
            raise ErroValidacao('Preencha o nome do clube.', 'nome')
        if len(nome) > TAMANHO_MAXIMO_NOME_CLUBE:
            raise ErroValidacao(f'Use no máximo {TAMANHO_MAXIMO_NOME_CLUBE} letras no nome do clube.', 'nome')
        cores = {}
        for campo, digitada, descricao in (
            ('cor_principal', cor_principal, 'principal'),
            ('cor_destaque', cor_destaque, 'de destaque'),
        ):
            cor = str(digitada).strip()
            if not COR_HEX.fullmatch(cor):
                raise ErroValidacao(f'Cor {descricao} inválida. Use o formato #rrggbb.', campo)
            cores[campo] = cor.lower()

        atual = self.identidade()
        arquivo_escudo = atual.escudo
        imagem: Optional[bytes] = None
        if escudo is not MANTER_ESCUDO:
            if escudo == REMOVER_ESCUDO:
                arquivo_escudo = ''
            else:
                arquivo_escudo, imagem = self.__ler_escudo(escudo)

        identidade = replace(
            atual,
            nome=nome,
            escudo=arquivo_escudo,
            cor_principal=cores['cor_principal'],
            cor_destaque=cores['cor_destaque'],
        )
        if imagem is None:
            self.__identidade.set(identidade)
        else:
            with atualizar_arquivos(self.__pasta, (arquivo_escudo, 'clube.json')) as novos:
                (novos / arquivo_escudo).write_bytes(imagem)
                DAOUnico(novos / 'clube.json', Identidade).set(identidade)
            self.__identidade = DAOUnico(self.__pasta / 'clube.json', Identidade)
        if atual.escudo in ARQUIVOS_DE_ESCUDO and atual.escudo != arquivo_escudo:
            try:
                (self.__pasta / atual.escudo).unlink(missing_ok=True)
            except OSError:
                log.warning('Não foi possível remover o escudo anterior', exc_info=True)
        return identidade

    def __ler_escudo(self, caminho) -> tuple[str, bytes]:
        """Devolve o nome final e o conteúdo conferido para gravar."""
        origem = Path(caminho)
        if not origem.is_file():
            raise ErroValidacao('Arquivo do escudo não encontrado.', 'escudo')
        if origem.stat().st_size > TAMANHO_MAXIMO_ESCUDO:
            raise ErroValidacao('O escudo pode ter no máximo 2 MB.', 'escudo')
        try:
            dados, extensao, _ = ler_imagem_conferida(origem)
        except ValueError:
            raise ErroValidacao('O escudo precisa ser uma imagem PNG ou GIF que abra sem erro.', 'escudo') from None
        return f'escudo{extensao}', dados

    # ---------------------------------------------------------------- elenco

    def elencos(self) -> tuple[Elenco, ...]:
        return (PRINCIPAL, *self.identidade().elencos)

    def elenco_ativo(self) -> Elenco:
        return self.__elenco_ativo

    def criar_elenco(self, nome: str) -> Elenco:
        """Salva um elenco vazio no clube e passa a usá-lo nesta sessão."""
        try:
            nome = validar_nome(nome)
        except ValueError as erro:
            raise ErroValidacao(str(erro), 'nome') from erro
        chave = nome_comparavel(nome)
        if any(nome_comparavel(e.nome) == chave for e in self.elencos()):
            raise ErroValidacao('Já existe um elenco com esse nome.', 'nome')
        elenco = Elenco(novo_id(), nome)
        atual = self.identidade()
        self.__identidade.set(replace(atual, elencos=(*atual.elencos, elenco)))
        self.selecionar_elenco(elenco.nome)
        return elenco

    def selecionar_elenco(self, nome: str) -> None:
        for elenco in self.elencos():
            if elenco.nome == nome:
                self.__elenco_ativo = elenco
                self.__estatisticas.clear()
                return
        raise ErroValidacao('Elenco não encontrado.')

    def excluir_elenco(self, elenco_id: str) -> None:
        """Exclui um elenco adicional e seus registros em uma única transação."""
        if elenco_id == PRINCIPAL.id:
            raise ErroValidacao('O elenco Principal não pode ser excluído.')
        atual = self.identidade()
        elencos = tuple(elenco for elenco in atual.elencos if elenco.id != elenco_id)
        if len(elencos) == len(atual.elencos):
            raise ErroValidacao('Elenco não encontrado.')

        jogadores = list(self.__jogadores.get_all())
        partidas = list(self.__partidas.get_all())
        jogadores_restantes = [jogador for jogador in jogadores if jogador.elenco_id != elenco_id]
        partidas_restantes = [partida for partida in partidas if partida.elenco_id != elenco_id]
        excluir_jogadores = len(jogadores_restantes) < len(jogadores)
        excluir_partidas = len(partidas_restantes) < len(partidas)
        arquivos = ['clube.json']
        if excluir_jogadores:
            arquivos.append('jogadores.json')
        if excluir_partidas:
            arquivos.append('partidas.json')

        with atualizar_arquivos(self.__pasta, arquivos) as novos:
            DAOUnico(novos / 'clube.json', Identidade).set(replace(atual, elencos=elencos))
            if excluir_jogadores:
                DAO(novos / 'jogadores.json', Jogador, chave='id').add(*jogadores_restantes)
            if excluir_partidas:
                DAO(novos / 'partidas.json', Partida, chave='id').add(*partidas_restantes)
        self.__recarregar()

    def __jogadores_do_elenco(self) -> List[Jogador]:
        return [j for j in self.__jogadores.get_all() if j.elenco_id == self.__elenco_ativo.id]

    def jogadores(self) -> List[Jogador]:
        """Elenco ordenado por posição (goleiros primeiro) e depois por número."""
        return sorted(
            self.__jogadores_do_elenco(),
            key=lambda j: (POSICOES.index(j.posicao), j.numero),
        )

    def jogador(self, jogador_id: str) -> Optional[Jogador]:
        jogador = self.__jogadores.get(jogador_id)
        return jogador if jogador is not None and jogador.elenco_id == self.__elenco_ativo.id else None

    def cadastrar_jogador(self, nome, numero, nascimento, posicao) -> Jogador:
        """`nascimento` no formato dd/mm/aaaa."""
        jogador = self.__validar_jogador(nome, numero, nascimento, posicao, id_atual=None)
        self.__jogadores.add(jogador)
        return jogador

    def alterar_jogador(self, jogador_id, nome, numero, nascimento, posicao) -> Jogador:
        antigo = self.jogador(jogador_id)
        if antigo is None:
            raise ErroValidacao('Jogador não encontrado.')
        jogador = replace(self.__validar_jogador(nome, numero, nascimento, posicao, id_atual=jogador_id), id=jogador_id)
        # O histórico mostra o nome atual, mas o número que ele usava em cada partida.
        alteradas = []
        for partida in self.__partidas_da(None):
            presente = partida.presente(jogador_id)
            if presente is not None and presente.nome != jogador.nome:
                presentes = [
                    replace(p, nome=jogador.nome) if p.jogador_id == jogador_id else p for p in partida.presentes
                ]
                alteradas.append(replace(partida, presentes=presentes))
        if alteradas:
            with atualizar_arquivos(self.__pasta, backup.COLECOES) as novos:
                for nome in backup.COLECOES:
                    shutil.copyfile(self.__pasta / nome, novos / nome)
                jogadores = DAO(novos / 'jogadores.json', Jogador, chave='id')
                partidas = DAO(novos / 'partidas.json', Partida, chave='id')
                jogadores.add(jogador)
                partidas.add(*alteradas)
            self.__recarregar()
        else:
            self.__jogadores.add(jogador)
        return jogador

    def numeros_livres(self, jogador_id: Optional[str] = None) -> List[str]:
        """Camisas de 01 a 99 que ninguém usa. A do próprio jogador (na edição) conta como livre."""
        em_uso = {j.numero for j in self.__jogadores_do_elenco() if j.id != jogador_id}
        return [numero for numero in (f'{n:02d}' for n in range(1, 100)) if numero not in em_uso]

    def excluir_jogador(self, jogador_id: str) -> None:
        """Remove o jogador do elenco. O histórico das partidas continua com o nome dele."""
        if self.jogador(jogador_id) is not None:
            self.__jogadores.remove(jogador_id)

    def __validar_jogador(self, nome, numero, nascimento, posicao, id_atual) -> Jogador:
        nome = normalizar_nome(nome)
        if not nome:
            raise ErroValidacao('Preencha o nome.', 'nome')
        outros = [j for j in self.__jogadores_do_elenco() if j.id != id_atual]
        if any(j.nome.lower() == nome.lower() for j in outros):
            raise ErroValidacao('Já existe um jogador com esse nome.', 'nome')

        valor = _numero_limitado(numero, 99)
        if not valor:
            raise ErroValidacao('Número inválido. Use de 01 a 99.', 'numero')
        numero = f'{valor:02d}'  # '7' vira '07'
        if any(j.numero == numero for j in outros):
            raise ErroValidacao('Número já está em uso.', 'numero')

        nascimento = self.__validar_nascimento(nascimento)

        if posicao not in POSICOES:
            raise ErroValidacao('Posição inválida.', 'posicao')
        return Jogador(nome, numero, nascimento, posicao, elenco_id=self.__elenco_ativo.id)

    @staticmethod
    def __validar_nascimento(texto) -> date:
        try:
            nascimento = datetime.strptime(str(texto).strip(), FORMATO_DATA).date()
        except ValueError:
            raise ErroValidacao('Data de nascimento inválida. Use dd/mm/aaaa.', 'nascimento') from None
        hoje = date.today()
        if nascimento > hoje:
            raise ErroValidacao('A data de nascimento está no futuro.', 'nascimento')
        if nascimento.year < ANO_MINIMO:
            raise ErroValidacao(f'O ano de nascimento deve ser {ANO_MINIMO} ou depois.', 'nascimento')
        return nascimento

    # ---------------------------------------------------------- estatísticas

    def temporadas(self) -> List[int]:
        """Anos com pelo menos uma partida, do mais recente para o mais antigo."""
        return sorted({p.data.year for p in self.__partidas_da(None) if p.data}, reverse=True)

    def __partidas_da(self, temporada: Optional[int]) -> List[Partida]:
        """Todas as partidas, ou só as do ano `temporada`."""
        partidas = [p for p in self.__partidas.get_all() if p.elenco_id == self.__elenco_ativo.id]
        if temporada is None:
            return partidas
        return [p for p in partidas if p.data and p.data.year == temporada]

    def estatisticas_do_elenco(self, temporada: Optional[int] = None) -> Dict[str, Estatisticas]:
        """Totais de cada jogador (por id), incluindo quem já saiu do elenco.

        Soma as partidas em uma passada só e guarda o resultado até a próxima mudança numa partida,
        porque a janela principal pede as mesmas contas várias vezes a cada atualização.
        """
        if temporada not in self.__estatisticas:
            totais: Dict[str, Dict[str, int]] = {}
            for partida in self.__partidas_da(temporada):
                for presente in partida.presentes:
                    soma = totais.setdefault(presente.jogador_id, dict.fromkeys(('partidas', *CHAVES), 0))
                    soma['partidas'] += 1
                    for chave in CHAVES:
                        soma[chave] += getattr(presente, chave)
            self.__estatisticas[temporada] = {jogador_id: Estatisticas(**soma) for jogador_id, soma in totais.items()}
        return dict(self.__estatisticas[temporada])

    def estatisticas(self, jogador_id: str, temporada: Optional[int] = None) -> Estatisticas:
        return self.estatisticas_do_elenco(temporada).get(jogador_id, Estatisticas())

    def ranking(self, chave: str, temporada: Optional[int] = None) -> List[Tuple[int, Colocado]]:
        """Jogadores do maior para o menor valor de uma estatística ('gols', 'cartoes_amarelos'...).

        Quem saiu do elenco continua no ranking se tiver pelo menos um, para a artilharia de uma
        temporada passada somar os gols do time.
        """
        estatistica(chave)  # erro se a chave não existir
        totais = self.estatisticas_do_elenco(temporada)
        elenco = self.__jogadores_do_elenco()
        linhas: List[Tuple[int, Colocado]] = [(getattr(totais.get(j.id, Estatisticas()), chave), j) for j in elenco]
        for excluido in self.__excluidos(temporada, {j.id for j in elenco}):
            valor = getattr(totais[excluido.id], chave)
            if valor > 0:
                linhas.append((valor, excluido))
        return sorted(linhas, key=lambda linha: (-linha[0], linha[1].nome))

    def __excluidos(self, temporada: Optional[int], no_elenco: set) -> List[JogadorExcluido]:
        """Quem tem Presentes na temporada mas não está mais no elenco, com o nome e número da partida mais recente."""
        excluidos: Dict[str, JogadorExcluido] = {}
        for partida in sorted(self.__partidas_da(temporada), key=lambda p: p.data or date.min):
            for p in partida.presentes:
                if p.jogador_id not in no_elenco:
                    excluidos[p.jogador_id] = JogadorExcluido(p.jogador_id, p.nome + SUFIXO_EXCLUIDO, p.numero)
        return list(excluidos.values())

    def jogador_excluido(self, jogador_id: str) -> Optional[JogadorExcluido]:
        """O nome e o número de quem saiu do elenco, tirados das partidas; None se nunca jogou."""
        if self.jogador(jogador_id) is not None:
            return None
        return next((j for j in self.__excluidos(None, set()) if j.id == jogador_id), None)

    def campanha(self, temporada: Optional[int] = None) -> Campanha:
        return _campanha_de(self.__partidas_da(temporada))

    def retrospecto(self, temporada: Optional[int] = None) -> List[Tuple[str, Campanha]]:
        """A campanha contra cada adversário, de quem mais enfrentamos para quem menos."""
        por_adversario: Dict[str, List[Partida]] = {}
        # 'Grêmio' e 'Gremio' são o mesmo time; o nome mostrado é o da partida mais recente.
        for partida in sorted(self.__partidas_da(temporada), key=lambda p: p.data or date.min, reverse=True):
            por_adversario.setdefault(sem_acentos(partida.adversario), []).append(partida)
        linhas = [(partidas[0].adversario, _campanha_de(partidas)) for partidas in por_adversario.values()]
        return sorted(linhas, key=lambda linha: (-linha[1].partidas, linha[0]))

    # -------------------------------------------------------------- partidas

    def partidas(
        self,
        jogador_id: Optional[str] = None,
        com_estatistica: Optional[str] = None,
        temporada: Optional[int] = None,
    ) -> List[Partida]:
        """Partidas em ordem de data.

        `jogador_id` filtra as partidas em que ele esteve presente; `com_estatistica`
        (ex.: 'gols') deixa só as partidas em que ele teve aquela estatística;
        `temporada` (um ano) deixa só as partidas daquele ano.
        """
        partidas = self.__partidas_da(temporada)
        if jogador_id is not None:
            if com_estatistica is not None:
                estatistica(com_estatistica)  # erro se a chave não existir
            partidas = [
                p
                for p in partidas
                if (presente := p.presente(jogador_id))
                and (com_estatistica is None or getattr(presente, com_estatistica) > 0)
            ]
        return copy.deepcopy(sorted(partidas, key=lambda p: p.data or date.min))

    def partida(self, id_partida: str) -> Optional[Partida]:
        """Uma cópia: mudar o que voltar daqui não altera a partida salva (use `rascunho_de` e `salvar_partida`)."""
        partida = self.__partidas.get(id_partida)
        if partida is not None and partida.elenco_id == self.__elenco_ativo.id:
            return copy.deepcopy(partida)
        return None

    def nova_partida(self) -> Partida:
        """Rascunho em branco. Só é gravado em `salvar_partida`."""
        return Partida(data=None, adversario='', gols_adversario=0, local=CASA, elenco_id=self.__elenco_ativo.id)

    def rascunho_de(self, id_partida: str) -> Partida:
        """Cópia editável de uma partida salva. Só é gravada em `salvar_partida`."""
        partida = self.partida(id_partida)
        if partida is None:
            raise ErroValidacao('Partida não encontrada.')
        return partida

    def __conferir_elenco_da_partida(self, partida: Partida) -> None:
        if partida.elenco_id != self.__elenco_ativo.id:
            raise ErroValidacao('Esta partida pertence a outro elenco.')

    def adicionar_presente(self, partida: Partida, jogador_id: str, **quantidades) -> None:
        """Põe o jogador na lista de presentes, com gols e cartões (ex.: gols=2, cartoes_amarelos=1)."""
        self.__conferir_elenco_da_partida(partida)
        desconhecidas = set(quantidades) - set(CHAVES)
        if desconhecidas:
            raise ValueError(f'Estatística desconhecida: {", ".join(sorted(desconhecidas))}')
        jogador = self.jogador(jogador_id)
        if jogador is None:
            raise ErroValidacao('Jogador não encontrado.')
        valores = {}
        for item in ESTATISTICAS:
            valor = _numero_limitado(quantidades.get(item.chave, 0), item.maximo)
            if valor is None:
                raise ErroValidacao(f'Quantidade de {item.nome} inválida (de 0 a {item.maximo}).')
            valores[item.chave] = valor
        if valores[CARTOES_AMARELOS.chave] == CARTOES_AMARELOS.maximo:  # o segundo amarelo expulsa
            valores[CARTOES_VERMELHOS.chave] = CARTOES_VERMELHOS.maximo
        partida.adicionar_presente(Presente(jogador.id, jogador.numero, jogador.nome, **valores))

    @staticmethod
    def retirar_presente(partida: Partida, jogador_id: str) -> None:
        partida.retirar_presente(jogador_id)

    @staticmethod
    def previa_da_partida(
        partida: Partida, *, adversario: str, gols_adversario: str, local: str, gols_contra_do_adversario: str = '0'
    ) -> Partida:
        """Cópia do rascunho com o que já foi digitado, para mostrar o placar antes de salvar.

        Cada campo fora do intervalo conta como zero durante a edição.
        """
        previa = copy.deepcopy(partida)
        previa.adversario = normalizar_nome(adversario, manter_siglas=True) or 'Adversário'
        previa.gols_adversario = _numero_limitado(gols_adversario, MAXIMO_GOLS) or 0
        previa.gols_contra_do_adversario = _numero_limitado(gols_contra_do_adversario, MAXIMO_GOLS) or 0
        previa.local = local
        return previa

    def salvar_partida(
        self,
        partida: Partida,
        *,
        data: str,
        adversario: str,
        gols_adversario: str,
        local: str,
        gols_contra_do_adversario: str = '0',
    ) -> Partida:
        self.__conferir_elenco_da_partida(partida)
        try:
            data_partida = datetime.strptime(str(data).strip(), FORMATO_DATA).date()
        except ValueError:
            raise ErroValidacao('Escolha uma data válida.', 'data') from None
        if data_partida > date.today():
            raise ErroValidacao('A data da partida está no futuro.', 'data')
        if data_partida.year < ANO_MINIMO:
            raise ErroValidacao(f'O ano da partida deve ser {ANO_MINIMO} ou depois.', 'data')

        adversario = normalizar_nome(adversario, manter_siglas=True)
        if not adversario:
            raise ErroValidacao('Preencha o nome do adversário.', 'adversario')

        placar_adversario = _numero_limitado(gols_adversario, MAXIMO_GOLS)
        if placar_adversario is None:
            raise ErroValidacao(f'Digite um número de 0 a {MAXIMO_GOLS} no placar do adversário.', 'gols_adversario')

        if local not in LOCAIS:
            raise ErroValidacao('Escolha se a partida foi em casa ou fora.', 'local')

        gols_contra = _numero_limitado(str(gols_contra_do_adversario).strip() or '0', MAXIMO_GOLS)
        if gols_contra is None:
            raise ErroValidacao(
                f'Digite um número de 0 a {MAXIMO_GOLS} nos gols contra do adversário.', 'gols_contra_do_adversario'
            )

        original = self.__partidas.get(partida.id)
        numeros = {}
        if original is not None:
            self.__conferir_elenco_da_partida(original)
            numeros = {p.jogador_id: p.numero for p in original.presentes}
        presentes = []
        for presente in partida.presentes:
            if presente.jogador_id not in numeros and self.jogador(presente.jogador_id) is None:
                raise ErroValidacao('A lista de presentes contém um jogador que não pertence ao elenco.')
            presentes.append(replace(presente, numero=numeros.get(presente.jogador_id, presente.numero)))
        candidata = replace(
            partida,
            data=data_partida,
            adversario=adversario,
            gols_adversario=placar_adversario,
            local=local,
            gols_contra_do_adversario=gols_contra,
            nome_do_clube=partida.nome_do_clube or self.identidade().nome,
            presentes=presentes,
        )
        try:
            salva = Partida.de_dict(candidata.para_dict())
        except ValueError as erro:
            raise ErroValidacao(f'Partida inválida: {erro}') from erro
        self.__gravar_partidas(salva)
        partida.data = salva.data
        partida.adversario = salva.adversario
        partida.gols_adversario = salva.gols_adversario
        partida.local = salva.local
        partida.gols_contra_do_adversario = salva.gols_contra_do_adversario
        partida.nome_do_clube = salva.nome_do_clube
        partida.presentes = list(salva.presentes)
        return partida

    def excluir_partida(self, id_partida: str) -> None:
        if self.partida(id_partida) is not None:
            self.__partidas.remove(id_partida)
            self.__estatisticas.clear()

    def __gravar_partidas(self, *partidas: Partida) -> None:
        """Toda gravação de partidas passa por aqui, para as estatísticas guardadas não ficarem velhas."""
        self.__partidas.add(*partidas)
        self.__estatisticas.clear()
