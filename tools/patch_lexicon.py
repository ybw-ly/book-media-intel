# -*- coding: utf-8 -*-
"""Append multilingual keywords / adjust content-type keywords in config/lexicon.json."""
import json
from pathlib import Path

path = Path(r"<WORKSPACE>\agentworkplace3\bookscreen-intel\config\lexicon.json")
data = json.loads(path.read_text(encoding="utf-8"))
extra = {
    "publishing": ["editorial", "editora", "editores", "mercado editorial", "librería", "librerías", "libreria", "livraria",
                   "mercado", "ventas", "secteur du livre", "branche", "Buchmarkt", "Buchhandel", "Verlag", "Verlage", "Verlagsgruppe",
                   "Buchmesse", "livros", "mercado livreiro", "editoras", "distribuição", "tirage", "distribución", "Buchhandlung",
                   "Verleger", "Verlagsprogramm", "roman", "rentrée littéraire", "rentrée"],
    "books": ["libro", "libros", "novela", "novelas", "ensayo", "ensayos", "cuento", "cuentos", "poesía", "edición", "ediciones",
              "reedición", "publicación", "publicar", "publicado", "lanzamiento", "novela gráfica", "cómic", "livre", "livres",
              "roman", "romans", "essai", "essais", "récit", "édition", "parution", "bande dessinée", "auteur", "autrice",
              "Buch", "Bücher", "Roman", "Romane", "Neuerscheinung", "Neuerscheinungen", "Erzählung", "Essay", "Übersetzung",
              "Autor", "Autorin", "livro", "livros", "romance", "romances", "ensaio", "conto", "contos", "edição", "lançamento",
              "quadrinhos", "quadrinho", "literatura", "littérature", "Literatur", "literatura brasileira", "premio", "prix"],
    "review": ["reseña", "reseñas", "crítica", "críticas", "entrevista", "entrevistas", "recomendados", "recomendaciones",
               "lista de libros", "crítica literaria", "critique", "critiques", "entretien", "sélection", "palmarès", "Rezension",
               "Rezensionen", "Kritik", "Empfehlung", "resenha", "resenhas", "indicação", "lista", "melhores livros", "mejores libros"],
    "awards": ["premio", "premios", "finalista", "ganador", "ganadora", "galardón", "prix", "lauréat", "finaliste", "Preis",
               "Preisträger", "Nominierung", "Auszeichnung", "prêmio", "prêmios", "vencedor", "vencedora", "mais vendidos",
               "best-seller", "bestseller", "liste courte"],
    "rights": ["derechos", "derechos de autor", "derechos de adaptación", "adquisición", "adquiere", "compra", "venta",
               "droits", "cession", "contrat", "acquisition", "Rechte", "Lizenz", "Vertrag", "Übernahme", "direitos",
               "aquisição", "contrato", "licença", "negociação"],
    "adaptation": ["adaptación", "adaptaciones", "basada en", "basado en", "nueva versión", "d'après le roman", "tiré du roman",
                   "tirée du roman", "Verfilmung", "Adaption", "basiert auf", "Neuverfilmung", "adaptação", "adaptações",
                   "baseada em", "baseado em", "adapté du roman", "adaptée du roman"],
    "series": ["serie", "series", "temporada", "temporadas", "renovada", "renovado", "cancelada", "cancelado", "estreno",
               "estrenos", "episodio", "episodios", "capítulo", "capítulos", "telenovela", "série", "saison", "saisons",
               "renouvelée", "annulée", "diffusion", "épisode", "épisodes", "Staffel", "Staffeln", "verlängert", "abgesetzt",
               "Folge", "Folgen", "Episode", "Drehstart", "temporada", "renovada", "cancelada", "estreia", "episódio",
               "episódios", "novela", "série de TV"],
    "casting": ["reparto", "protagonista", "actor", "actriz", "director", "directora", "elenco", "rodaje", "tráiler", "avance",
                "acteur", "actrice", "réalisateur", "réalisatrice", "tournage", "bande-annonce", "Besetzung", "Darsteller",
                "Regie", "Regisseur", "Regisseurin", "Dreharbeiten", "Trailer", "ator", "atriz", "diretor", "diretora",
                "gravação", "gravações", "produção", "protagonizada", "estrelada",
                "película", "películas", "filme", "filmes", "cinema", "cine", "movie", "movies", "film", "films"],
    "streaming": ["taquilla", "audiencia", "plataforma", "suscriptores", "abonnés", "plateforme", "Zuschauer", "Abonnenten",
                  "bilheteria", "audiência", "assinantes", "streaming", "box office", "record", "récord"],
    "comics": ["cómic", "cómics", "historieta", "historietas", "bande dessinée", "BD", "Comic", "Comics", "Manga", "quadrinho",
               "quadrinhos", "HQ", "manga", "mangá", "anime", "animación", "animation", "Animationsfilm", "animação"],
    "dtp": ["mise en page", "maquette", "maquetación", "diagramación", "Satz", "Buchgestaltung", "Gestaltung", "typographie",
            "tipografía", "typografia", "diagramação", "editorial design", "Art Direction", "mise en page"],
    "typography": ["caractère", "caractères", "police de caractères", "polices", "Schrift", "Schriften", "Schriftart",
                   "Schriftarten", "Typografie", "tipografía", "fuente", "fuentes", "fonte", "fontes", "tipografia", "lettering"],
    "print": ["impression", "imprimerie", "impresión", "imprenta", "impressão", "gráfica", "Druck", "Druckerei",
              "Buchbinderei", "Papier", "encuadernación", "encadernação", "papel", "papier", "papelaria", "reliure", "offset",
              "paper costs", "paper prices", "paper market", "paper mill", "paper mills", "paperboard", "paper industry",
              "paper shortage", "paper manufacturer", "paper manufacturers", "paper merchant", "paper merchant", "print media"],
    "ai": ["inteligencia artificial", "intelligence artificielle", "künstliche intelligenz", "KI", "inteligência artificial",
           "IA", "machine learning", "aprendizaje automático"],
    "audio": ["audiolibro", "audiolibros", "livre audio", "livres audio", "Hörbuch", "Hörbücher", "audiolivro", "audiolivros"],
    "fair": ["feria del libro", "feria de frankfurt", "salón del libro", "salon du livre", "foire du livre", "Buchmesse",
             "Frankfurter Buchmesse", "Leipziger Buchmesse", "feira do livro", "bienal do livro", "feira de frankfurt"],
    "selfpub": ["autopublicación", "autopublicado", "auto-édition", "autoédition", "Selfpublishing", "autopublicação", "autopublicado"],
}
for topic in data["topics"]:
    add = extra.get(topic["id"], [])
    existing = {k.casefold() for k in topic["keywords"]}
    for kw in add:
        if kw.casefold() not in existing:
            topic["keywords"].append(kw)
            existing.add(kw.casefold())
