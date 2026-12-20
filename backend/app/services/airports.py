"""Autocomplete de aeroportos (lista embutida, sem dependência externa).

Para ampliar, adicione linhas em AIRPORTS: (IATA, nome, cidade, país).
"""

from __future__ import annotations

import unicodedata

from app.schemas import Airport

AIRPORTS: list[tuple[str, str, str, str]] = [
    # Brasil
    ("GRU", "Guarulhos - Governador André Franco Montoro", "São Paulo", "Brasil"),
    ("CGH", "Congonhas", "São Paulo", "Brasil"),
    ("VCP", "Viracopos", "Campinas", "Brasil"),
    ("GIG", "Galeão - Tom Jobim", "Rio de Janeiro", "Brasil"),
    ("SDU", "Santos Dumont", "Rio de Janeiro", "Brasil"),
    ("BSB", "Presidente Juscelino Kubitschek", "Brasília", "Brasil"),
    ("CNF", "Confins - Tancredo Neves", "Belo Horizonte", "Brasil"),
    ("PLU", "Pampulha", "Belo Horizonte", "Brasil"),
    ("SSA", "Dep. Luís Eduardo Magalhães", "Salvador", "Brasil"),
    ("REC", "Guararapes - Gilberto Freyre", "Recife", "Brasil"),
    ("FOR", "Pinto Martins", "Fortaleza", "Brasil"),
    ("POA", "Salgado Filho", "Porto Alegre", "Brasil"),
    ("CWB", "Afonso Pena", "Curitiba", "Brasil"),
    ("FLN", "Hercílio Luz", "Florianópolis", "Brasil"),
    ("NVT", "Ministro Victor Konder", "Navegantes", "Brasil"),
    ("BEL", "Val de Cans", "Belém", "Brasil"),
    ("MAO", "Eduardo Gomes", "Manaus", "Brasil"),
    ("NAT", "São Gonçalo do Amarante", "Natal", "Brasil"),
    ("MCZ", "Zumbi dos Palmares", "Maceió", "Brasil"),
    ("JPA", "Presidente Castro Pinto", "João Pessoa", "Brasil"),
    ("AJU", "Santa Maria", "Aracaju", "Brasil"),
    ("SLZ", "Marechal Cunha Machado", "São Luís", "Brasil"),
    ("THE", "Senador Petrônio Portella", "Teresina", "Brasil"),
    ("VIX", "Eurico de Aguiar Salles", "Vitória", "Brasil"),
    ("GYN", "Santa Genoveva", "Goiânia", "Brasil"),
    ("CGB", "Marechal Rondon", "Cuiabá", "Brasil"),
    ("CGR", "Campo Grande", "Campo Grande", "Brasil"),
    ("IGU", "Cataratas", "Foz do Iguaçu", "Brasil"),
    ("PMW", "Brigadeiro Lysias Rodrigues", "Palmas", "Brasil"),
    ("PVH", "Governador Jorge Teixeira", "Porto Velho", "Brasil"),
    ("RBR", "Plácido de Castro", "Rio Branco", "Brasil"),
    ("MCP", "Alberto Alcolumbre", "Macapá", "Brasil"),
    ("BVB", "Atlas Brasil Cantanhede", "Boa Vista", "Brasil"),
    ("LDB", "Governador José Richa", "Londrina", "Brasil"),
    ("RAO", "Leite Lopes", "Ribeirão Preto", "Brasil"),
    ("UDI", "Ten. Cel. Aviador César Bombonato", "Uberlândia", "Brasil"),
    ("IOS", "Jorge Amado", "Ilhéus", "Brasil"),
    ("BPS", "Porto Seguro", "Porto Seguro", "Brasil"),
    ("FEN", "Fernando de Noronha", "Fernando de Noronha", "Brasil"),
    ("JDO", "Orlando Bezerra de Menezes", "Juazeiro do Norte", "Brasil"),
    ("STM", "Maestro Wilson Fonseca", "Santarém", "Brasil"),
    ("JOI", "Lauro Carneiro de Loyola", "Joinville", "Brasil"),
    # América do Sul / Central
    ("EZE", "Ministro Pistarini (Ezeiza)", "Buenos Aires", "Argentina"),
    ("AEP", "Aeroparque Jorge Newbery", "Buenos Aires", "Argentina"),
    ("BRC", "San Carlos de Bariloche", "Bariloche", "Argentina"),
    ("MDZ", "El Plumerillo", "Mendoza", "Argentina"),
    ("SCL", "Arturo Merino Benítez", "Santiago", "Chile"),
    ("MVD", "Carrasco", "Montevidéu", "Uruguai"),
    ("PDP", "Capitán de Corbeta Carlos A. Curbelo", "Punta del Este", "Uruguai"),
    ("ASU", "Silvio Pettirossi", "Assunção", "Paraguai"),
    ("LIM", "Jorge Chávez", "Lima", "Peru"),
    ("CUZ", "Alejandro Velasco Astete", "Cusco", "Peru"),
    ("BOG", "El Dorado", "Bogotá", "Colômbia"),
    ("CTG", "Rafael Núñez", "Cartagena", "Colômbia"),
    ("MDE", "José María Córdova", "Medellín", "Colômbia"),
    ("UIO", "Mariscal Sucre", "Quito", "Equador"),
    ("PTY", "Tocumen", "Cidade do Panamá", "Panamá"),
    ("CUN", "Cancún", "Cancún", "México"),
    ("MEX", "Benito Juárez", "Cidade do México", "México"),
    ("PUJ", "Punta Cana", "Punta Cana", "República Dominicana"),
    # América do Norte
    ("MIA", "Miami International", "Miami", "EUA"),
    ("MCO", "Orlando International", "Orlando", "EUA"),
    ("FLL", "Fort Lauderdale-Hollywood", "Fort Lauderdale", "EUA"),
    ("JFK", "John F. Kennedy", "Nova York", "EUA"),
    ("EWR", "Newark Liberty", "Nova York", "EUA"),
    ("LAX", "Los Angeles International", "Los Angeles", "EUA"),
    ("SFO", "San Francisco International", "São Francisco", "EUA"),
    ("ATL", "Hartsfield-Jackson", "Atlanta", "EUA"),
    ("ORD", "O'Hare", "Chicago", "EUA"),
    ("IAH", "George Bush Intercontinental", "Houston", "EUA"),
    ("DFW", "Dallas/Fort Worth", "Dallas", "EUA"),
    ("LAS", "Harry Reid", "Las Vegas", "EUA"),
    ("BOS", "Logan", "Boston", "EUA"),
    ("YYZ", "Toronto Pearson", "Toronto", "Canadá"),
    ("YUL", "Montréal-Trudeau", "Montreal", "Canadá"),
    # Europa
    ("LIS", "Humberto Delgado", "Lisboa", "Portugal"),
    ("OPO", "Francisco Sá Carneiro", "Porto", "Portugal"),
    ("FAO", "Faro", "Faro", "Portugal"),
    ("MAD", "Adolfo Suárez Madrid-Barajas", "Madri", "Espanha"),
    ("BCN", "Josep Tarradellas Barcelona-El Prat", "Barcelona", "Espanha"),
    ("CDG", "Charles de Gaulle", "Paris", "França"),
    ("ORY", "Orly", "Paris", "França"),
    ("LHR", "Heathrow", "Londres", "Reino Unido"),
    ("LGW", "Gatwick", "Londres", "Reino Unido"),
    ("FCO", "Leonardo da Vinci (Fiumicino)", "Roma", "Itália"),
    ("MXP", "Malpensa", "Milão", "Itália"),
    ("FRA", "Frankfurt", "Frankfurt", "Alemanha"),
    ("MUC", "Munique", "Munique", "Alemanha"),
    ("BER", "Berlin Brandenburg", "Berlim", "Alemanha"),
    ("AMS", "Schiphol", "Amsterdã", "Países Baixos"),
    ("ZRH", "Zurique", "Zurique", "Suíça"),
    ("IST", "Istambul", "Istambul", "Turquia"),
    ("ATH", "Atenas", "Atenas", "Grécia"),
    ("DUB", "Dublin", "Dublin", "Irlanda"),
    # Outros
    ("DXB", "Dubai International", "Dubai", "Emirados Árabes"),
    ("DOH", "Hamad International", "Doha", "Catar"),
    ("JNB", "O. R. Tambo", "Joanesburgo", "África do Sul"),
    ("CPT", "Cidade do Cabo", "Cidade do Cabo", "África do Sul"),
    ("NRT", "Narita", "Tóquio", "Japão"),
    ("HND", "Haneda", "Tóquio", "Japão"),
    ("SYD", "Kingsford Smith", "Sydney", "Austrália"),
]


def _norm(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn"
    )


_INDEX = [
    (_norm(f"{i} {n} {c} {p}"), Airport(iata=i, name=n, city=c, country=p))
    for i, n, c, p in AIRPORTS
]


def search_airports(q: str, limit: int = 10) -> list[Airport]:
    term = _norm(q.strip())
    if not term:
        return []
    exact = [a for key, a in _INDEX if a.iata.lower() == term]
    prefix = [
        a
        for key, a in _INDEX
        if a not in exact and (_norm(a.city).startswith(term) or a.iata.lower().startswith(term))
    ]
    contains = [a for key, a in _INDEX if a not in exact and a not in prefix and term in key]
    return (exact + prefix + contains)[:limit]


def airport_label(iata: str) -> str:
    for i, _n, c, _p in AIRPORTS:
        if i == iata:
            return c
    return iata
