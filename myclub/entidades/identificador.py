from uuid import uuid4


def novo_id() -> str:
    """Id estável, usado para ligar partidas e jogadores sem depender do número da camisa.

    Os dados antigos têm ids de 8 caracteres e continuam valendo; os novos usam o uuid inteiro,
    para não haver chance prática de repetir.
    """
    return uuid4().hex
