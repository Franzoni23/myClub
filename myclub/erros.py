from myclub.registro import log


class ErroValidacao(ValueError):
    """Dado inválido digitado pelo usuário.

    `campo` indica qual campo do formulário deve ser limpo, quando houver um.
    """

    def __init__(self, mensagem: str, campo: str = ''):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.campo = campo


class ErroDados(RuntimeError):
    """Arquivo de dados ilegível (corrompido ou editado à mão)."""


def avisar_erro_ao_gravar(erro: OSError, contexto: str) -> str:
    """Registra a falha no log e devolve o texto para mostrar na tela."""
    log.warning(contexto, exc_info=erro)
    return mensagem_de_erro_ao_gravar(erro)


def mensagem_de_erro_ao_gravar(erro: OSError) -> str:
    """Texto curto para o usuário quando o disco recusa uma gravação."""
    arquivo = f' {erro.filename}' if erro.filename else ''
    motivo = erro.strerror or str(erro)
    if isinstance(erro, PermissionError):
        dica = ' Feche o arquivo se ele estiver aberto em outro programa (Excel, leitor de PDF) e tente de novo.'
    else:
        dica = ''
    return f'Não foi possível gravar{arquivo}: {motivo}.{dica}'
