"""Telas falsas para testar os controladores sem abrir janelas.

Uma `TelaFalsa` devolve, a cada `ler()`, o próximo evento de um roteiro e anota
tudo o que o controlador mandou mostrar. Métodos que precisam devolver algo
(como `filtros()`) recebem a resposta em `respostas`: um valor fixo ou uma
função chamada com os mesmos argumentos.
"""


class TelaFalsa:
    def __init__(self, roteiro=(), respostas=None, fim=(None, None)):
        self.roteiro = list(roteiro)
        self.respostas = respostas or {}
        self.fim = fim
        self.chamadas = []

    def ler(self):
        return self.roteiro.pop(0) if self.roteiro else self.fim

    def __getattr__(self, nome):
        def metodo(*args, **kwargs):
            self.chamadas.append((nome, args, kwargs))
            resposta = self.respostas.get(nome)
            return resposta(*args, **kwargs) if callable(resposta) else resposta

        return metodo

    def mostrado(self, nome):
        """Argumentos de cada chamada a `nome`, na ordem."""
        return [args for chamado, args, _ in self.chamadas if chamado == nome]


class FabricaDeTelas:
    """Faz o papel da classe da tela: cada chamada cria (e guarda) uma TelaFalsa."""

    def __init__(self, *roteiros, respostas=None, fim=(None, None)):
        self.roteiros = list(roteiros)
        self.respostas = respostas or {}
        self.fim = fim
        self.criadas = []  # (argumentos posicionais do construtor, tela)

    def __call__(self, *args, **kwargs):
        tela = TelaFalsa(self.roteiros.pop(0) if self.roteiros else (), self.respostas, self.fim)
        tela.criada_com = kwargs
        self.criadas.append((args, tela))
        return tela

    @property
    def tela(self):
        return self.criadas[-1][1]
