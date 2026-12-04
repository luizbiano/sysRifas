"""Regra de apuracao deterministica, publica e independente do provedor."""
BASES = {10: 10, 20: 100, 25: 100, 100: 100, 1000: 1000, 10000: 10000}


def bilhete_por_milhar(milhar: str, quantidade_bilhetes: int) -> int:
    if quantidade_bilhetes not in BASES:
        raise ValueError("Quantidade de bilhetes nao permitida")
    if not isinstance(milhar, str) or len(milhar) != 4 or not milhar.isascii() or not milhar.isdigit():
        raise ValueError("Milhar deve conter exatamente quatro algarismos")
    base = BASES[quantidade_bilhetes]
    ultimo = int(milhar) % base
    grupo = base // quantidade_bilhetes
    return ((ultimo - 1) % base) // grupo + 1


def apurar_posicoes(milhares: list[str], quantidade_bilhetes: int, quantidade_premiacoes: int) -> list[dict]:
    if len(milhares) != 5 or any(not isinstance(m, str) or len(m) != 4 or not m.isascii() or not m.isdigit() for m in milhares):
        raise ValueError("Informe exatamente cinco milhares de quatro algarismos")
    if not 1 <= quantidade_premiacoes <= 5:
        raise ValueError("Quantidade de premiacoes invalida")
    return [
        {"posicao": i + 1, "milhar": m, "numero_bilhete": bilhete_por_milhar(m, quantidade_bilhetes)}
        for i, m in enumerate(milhares[:quantidade_premiacoes])
    ]
