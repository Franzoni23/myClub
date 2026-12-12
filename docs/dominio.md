# Domínio do myClub

## Clube e elenco

Cada perfil local organiza um clube com um ou mais elencos. O nome, as cores e o escudo
do clube são compartilhados. Cada elenco mantém os próprios jogadores, partidas,
temporadas e estatísticas. As camisas vão de 01 a 99, são únicas dentro de cada
elenco e podem ser reutilizadas depois que um jogador sai. Um jogador tem um
identificador fixo, nome, data de nascimento, posição e camisa.

O backup salva todos os elencos juntos. O PDF e os CSVs acompanham a seleção atual
na janela. Os CSVs dos elencos adicionais ficam em subpastas próprias.

A ordem das posições começa pelo goleiro, segue por lateral, zagueiro, volante
e meia, e termina no atacante.

## Partidas e histórico

Uma partida tem data, adversário, mando de campo, placar e uma lista de participantes.
No código, cada participação é um `Presente`. Ela registra o identificador do jogador,
a camisa usada na ocasião, gols, assistências e cartões. Corrigir o nome de um jogador
atualiza seu histórico. Trocar de camisa mantém a camisa das partidas anteriores.

O placar do clube soma os gols dos jogadores aos gols contra do adversário. As assistências
estão limitadas à soma dos gols dos jogadores. Dois amarelos na mesma partida também contam
um vermelho. O placar usa o nome que o clube tinha quando a partida foi registrada.

## Temporadas e relatórios

- **Campanha** reúne partidas, vitórias, empates, derrotas, gols marcados e gols sofridos.
- **Ranking** ordena jogadores com valor positivo na estatística escolhida, inclusive ex-jogadores.
- **Retrospecto** agrupa os confrontos pelo nome do adversário, ignorando diferenças de acento e caixa.
- **Temporada** corresponde ao ano da partida. A opção **Todas** reúne todos os anos.
- **Relatório** reúne campanha, partidas, destaques dos rankings, elenco e retrospecto.
- **Planilhas** são os CSVs de elenco, partidas e presenças. O ID da partida liga os dois últimos arquivos.

## Arquivos e recuperação

O app grava a identidade e os nomes dos elencos adicionais em `clube.json`. Os dados do elenco
Principal podem ser lidos sem o campo `elenco_id`. Os jogadores e as partidas ficam em arquivos
JSON separados. A gravação em vários arquivos guarda cópias locais e verifica seu SHA-256 antes
de recuperá-las após uma interrupção.

O importador aceita ZIPs de até 65 MiB, com até 20 MiB por JSON descompactado e 2 MiB por escudo.
Após uma restauração bem-sucedida, o app mantém até dez cópias automáticas. Para recuperar uma
cópia automática do próprio myClub acima do limite de importação, feche o app e mova a pasta de
dados atual para um local seguro. Recrie a pasta vazia no caminho original e extraia nela a cópia.
