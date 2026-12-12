import json
import os
import shutil
import stat
import tempfile
from contextlib import contextmanager
from hashlib import file_digest
from pathlib import Path
from typing import Any, Dict, Generic, Iterable, Iterator, Optional, Protocol, Type, TypeVar

from myclub.erros import ErroDados, ErroValidacao


class Gravavel(Protocol):
    """O que uma classe precisa ter para ser guardada pelo DAO."""

    def para_dict(self) -> dict: ...

    @classmethod
    def de_dict(cls, dados: dict) -> Any: ...


T = TypeVar('T', bound=Gravavel)

# Versão do formato dos arquivos. Arquivos sem versão são da primeira gravação em
# JSON (uma lista ou um objeto soltos) e continuam sendo lidos.
VERSAO = 1
AUSENTE = object()
PASTA_RECUPERACAO = '.myclub-recuperacao'
EstadoArquivo = str | bool | None


def validar_destino(arquivo, extensao: str) -> Path:
    caminho = Path(arquivo)
    if caminho.suffix.lower() != extensao:
        raise ErroValidacao(f'Escolha um nome de arquivo com a extensão {extensao}.')
    return caminho


def _sincronizar(arquivo: Path) -> None:
    with arquivo.open('rb+') as f:
        os.fsync(f.fileno())


def _objeto_sem_campos_repetidos(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    objeto: dict[str, Any] = {}
    for campo, valor in pares:
        campo.encode('utf-8')
        if campo in objeto:
            raise ValueError(f'campo JSON repetido: {campo!r}')
        objeto[campo] = valor
    return objeto


def _ler_json(arquivo: Path) -> Any:
    with arquivo.open(encoding='utf-8') as f:
        return json.load(f, object_pairs_hook=_objeto_sem_campos_repetidos)


def _ler(arquivo: Path):
    """Conteúdo do arquivo sem o envelope de versão, separado de um arquivo ausente."""
    try:
        dados = _ler_json(arquivo)
    except FileNotFoundError:
        return AUSENTE
    except (ValueError, RecursionError) as erro:
        raise ErroDados(f'Não foi possível ler {arquivo}: {erro}') from erro
    if isinstance(dados, dict) and 'versao' in dados:
        versao = dados['versao']
        if type(versao) is not int or versao < 1:
            raise ErroDados(f'{arquivo} tem uma versão inválida.')
        if versao > VERSAO:
            raise ErroDados(f'{arquivo} foi gravado por uma versão mais nova do myClub.')
        return dados['conteudo']
    return dados


@contextmanager
def arquivo_atomico(destino: Path) -> Iterator[Path]:
    """Dá um arquivo temporário para escrever e, no fim, troca `destino` por ele de uma vez.

    Assim o arquivo nunca fica pela metade. O `fsync` garante que o conteúdo chegou ao disco
    antes da troca: sem ele, uma queda de energia logo depois pode deixar o arquivo vazio em
    alguns sistemas. Se algo falhar, o temporário é apagado e `destino` fica como estava.
    """
    assegurar_sem_recuperacao(destino.parent)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent) as pasta:
        temporario = Path(pasta) / destino.name
        yield temporario
        _sincronizar(temporario)
        temporario.replace(destino)


def _erro_de_recuperacao(pasta: Path) -> ErroDados:
    return ErroDados(
        f'A gravação está suspensa. Feche os programas que usam os dados e abra o myClub novamente. '
        f'Os arquivos de recuperação estão em {pasta}.'
    )


def assegurar_sem_recuperacao(destino: Path) -> None:
    pendente = destino / PASTA_RECUPERACAO
    try:
        pendente.lstat()
    except FileNotFoundError:
        return
    raise _erro_de_recuperacao(pendente)


def _resumo(arquivo: Path) -> str:
    with arquivo.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def _tem_copia(estado: EstadoArquivo) -> bool:
    return estado is not None and estado is not False


def _conferir_copia(arquivo: Path, estado: EstadoArquivo) -> None:
    if not stat.S_ISREG(arquivo.lstat().st_mode):
        raise ValueError(f'Cópia de recuperação inválida: {arquivo.name}')
    if isinstance(estado, str):
        if _resumo(arquivo) != estado:
            raise ValueError(f'Cópia de recuperação alterada: {arquivo.name}')
    elif arquivo.suffix == '.json':
        _ler(arquivo)  # manifestos anteriores guardavam somente a existência do arquivo


def _repor_arquivos(destino: Path, pendente: Path, entradas: Iterable[tuple[str, EstadoArquivo]]) -> None:
    entradas = tuple(entradas)
    anteriores = pendente / 'anteriores'
    for nome, estado in entradas:
        if _tem_copia(estado):
            _conferir_copia(anteriores / nome, estado)
    reposicao = pendente / 'reposicao'
    reposicao.mkdir(exist_ok=True)
    for nome, estado in entradas:
        anterior = anteriores / nome
        alvo = destino / nome
        if _tem_copia(estado):
            copia = reposicao / nome
            shutil.copy2(anterior, copia)
            _sincronizar(copia)
            os.replace(copia, alvo)
        else:
            alvo.unlink(missing_ok=True)


def recuperar_arquivos(destino: Path, permitidos: Iterable[str]) -> None:
    """Repõe a versão anterior de uma gravação interrompida, antes de carregar os dados."""
    pendente = destino / PASTA_RECUPERACAO
    if not pendente.exists():
        return
    try:
        manifesto = _ler_json(pendente / 'manifesto.json')
        anteriores = tuple((pendente / 'anteriores').iterdir())
        if (
            not isinstance(manifesto, dict)
            or not manifesto
            or not set(manifesto).issubset(permitidos)
            or not all(estado is None or isinstance(estado, (bool, str)) for estado in manifesto.values())
            or {arquivo.name for arquivo in anteriores}
            != {nome for nome, estado in manifesto.items() if _tem_copia(estado)}
        ):
            raise ValueError('manifesto de recuperação inválido')
        with tempfile.TemporaryDirectory(dir=destino) as temporaria:
            _repor_arquivos(destino, pendente, reversed(tuple(manifesto.items())))
            pendente.rename(Path(temporaria) / 'concluida')
    except (OSError, ValueError, KeyError, RecursionError, ErroDados) as erro:
        raise _erro_de_recuperacao(pendente) from erro


