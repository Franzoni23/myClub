from typing import Optional, Tuple

from myclub.clube import Clube
from myclub.controladores.telas import Confirmar, TelaPrincipal
from myclub.entidades.elenco import PRINCIPAL
from myclub.erros import ErroDados, ErroValidacao
from myclub.exportacao import exportar_planilhas
from myclub.limites.dialogos import confirmar
from myclub.relatorio import gerar_relatorio


class ControladorDados:
    """Backup, restauração, planilhas e relatório em PDF (botões da aba Clube)."""

    EVENTOS = ('fazer_backup', 'restaurar_backup', 'exportar_planilhas', 'relatorio_pdf')

    def __init__(self, clube: Clube, tela: TelaPrincipal, confirmar: Confirmar = confirmar):
        self.__clube = clube
        self.__tela = tela
        self.__confirmar = confirmar

    def tratar(self, evento, temporada: Optional[int] = None) -> Tuple[str, bool]:
        """Devolve (mensagem da barra de status, se a janela precisa ser reaberta com os dados novos)."""
        if evento == 'fazer_backup':
            destino = self.__tela.escolher_arquivo_de_backup()
            if not destino:
                return '', False
            try:
                return f'Backup salvo em {self.__clube.fazer_backup(destino)}.', False
            except ErroValidacao as erro:
                return erro.mensagem, False
        if evento == 'exportar_planilhas':
            pasta = self.__tela.escolher_pasta_para_exportar()
            if not pasta:
                return '', False
            try:
                arquivos = exportar_planilhas(self.__clube, pasta, temporada)
            except ErroDados as erro:
                return f'Não foi possível exportar as planilhas. {erro}', False
            return f'Planilhas salvas em {arquivos[0].parent}.', False
        if evento == 'relatorio_pdf':
            elenco = self.__clube.elenco_ativo()
            sufixo = '' if elenco == PRINCIPAL else f'-{elenco.destino_exportacao()}'
            arquivo = self.__tela.escolher_arquivo_do_relatorio(f'relatorio{sufixo}-{temporada or "geral"}.pdf')
            if not arquivo:
                return '', False
            try:
                return f'Relatório salvo em {gerar_relatorio(self.__clube, arquivo, temporada)}.', False
            except ErroValidacao as erro:
                return erro.mensagem, False
        if evento == 'restaurar_backup':
            return self.__restaurar()
        return '', False

    def __restaurar(self) -> Tuple[str, bool]:
        origem = self.__tela.escolher_backup_para_restaurar()
        if not origem or not self.__confirmar(
            'Restaurar o backup substitui todos os elencos, as partidas e a identidade do clube pelos do arquivo.\n'
            'Os dados de agora ficam guardados na pasta backups. Continuar?',
            'Restaurar backup',
        ):
            return '', False
        try:
            self.__clube.restaurar_backup(origem)
        except ErroValidacao as erro:
            return erro.mensagem, False
        return 'Backup restaurado. Os dados anteriores foram guardados na pasta backups.', True
