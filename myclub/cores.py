"""Contas com cores #rrggbb, para o tema continuar legível com qualquer cor escolhida."""

from dataclasses import dataclass

BRANCO = '#ffffff'
TEXTO_ESCURO = '#1f2933'
FUNDO_CLARO = '#f3f5f8'


def _rgb(cor):
    cor = cor.lstrip('#')
    return tuple(int(cor[i : i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return '#' + ''.join(f'{max(0, min(255, round(c))):02x}' for c in rgb)


def misturar(cor, outra, proporcao):
    """`proporcao` 0 devolve `cor`; 1 devolve `outra`."""
    return _hex(a + (b - a) * proporcao for a, b in zip(_rgb(cor), _rgb(outra), strict=True))


def escurecer(cor, fator=0.2):
    return misturar(cor, '#000000', fator)


def _luminancia(cor):
    def canal(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(c) for c in _rgb(cor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(cor, outra):
    """Razão de contraste da WCAG (1 a 21)."""
    claro, escuro = sorted((_luminancia(cor), _luminancia(outra)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def texto_sobre(fundo):
    """Branco ou quase preto, o que tiver mais contraste com o fundo."""
    return BRANCO if contraste(fundo, BRANCO) >= contraste(fundo, TEXTO_ESCURO) else TEXTO_ESCURO


def legivel_no_fundo_claro(cor, alternativa, fundo=FUNDO_CLARO):
    """Usa `cor` para texto no fundo claro só se ela tiver contraste suficiente (3:1)."""
    if contraste(cor, fundo) >= 3:
        return cor
    return alternativa if contraste(alternativa, fundo) >= 3 else TEXTO_ESCURO


@dataclass(frozen=True)
class Paleta:
    """Cores da interface derivadas das duas cores do clube, sempre com texto legível por cima."""

    principal: str  # topo da janela e títulos das tabelas
    texto_sobre_principal: str
    suave_sobre_principal: str  # textos secundários sobre a cor principal
    selecionado: str  # linha selecionada nas tabelas
    texto_selecionado: str
    destaque: str  # botões de ação e aba selecionada
    destaque_escuro: str  # botão de ação com o mouse em cima
    texto_sobre_destaque: str
    titulo: str  # títulos no fundo claro: a cor principal, se for legível
    destaque_texto: str  # a cor de destaque usada como texto no fundo claro


def paleta(cor_principal, cor_destaque) -> Paleta:
    texto_sobre_principal = texto_sobre(cor_principal)
    selecionado = misturar(cor_principal, BRANCO, 0.2)
    titulo = legivel_no_fundo_claro(cor_principal, alternativa=TEXTO_ESCURO)
    return Paleta(
        principal=cor_principal,
        texto_sobre_principal=texto_sobre_principal,
        suave_sobre_principal=misturar(texto_sobre_principal, cor_principal, 0.35),
        selecionado=selecionado,
        texto_selecionado=texto_sobre(selecionado),
        destaque=cor_destaque,
        destaque_escuro=escurecer(cor_destaque, 0.2),
        texto_sobre_destaque=texto_sobre(cor_destaque),
        titulo=titulo,
        destaque_texto=legivel_no_fundo_claro(cor_destaque, alternativa=titulo),
    )