@contextmanager
def atualizar_arquivos(destino: Path, nomes: Iterable[str]) -> Iterator[Path]:
    """Prepara as trocas e mantém os arquivos anteriores até confirmar a gravação."""
    assegurar_sem_recuperacao(destino)
    destino.mkdir(parents=True, exist_ok=True)
    pendente = destino / PASTA_RECUPERACAO
    with tempfile.TemporaryDirectory(dir=destino) as pasta:
        transacao = Path(pasta) / 'transacao'
        novos = transacao / 'novos'
        anteriores = transacao / 'anteriores'
        novos.mkdir(parents=True)
        anteriores.mkdir()
        yield novos
        manifesto: dict[str, EstadoArquivo] = {}
        for nome in nomes:
            novo = novos / nome
            if novo.is_file():
                _sincronizar(novo)
            alvo = destino / nome
            manifesto[nome] = None
            if alvo.exists():
                anterior = anteriores / nome
                shutil.copy2(alvo, anterior)
                _sincronizar(anterior)
                manifesto[nome] = _resumo(anterior)
        with arquivo_atomico(transacao / 'manifesto.json') as arquivo:
            arquivo.write_text(json.dumps(manifesto), encoding='utf-8')
        transacao.rename(pendente)
        concluida = Path(pasta) / 'concluida'
        aplicados: list[tuple[str, EstadoArquivo]] = []
        try:
            for nome, estado in manifesto.items():
                novo = pendente / 'novos' / nome
                alvo = destino / nome
                if novo.is_file():
                    novo.replace(alvo)
                else:
                    alvo.unlink(missing_ok=True)
                aplicados.append((nome, estado))
            pendente.rename(concluida)
        except OSError:
            try:
                _repor_arquivos(destino, pendente, reversed(aplicados))
                pendente.rename(concluida)
            except (OSError, ValueError, KeyError, ErroDados) as erro:
                raise _erro_de_recuperacao(pendente) from erro
            raise


def _gravar(arquivo: Path, dados) -> None:
    with arquivo_atomico(arquivo) as temporario, temporario.open('w', encoding='utf-8') as f:
        json.dump({'versao': VERSAO, 'conteudo': dados}, f, ensure_ascii=False, indent=2)


class DAO(Generic[T]):
    """Guarda objetos em um arquivo JSON, indexados pelo atributo `chave`.

    A classe guardada precisa ter `para_dict()` e `de_dict()`. Toda alteração é
    gravada no disco na hora, então nada se perde se o programa for fechado. Se a
    gravação falhar (`OSError`), a memória continua igual ao arquivo.
    """

    def __init__(self, arquivo, classe: Type[T], chave: str):
        self.__arquivo = Path(arquivo)
        self.__chave = chave
        self.__cache: Dict[str, T] = {}
        try:
            registros = _ler(self.__arquivo)
            if registros is AUSENTE:
                return
            if not isinstance(registros, list):
                raise ValueError('era esperada uma lista de registros')
            for dados in registros:
                objeto = classe.de_dict(dados)
                identificador = getattr(objeto, chave)
                if identificador in self.__cache:
                    raise ValueError(f'identificador repetido: {identificador}')
                self.__cache[identificador] = objeto
        except (KeyError, TypeError, AttributeError, ValueError) as erro:
            # Não sobrescreve o arquivo: o usuário pode recuperar os dados à mão.
            raise ErroDados(f'Não foi possível ler {self.__arquivo}: {erro}') from erro

    def add(self, *objetos: T) -> None:
        """Grava um ou mais objetos de uma vez."""
        novo = dict(self.__cache)
        for objeto in objetos:
            novo[getattr(objeto, self.__chave)] = objeto
        self.__salvar(novo)

    def get(self, chave: str) -> Optional[T]:
        return self.__cache.get(chave)

    def remove(self, chave: str) -> None:
        if chave in self.__cache:
            novo = dict(self.__cache)
            del novo[chave]
            self.__salvar(novo)

    def get_all(self) -> Iterable[T]:
        return list(self.__cache.values())

    def __salvar(self, novo: Dict[str, T]) -> None:
        """Grava primeiro e só depois troca o que está em memória."""
        _gravar(self.__arquivo, [o.para_dict() for o in novo.values()])
        self.__cache = novo


class DAOUnico(Generic[T]):
    """Guarda um objeto só em um arquivo JSON, como a identidade do clube.

    Funciona como o `DAO`: lê o arquivo uma vez, mantém o objeto em memória e
    grava na hora, do mesmo jeito seguro. Sem arquivo, devolve `classe()`.
    """

    def __init__(self, arquivo, classe: Type[T]):
        self.__arquivo = Path(arquivo)
        self.__objeto: T
        try:
            dados = _ler(self.__arquivo)
            self.__objeto = classe() if dados is AUSENTE else classe.de_dict(dados)
        except (KeyError, TypeError, AttributeError, ValueError) as erro:
            raise ErroDados(f'Não foi possível ler {self.__arquivo}: {erro}') from erro

    def get(self) -> T:
        return self.__objeto

    def set(self, objeto: T) -> None:
        _gravar(self.__arquivo, objeto.para_dict())
        self.__objeto = objeto
