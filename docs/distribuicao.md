# Distribuição do executável

Use um ambiente virtual limpo com as versões de [requirements-build.txt](../requirements-build.txt). O procedimento de build e empacotamento está no workflow [Executável para Windows](../.github/workflows/release.yml).

A distribuição `myClub-windows.zip` contém a pasta do aplicativo. Ela inclui o
executável, a licença MIT do myClub e os módulos Python. As licenças do PySimpleGUI,
do fpdf2, do Pillow e do fontTools ficam nas respectivas pastas `.dist-info`
em `myClub/_internal/`. As fontes e suas licenças ficam em
`myClub/_internal/myclub/fontes/`.

- Código-fonte de [PySimpleGUI 6.5](https://pypi.org/project/PySimpleGUI/6.5/#files) e [fpdf2 2.9.0](https://pypi.org/project/fpdf2/2.9.0/#files).
- Código-fonte de [Pillow 13.0.0](https://pypi.org/project/pillow/13.0.0/#files) e [fontTools 4.69.1](https://pypi.org/project/fonttools/4.69.1/#files).
- Licenças da [DejaVu Sans](../myclub/fontes/LICENSE-DejaVu.txt), da [Noto Sans JP](../myclub/fontes/LICENSE-NotoSansJP.txt) e da [Noto Emoji](../myclub/fontes/LICENSE-NotoEmoji.txt).

O teste do executável abre a janela e gera um backup com dois elencos de exemplo, além dos CSVs e de um PDF do elenco Principal. O resultado fica em `verificacao.txt`.

O envio de uma tag `v*` aciona o workflow, que cria um rascunho de release após os testes e a verificação do executável. O código-fonte do myClub fica disponível nessa tag. Antes de publicar, confira as licenças das versões efetivamente empacotadas, as condições da LGPL para PySimpleGUI e fpdf2 e a disponibilidade dos respectivos códigos-fonte. O arquivo `myClub-windows.zip.sha256` acompanha o ZIP do release.
