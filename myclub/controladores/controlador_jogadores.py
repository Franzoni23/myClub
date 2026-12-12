from typing import Optional

from myclub.apresentacao import linhas_historico
from myclub.clube import SUFIXO_EXCLUIDO, Clube
from myclub.controladores.telas import Confirmar, NovoFormularioJogador, NovoHistorico
from myclub.entidades.estatistica import ESTATISTICAS
from myclub.entidades.partida import FORMATO_DATA
from myclub.erros import ErroValidacao, avisar_erro_ao_gravar
from myclub.limites.dialogos import HistoricoJogador, confirmar
from myclub.limites.formulario_jogador import FormularioJogador


class ControladorJogadores:
    """Cadastro, exclusão e histórico de jogadores. Cada ação devolve a mensagem da barra de status.

    As telas entram pelo construtor para os testes poderem usar telas falsas.
    """

    def __init__(
        self,
        clube: Clube,
        novo_formulario: NovoFormularioJogador = FormularioJogador,
        novo_historico: NovoHistorico = HistoricoJogador,
        confirmar: Confirmar = confirmar,
    ):
        self.__clube = clube
        self.__novo_formulario = novo_formulario
        self.__novo_historico = novo_historico
        self.__confirmar = confirmar

    def formulario(self, jogador_id: Optional[str]) -> str:
        """Cadastro (jogador_id=None) ou edição de um jogador."""
        jogador = self.__clube.jogador(jogador_id) if jogador_id else None
        if jogador:
            campos = {
                'nome': jogador.nome,
                'numero': jogador.numero,
                'nascimento': jogador.nascimento.strftime(FORMATO_DATA),
                'posicao': jogador.posicao,
            }
        else:
            campos = dict.fromkeys(('nome', 'numero', 'nascimento', 'posicao'), '')
        livres = self.__clube.numeros_livres(jogador_id)
        tela = self.__novo_formulario('Editar jogador' if jogador else 'Novo jogador', campos, livres)
        tela.abrir()
        iniciais = dict(campos)
        try:
            while True:
                evento, lidos = tela.ler()
                if evento == 'cancelar' or lidos is None:
                    mudou = lidos is not None and lidos != iniciais
                    if mudou and not self.__confirmar('Descartar as alterações deste jogador?', 'Descartar'):
                        continue
                    return ''
                if evento != 'salvar':
                    continue
                try:
                    if jogador:
                        salvo = self.__clube.alterar_jogador(jogador.id, **lidos)
                    else:
                        salvo = self.__clube.cadastrar_jogador(**lidos)
                except ErroValidacao as erro:
                    tela.mostrar_erro(erro.mensagem, erro.campo)
                    continue
                except OSError as erro:  # disco cheio, arquivo travado: o que foi digitado continua na tela
                    tela.mostrar_erro(avisar_erro_ao_gravar(erro, 'Falha ao gravar o jogador'), '')
                    continue
                return f'{salvo.nome} salvo.'
        finally:
            tela.fechar()

    def excluir(self, jogador_id: str) -> str:
        jogador = self.__clube.jogador(jogador_id)
        if jogador is None:
            return 'Jogador não encontrado.'
        if not self.__confirmar(f'Excluir {jogador.nome} do elenco?\nAs partidas dele continuam no histórico.'):
            return ''
        self.__clube.excluir_jogador(jogador_id)
        return f'{jogador.nome} excluído.'

    def historico(self, jogador_id: str, filtro: Optional[str] = None, temporada: Optional[int] = None) -> str:
        """Partidas do jogador na `temporada` escolhida na janela principal (None: todas).

        Funciona também para quem saiu do elenco, a partir de um ranking: o nome vem das partidas.
        """
        jogador = self.__clube.jogador(jogador_id)
        if jogador is not None:
            nome, descricao = jogador.nome, [f'Camisa {jogador.numero}', jogador.posicao]
        else:
            excluido = self.__clube.jogador_excluido(jogador_id)
            if excluido is None:
                return 'Jogador não encontrado.'
            nome, descricao = excluido.nome.removesuffix(SUFIXO_EXCLUIDO), ['Fora do elenco']
        est = self.__clube.estatisticas(jogador_id, temporada)
        resumo = ' · '.join(
            [
                f'Temporada {temporada}' if temporada else 'Todas as temporadas',
                *descricao,
                f'{est.partidas} partidas',
                *(f'{getattr(est, e.chave)} {e.sigla}' for e in ESTATISTICAS),
            ]
        )
        tela = self.__novo_historico(nome, resumo, filtro_inicial=filtro)
        tela.abrir()
        try:
            while True:
                partidas = self.__clube.partidas(
                    jogador_id=jogador_id, com_estatistica=tela.filtro(), temporada=temporada
                )
                tela.mostrar(linhas_historico(partidas, jogador_id, self.__clube.identidade().nome))
                evento, _ = tela.ler()
                if evento in (None, 'fechar'):
                    return ''
        finally:
            tela.fechar()