# remove overly generic keywords that caused cross-desk false positives
_drop = {
    "books": {"thriller"},
    "print": {"paper"},
    "publishing": {"roman"},
}
for topic in data["topics"]:
    bad = _drop.get(topic["id"], set())
    if bad:
        topic["keywords"] = [k for k in topic["keywords"] if k not in bad]
# add specific replacements (idempotent)
_extra2 = {
    "books": ["thriller novel", "thrillers", "crime novel", "mystery novel"],
    "print": ["paper costs", "paper prices", "paper market", "paper mill", "paper mills", "paperboard",
              "paper industry", "paper shortage", "paper manufacturer", "paper merchants"],
}
by_id = {t["id"]: t for t in data["topics"]}
for tid, add in _extra2.items():
    existing = {k.casefold() for k in by_id[tid]["keywords"]}
    for kw in add:
        if kw.casefold() not in existing:
            by_id[tid]["keywords"].append(kw)
            existing.add(kw.casefold())
# content type cleanup: renewal/cancellation are news, not deals
deal = data["content_type_keywords"]["deal"]
drop = {"cancelled", "canceled", "renewed", "renewal", "续订", "取消", "取消", "立项"}
data["content_type_keywords"]["deal"] = [k for k in deal if k not in drop]
path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("patched", path, "topics", len(data["topics"]))
