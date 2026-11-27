"""Synthetic identities for a Brazilian SMB audience.

Deliberately unreal: every domain uses the reserved `.example` TLD (RFC 2606) and every phone uses
area code 00, which does not exist in Brazil — so no generated contact can belong to a real person.
"""

from __future__ import annotations

import unicodedata

import numpy as np

FIRST_NAMES = (
    "Ana", "Bruno", "Camila", "Daniel", "Eduarda", "Felipe", "Gabriela", "Henrique", "Isabela",
    "João", "Juliana", "Lucas", "Mariana", "Mateus", "Natália", "Otávio", "Paula", "Rafael",
    "Sabrina", "Thiago", "Vanessa", "Vinícius", "Larissa", "Gustavo", "Beatriz", "Rodrigo",
    "Fernanda", "Leonardo", "Patrícia", "Diego", "Carolina", "André", "Aline", "Marcelo",
    "Renata", "Fábio", "Letícia", "Caio", "Priscila", "Eduardo",
)  # fmt: skip
LAST_NAMES = (
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira", "Lima",
    "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho", "Almeida", "Lopes", "Soares", "Fernandes",
    "Vieira", "Barbosa", "Rocha", "Dias", "Nascimento", "Andrade", "Moreira", "Nunes", "Marques",
    "Machado", "Mendes", "Freitas", "Cardoso", "Ramos", "Gonçalves", "Santana", "Teixeira",
    "Araújo", "Pinto", "Moura", "Cavalcanti", "Monteiro",
)  # fmt: skip
BUSINESS_TYPES = (
    "Padaria", "Oficina", "Studio", "Clínica", "Mercado", "Distribuidora", "Consultoria", "Ateliê",
    "Loja", "Escritório", "Farmácia", "Pet Shop", "Construtora", "Transportadora", "Restaurante",
    "Agência", "Academia", "Ótica", "Papelaria", "Floricultura",
)  # fmt: skip
BUSINESS_NAMES = (
    "Sol", "Aurora", "Horizonte", "Boa Vista", "Primavera", "Central", "Real", "Nova Era",
    "Bela Vista", "Estrela", "Atlântico", "Serra", "Vale", "Ipê", "Jardim", "Paulista", "Cerrado",
    "Mangue", "Pampa", "Litoral", "Brisa", "Raiz", "Farol", "Ponte", "Trilha",
)  # fmt: skip


def slug(text: str, sep: str = "-") -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return sep.join(ascii_text.lower().replace("&", " ").split())


class IdentityFactory:
    """Generates people, companies, emails and phones — unique where uniqueness matters."""

    def __init__(self, rng: np.random.Generator) -> None:
        self.rng = rng
        self._domains: dict[str, int] = {}

    def person(self) -> tuple[str, str]:
        rng = self.rng
        return str(rng.choice(FIRST_NAMES)), str(rng.choice(LAST_NAMES))

    def company(self) -> tuple[str, str]:
        """Return (company name, unique domain). Names repeat across Brazil; domains don't."""
        rng = self.rng
        name = f"{rng.choice(BUSINESS_TYPES)} {rng.choice(BUSINESS_NAMES)}"
        base = slug(name)
        count = self._domains.get(base, 0) + 1
        self._domains[base] = count
        domain = f"{base}.example" if count == 1 else f"{base}-{count}.example"
        return name, domain

    @staticmethod
    def work_email(first: str, last: str, domain: str) -> str:
        return f"{slug(first, '')}.{slug(last, '')}@{domain}"

    def personal_email(self, first: str, last: str) -> str:
        return f"{slug(first, '')}{slug(last, '')}{self.rng.integers(10, 99)}@mail.example"

    @staticmethod
    def finance_email(domain: str) -> str:
        return f"financeiro@{domain}"

    def phone(self) -> str:
        a, b = self.rng.integers(0, 10_000, size=2)
        return f"+55 00 9{a:04d}-{b:04d}"

    def email_variant(self, email: str) -> str:
        """How the same person types their email differently the second time."""
        local, domain = email.split("@")
        kind = int(self.rng.integers(0, 3))
        if kind == 0:  # capitalised
            return f"{local.title()}@{domain.title()}"
        if kind == 1:  # stray whitespace
            return f" {email} "
        return f"{local}+caixaflow@{domain}"  # plus-addressing
