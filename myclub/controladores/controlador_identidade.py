from typing import Optional

from myclub.clube import MANTER_ESCUDO, REMOVER_ESCUDO, Clube
from myclub.controladores.telas import TelaPrincipal
from myclub.entidades.identidade import Identidade
from myclub.erros import ErroValidacao


class ControladorIdentidade:
    """Aba Clube: prévia enquanto o usuário digita, troca ou remoção do escudo e gravação."""

    EVENTOS = (
        'clube_nome',
        'clube_cor_principal',
        'clube_cor_destaque',
        'clube_escudo',
        'remover_escudo',
        'padrao_clube',
        'salvar_clube',
    )

    def __init__(self, clube: Clube, tela: TelaPrincipal):
        self.__clube = clube
        self.__tela = tela
        self.__escudo: Optional[str] = MANTER_ESCUDO

    def tratar(self, evento) -> bool:
        """Trata um evento da aba. Devolve True quando a identidade foi salva e a janela
        precisa ser reaberta com as cores novas."""
        if evento in ('clube_nome', 'clube_cor_principal', 'clube_cor_destaque'):
            self.__tela.erro_clube('')
            self.__tela.atualizar_previa(**self.__tela.identidade_digitada())
        elif evento == 'clube_escudo':
            self.__escudo = self.__tela.escudo_digitado()
        elif evento == 'remover_escudo':
            self.__escudo = REMOVER_ESCUDO
            self.__tela.limpar_escudo()
        elif evento == 'padrao_clube':
            self.__escudo = REMOVER_ESCUDO
            self.__tela.preencher_identidade(Identidade())
        elif evento == 'salvar_clube':
            try:
                self.__clube.salvar_identidade(**self.__tela.identidade_digitada(), escudo=self.__escudo)
            except ErroValidacao as erro:
                self.__tela.erro_clube(erro.mensagem, erro.campo)
                return False
            self.__escudo = MANTER_ESCUDO
            return True
        return False
