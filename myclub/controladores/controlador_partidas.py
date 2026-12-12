from typing import Optional

from myclub.apresentacao import linhas_disponiveis, linhas_presentes, placar
from myclub.clube import Clube
from myclub.controladores.telas import Confirmar, NovoFormularioPartida
from myclub.entidades.estatistica import ESTATISTICAS
from myclub.entidades.partida import FORMATO_DATA
from myclub.erros import ErroValidacao, avisar_erro_ao_gravar
from myclub.limites.dialogos import confirmar
from myclub.limites.formulario_partida import FormularioPartida

EVENTOS_ADICIONAR = ('adiciona', 'disponiveis')
EVENTOS_RETIRAR = ('retira', 'presentes')


class ControladorPartidas:
    """Cadastro, edição e exclusão de partidas. Cada ação devolve a mensagem da barra de status.

    As telas entram pelo construtor para os testes poderem usar telas falsas.
    """

    def __init__(
        self, clube: Clube, nova_tela: NovoFormularioPartida = FormularioPartida, confirmar: Confirmar = confirmar
    ):
        self.__clube = clube
        self.__nova_tela = nova_tela
        self.__confirmar = confirmar

    def formulario(self, id_partida: Optional[str]) -> str:
        """Cadastro (id_partida=None) ou edição de uma partida.

        As mudanças ficam num rascunho e só são gravadas ao clicar em Salvar.
        """
        nova = id_partida is None
        rascunho = self.__clube.nova_partida() if id_partida is None else self.__clube.rascunho_de(id_partida)
        campos = _campos_iniciais(rascunho, nova)
        jogadores = self.__clube.jogadores()
        tela = self.__nova_tela('Nova partida' if nova else 'Editar partida', campos)
        tela.abrir()
        iniciais = dict(campos)
        presentes_iniciais = [p.para_dict() for p in rascunho.presentes]
        try:
            ids_livres = self.__mostrar(tela, jogadores, rascunho, campos)
            while True:
                evento, valores = tela.ler()
                if valores is None:  # a janela já foi fechada: não há o que confirmar
                    return ''
                campos = tela.campos(valores)
                if evento == 'cancelar':
                    mudou = campos != iniciais or [p.para_dict() for p in rascunho.presentes] != presentes_iniciais
                    if mudou and not self.__confirmar('Descartar as alterações desta partida?', 'Descartar'):
                        continue
                    return ''
                try:
                    if evento in EVENTOS_ADICIONAR:
                        self.__adicionar(rascunho, ids_livres, valores)
                    elif evento in EVENTOS_RETIRAR:
                        self.__retirar(rascunho, valores)
                    elif evento == 'salvar':
                        self.__clube.salvar_partida(rascunho, **campos)
                        return f'Partida contra {rascunho.adversario} salva.'
                except ErroValidacao as erro:
                    tela.mostrar_erro(erro.mensagem, erro.campo)
                    continue
                except OSError as erro:  # disco cheio, arquivo travado: o rascunho continua na tela
                    tela.mostrar_erro(avisar_erro_ao_gravar(erro, 'Falha ao gravar a partida'))
                    continue
                tela.mostrar_erro('')
                if evento in EVENTOS_ADICIONAR + EVENTOS_RETIRAR:
                    ids_livres = self.__mostrar(tela, jogadores, rascunho, campos)
                else:
                    tela.mostrar_placar(self.__placar(rascunho, campos))
        finally:
            tela.fechar()

    def __adicionar(self, rascunho, ids_livres, valores):
        if not valores['disponiveis'] or not 0 <= valores['disponiveis'][0] < len(ids_livres):
            raise ErroValidacao('Selecione um jogador do elenco para adicionar.')
        quantidades = {item.chave: valores[item.chave] for item in ESTATISTICAS}
        self.__clube.adicionar_presente(rascunho, ids_livres[valores['disponiveis'][0]], **quantidades)

    def __retirar(self, rascunho, valores):
        if not valores['presentes'] or not 0 <= valores['presentes'][0] < len(rascunho.presentes):
            raise ErroValidacao('Selecione um jogador da lista de presentes para retirar.')
        self.__clube.retirar_presente(rascunho, rascunho.presentes[valores['presentes'][0]].jogador_id)

    def __mostrar(self, tela, jogadores, rascunho, campos):
        disponiveis, ids_livres = linhas_disponiveis(jogadores, rascunho)
        tela.mostrar_jogadores(disponiveis, linhas_presentes(rascunho), len(rascunho.presentes))
        tela.mostrar_placar(self.__placar(rascunho, campos))
        return ids_livres

    def __placar(self, rascunho, campos):
        """Prévia do placar com o que já foi digitado, antes de salvar."""
        previa = self.__clube.previa_da_partida(
            rascunho,
            adversario=campos['adversario'],
            gols_adversario=campos['gols_adversario'],
            gols_contra_do_adversario=campos['gols_contra_do_adversario'],
            local=campos['local'],
        )
        return placar(previa, self.__clube.identidade().nome)

    def excluir(self, id_partida: str) -> str:
        partida = self.__clube.partida(id_partida)
        if partida is None:
            return 'Partida não encontrada.'
        data = partida.data.strftime(FORMATO_DATA) if partida.data else 'data desconhecida'
        if not self.__confirmar(f'Excluir a partida de {data} contra {partida.adversario}?'):
            return ''
        self.__clube.excluir_partida(id_partida)
        return 'Partida excluída.'


def _campos_iniciais(partida, nova):
    """Texto dos campos do formulário; numa partida nova, data e placar começam vazios."""
    return {
        'data': '' if nova or partida.data is None else partida.data.strftime(FORMATO_DATA),
        'adversario': partida.adversario,
        'gols_adversario': '' if nova else str(partida.gols_adversario),
        'gols_contra_do_adversario': str(partida.gols_contra_do_adversario),
        'local': partida.local,
    }
