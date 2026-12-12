from functools import partial
from typing import Callable, Dict, List, Optional, Tuple

from myclub.apresentacao import (
    COLUNAS_ELENCO,
    COLUNAS_TEXTO_ELENCO,
    TODAS,
    linhas_elenco,
    linhas_partidas,
    linhas_ranking,
    linhas_retrospecto,
    ordenar,
    texto_contagem_elenco,
)
from myclub.clube import Clube
from myclub.controladores.controlador_dados import ControladorDados
from myclub.controladores.controlador_identidade import ControladorIdentidade
from myclub.controladores.controlador_jogadores import ControladorJogadores
from myclub.controladores.controlador_partidas import ControladorPartidas
from myclub.controladores.telas import Confirmar, TelaPrincipal
from myclub.entidades.elenco import PRINCIPAL
from myclub.erros import ErroValidacao, avisar_erro_ao_gravar
from myclub.graficos import artilharia, gols_por_partida
from myclub.limites import tema
from myclub.limites.dialogos import confirmar as confirmar_na_tela
from myclub.limites.janela_principal import RANKINGS, JanelaPrincipal

CLIQUE = '+CLICKED+'


class ControladorPrincipal:
    """Janela principal: mantém as tabelas atualizadas e despacha os eventos.

    As janelas de cadastro e de histórico abrem por cima dela (modais) e, quando
    fecham, as tabelas são recarregadas. A tela e os outros controladores entram
    pelo construtor para os testes poderem usar telas falsas.
    """

    def __init__(
        self,
        clube: Clube,
        tela: Optional[TelaPrincipal] = None,
        jogadores: Optional[ControladorJogadores] = None,
        partidas: Optional[ControladorPartidas] = None,
        aplicar_tema: Callable = tema.aplicar,
        confirmar: Confirmar = confirmar_na_tela,
    ):
        self.__clube = clube
        self.__confirmar = confirmar
        self.__temporada: Optional[int] = None  # None: todas
        self.__mensagem_ao_reabrir = ''
        self.__tela: TelaPrincipal = tela or JanelaPrincipal()
        self.__jogadores = jogadores or ControladorJogadores(clube)
        self.__partidas = partidas or ControladorPartidas(clube)
        self.__aplicar_tema = aplicar_tema
        self.__ordem: Optional[Tuple[int, bool]] = None  # (coluna, crescente) escolhida clicando no título
        self.__ids: Dict[str, List[str]] = {'elenco': [], 'partidas': [], **{f'ranking_{c}': [] for c in RANKINGS}}

    def executar(self):
        aba: Optional[str] = 'aba_elenco'
        while aba:  # salvar a identidade do clube reabre a janela com as cores novas
            identidade = self.__clube.identidade()
            self.__aplicar_tema(identidade, self.__clube.caminho_escudo())
            self.__tela.abrir(identidade, aba)
            self.__atualizar()
            if self.__mensagem_ao_reabrir:
                self.__tela.status(self.__mensagem_ao_reabrir)
            aba, mensagem = self.__laco_de_eventos()
            self.__tela.fechar()
            if aba:
                self.__mensagem_ao_reabrir = mensagem

    def __historico_do_ranking(self, chave, valores):
        """Abre o histórico do jogador escolhido num ranking, já filtrado pela estatística e pela temporada."""
        return self.__com_selecionado(valores, f'ranking_{chave}', partial(self.__historico, filtro=chave))

    def __historico(self, jogador_id, filtro=None):
        return self.__jogadores.historico(jogador_id, filtro=filtro, temporada=self.__temporada)

    def __laco_de_eventos(self):
        """Trata eventos até a janela fechar ou precisar ser reaberta.

        Devolve (aba, mensagem): a aba para reabrir (None para sair) e o aviso da barra de status.
        """
        identidade = ControladorIdentidade(self.__clube, self.__tela)
        dados = ControladorDados(self.__clube, self.__tela, self.__confirmar)
        acoes: Dict[str, Callable[[dict], Optional[str]]] = {
            'novo_jogador': lambda v: self.__jogadores.formulario(None),
            'editar_jogador': lambda v: self.__com_selecionado(v, 'elenco', self.__jogadores.formulario),
            'elenco': lambda v: self.__com_selecionado(v, 'elenco', self.__jogadores.formulario),
            'excluir_jogador': lambda v: self.__com_selecionado(v, 'elenco', self.__jogadores.excluir),
            'historico': lambda v: self.__com_selecionado(v, 'elenco', self.__historico),
            'nova_partida': lambda v: self.__partidas.formulario(None),
            'editar_partida': lambda v: self.__com_selecionado(v, 'partidas', self.__partidas.formulario),
            'partidas': lambda v: self.__com_selecionado(v, 'partidas', self.__partidas.formulario),
            'excluir_partida': lambda v: self.__com_selecionado(v, 'partidas', self.__partidas.excluir),
            **{f'ranking_{chave}': partial(self.__historico_do_ranking, chave) for chave in RANKINGS},
        }
        while True:
            evento, valores = self.__tela.ler()
            if evento is None:
                return None, ''
            try:
                reabrir = self.__tratar(evento, valores or {}, identidade, dados, acoes)
            except OSError as erro:
                # Arquivo aberto no Excel, disco cheio, pendrive removido...: avisa e segue com o app aberto.
                self.__tela.status(avisar_erro_ao_gravar(erro, 'Falha ao gravar'))
                self.__atualizar()
                continue
            if reabrir:
                return reabrir

    def __tratar(self, evento, valores, identidade, dados, acoes) -> Optional[Tuple[str, str]]:
        """Trata um evento. Devolve (aba, mensagem) quando a janela precisa ser reaberta."""
        teclado = isinstance(evento, str) and evento.endswith(tema.EVENTO_ENTER_TABELA)
        if teclado:
            evento = evento.removesuffix(tema.EVENTO_ENTER_TABELA)
        if evento in ControladorIdentidade.EVENTOS:
            if identidade.tratar(evento):
                return 'aba_clube', f'Identidade de {self.__clube.identidade().nome} salva.'
        elif evento in ControladorDados.EVENTOS:
            mensagem, reabrir = dados.tratar(evento, self.__temporada)
            if reabrir:
                return 'aba_clube', mensagem
            self.__tela.status(mensagem)
        elif evento in ('elenco_ativo', 'novo_elenco'):
            self.__mudar_elenco(evento, valores)
        elif evento == 'excluir_elenco':
            self.__excluir_elenco()
        elif evento == 'temporada':
            escolhida = valores['temporada']
            self.__temporada = None if escolhida in ('', TODAS) else int(escolhida)
            self.__atualizar()
        elif isinstance(evento, tuple):
            self.__clique_em_tabela(*evento)
        elif evento in ('busca', 'filtro_posicao'):
            self.__mostrar_elenco()
        elif evento in self.__ids and not teclado and not self.__tela.clicou_numa_linha(evento):
            return None
        elif evento in acoes:
            self.__tela.status(acoes[evento](valores) or '')
            self.__atualizar()
        return None

    def __mudar_elenco(self, evento, valores) -> None:
        try:
            if evento == 'novo_elenco':
                nome = self.__tela.pedir_nome_do_elenco()
                if nome is None:
                    return
                self.__clube.criar_elenco(nome)
            else:
                self.__clube.selecionar_elenco(valores['elenco_ativo'])
        except ErroValidacao as erro:
            self.__tela.status(erro.mensagem)
            return
        self.__temporada = None
        self.__atualizar()
        self.__tela.status(f'Elenco ativo: {self.__clube.elenco_ativo().nome}.')

    def __excluir_elenco(self) -> None:
        elenco = self.__clube.elenco_ativo()
        if elenco == PRINCIPAL:
            self.__tela.status('O elenco Principal não pode ser excluído.')
            return
        if not self.__confirmar(
            f'Excluir o elenco “{elenco.nome}”?\nOs jogadores, as partidas e o histórico deste elenco serão excluídos.',
            'Excluir elenco',
        ):
            return
        self.__clube.excluir_elenco(elenco.id)
        self.__temporada = None
        self.__atualizar()
        self.__tela.status(f'Elenco “{elenco.nome}” excluído. Elenco ativo: {PRINCIPAL.nome}.')

    def __com_selecionado(self, valores, tabela, acao):
        selecao = valores[tabela]
        if not selecao or not 0 <= selecao[0] < len(self.__ids[tabela]):
            alvo = 'uma partida' if tabela == 'partidas' else 'um jogador'
            return f'Selecione {alvo} na tabela primeiro.'
        return acao(self.__ids[tabela][selecao[0]])

    def __clique_em_tabela(self, tabela, tipo, celula):
        """Clique no título de uma coluna do elenco: ordena por ela; outro clique inverte."""
        linha, coluna = celula
        if tabela == 'elenco' and tipo == CLIQUE and linha == -1 and coluna is not None and coluna >= 0:
            if self.__ordem and self.__ordem[0] == coluna:
                self.__ordem = (coluna, not self.__ordem[1])
            else:  # texto começa de A a Z; números, do maior para o menor
                self.__ordem = (coluna, COLUNAS_ELENCO[coluna] in COLUNAS_TEXTO_ELENCO)
            self.__mostrar_elenco()

    def __atualizar(self):
        self.__tela.mostrar_elencos(
            [elenco.nome for elenco in self.__clube.elencos()], self.__clube.elenco_ativo().nome
        )
        temporadas = self.__clube.temporadas()
        if self.__temporada not in temporadas:
            self.__temporada = None
        escolhida = str(self.__temporada) if self.__temporada else TODAS
        self.__tela.mostrar_temporadas([TODAS, *map(str, temporadas)], escolhida)
        self.__mostrar_elenco()
        partidas = self.__clube.partidas(temporada=self.__temporada)
        linhas, self.__ids['partidas'] = linhas_partidas(partidas, self.__clube.identidade().nome)
        self.__tela.mostrar_tabela('partidas', linhas)
        rankings = {chave: self.__clube.ranking(chave, self.__temporada) for chave in RANKINGS}
        for chave, ranking in rankings.items():
            linhas, self.__ids[f'ranking_{chave}'] = linhas_ranking(ranking)
            self.__tela.mostrar_tabela(f'ranking_{chave}', linhas)
        self.__tela.mostrar_campanha(self.__clube.campanha(self.__temporada))
        self.__tela.mostrar_tabela('retrospecto', linhas_retrospecto(self.__clube.retrospecto(self.__temporada)))
        self.__tela.mostrar_graficos(gols_por_partida(partidas), artilharia(rankings['gols']))

    def __mostrar_elenco(self):
        busca, posicao = self.__tela.filtros()
        jogadores = self.__clube.jogadores()
        totais = self.__clube.estatisticas_do_elenco(self.__temporada)
        linhas, ids = linhas_elenco(jogadores, totais, busca=busca, posicao=posicao)
        self.__tela.mostrar_contagem_elenco(texto_contagem_elenco(len(ids), len(jogadores)))
        if self.__ordem:
            linhas, ids = ordenar(linhas, ids, *self.__ordem)
            self.__tela.indicar_ordem(*self.__ordem)
        self.__ids['elenco'] = ids
        self.__tela.mostrar_tabela('elenco', linhas)
