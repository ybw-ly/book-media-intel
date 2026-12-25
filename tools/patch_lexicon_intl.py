# -*- coding: utf-8 -*-
"""Add Italian keywords + drama/K-drama keywords to lexicon (idempotent)."""
import json
from pathlib import Path

path = Path(r"<WORKSPACE>\agentworkplace3\bookscreen-intel\config\lexicon.json")
data = json.loads(path.read_text(encoding="utf-8"))
extra = {
    "publishing": ["editoria", "casa editrice", "case editrici", "libreria", "librerie", "mercato editoriale", "classifica",
                   "vendite", "diritti", "agente letterario", "fiera del libro", "salone del libro", "catalogo", "tiratura",
                   "editore", "editori", "collana", "saggistica", "narrativa italiana"],
    "books": ["libro", "libri", "romanzo", "romanzi", "saggio", "saggi", "racconto", "racconti", "poesia", "edizione",
              "pubblicazione", "pubblicare", "uscita", "novità librarie", "narrativa", "traduttore", "traduttrice", "autore",
              "autrice", "scrittore", "scrittrice", "anteprima", "romanzo d'esordio"],
    "review": ["recensione", "recensioni", "critica", "critiche", "intervista", "interviste", "consigli", "consigli di lettura",
               "classifica", "lista", "letture", "recensione del libro"],
    "awards": ["premio", "premi", "vincitore", "vincitrice", "finalista", "finalisti", "classifica", "bestseller", "strega",
               "campiello", "viareggio"],
    "rights": ["diritti", "diritto d'autore", "contratto", "acquisizione", "cessione", "diritti di traduzione", "diritti cinematografici"],
    "adaptation": ["adattamento", "adattamenti", "tratto da", "tratta da", "ispirato a", "ispirata a", "remake", "rifacimento"],
    "series": ["serie", "stagione", "stagioni", "rinnovata", "rinnovato", "cancellata", "cancellato", "episodio", "episodi",
               "fiction", "sceneggiato", "miniserie", "drama", "dramas", "kdrama", "k-drama"],
    "casting": ["cast", "attore", "attrice", "regista", "regia", "riprese", "trailer", "protagonista", "interpretato", "direttore"],
    "streaming": ["streaming", "ascolti", "ascolto", "incassi", "botteghino", "abbonati", "piattaforma", "palinsesto"],
    "comics": ["fumetto", "fumetti", "manga", "anime", "animazione", "graphic novel", "strisce"],
    "dtp": ["impaginazione", "progetto grafico", "grafica editoriale", "copertina", "book design", "impaginato"],
    "typography": ["tipografia", "carattere", "caratteri", "font", "caratteri tipografici", "glifo", "glifi"],
    "print": ["stampa", "tipografia", "legatoria", "carta", "inchiostro", "inchiostri", "rilegatura", "stampa digitale", "stampa offset"],
    "ai": ["intelligenza artificiale", "IA generativa", "modello linguistico", "apprendimento automatico"],
    "audio": ["audiolibro", "audiolibri", "podcast", "voce narrante"],
    "fair": ["fiera del libro", "salone del libro", "fiera di francoforte", "book fair", "festival letterario"],
    "selfpub": ["autopubblicazione", "self-publishing", "auto-pubblicato"],
    # Russian (applies to Kommersant Culture etc.)
    "publishing": ["издательство", "издательства", "издательств", "издатель", "издатели", "книжный рынок", "книжная ярмарка",
                   "книготорг", "тираж", "издательское дело", "книгоиздание", "права на книгу"],
    "books": ["книга", "книги", "книг", "роман", "романы", "повесть", "рассказ", "рассказы", "поэзия", "стихи", "литература",
              "писатель", "писательница", "автор", "перевод", "издание", "новинка", "мемуары", "биография", "нон-фикшн",
              "сборник", "проза", "лауреат"],
    "review": ["рецензия", "рецензии", "обзор", "интервью", "рейтинг", "подборка", "рекомендации", "критика", "книжная полка"],
    "awards": ["премия", "премии", "лауреат", "шорт-лист", "лонг-лист", "финалист", "бестселлер", "награда", "вручение"],
    "rights": ["авторские права", "права", "лицензия", "договор", "гонорар", "роялти"],
    "adaptation": ["экранизация", "экранизации", "адаптация", "ремейк", "по мотивам", "экранизируют"],
    "series": ["сериал", "сериалы", "сезона", "сезон", "продлен", "продлён", "закрыт", "эпизод", "эпизоды", "премьера",
               "премьеры", "показ", "телесериал"],
    "casting": ["актер", "актёр", "актриса", "режиссер", "режиссёр", "съемки", "съёмки", "трейлер", "кастинг", "роль", "кино", "фильм"],
    "streaming": ["стриминг", "прокат", "кассовые сборы", "просмотры", "подписчики", "платформа", "онлайн-кинотеатр"],
    "comics": ["комикс", "комиксы", "манга", "аниме", "графический роман"],
    "dtp": ["верстка", "вёрстка", "шрифт", "шрифты", "типографика", "макет", "обложка"],
    "print": ["печать", "полиграфия", "типография", "бумага", "переплет", "переплёт", "тираж"],
    "ai": ["искусственный интеллект", "нейросеть", "нейросети", "языковая модель"],
    "audio": ["аудиокнига", "аудиокниги", "подкаст", "озвучка"],
    "fair": ["книжная ярмарка", "книжный фестиваль", "нон-фикшн", "non/fiction", "красная площадь"],
    "selfpub": ["самиздат", "сценарное мастерство"],
}
by_id = {t["id"]: t for t in data["topics"]}
added = 0
for tid, kws in extra.items():
    existing = {k.casefold() for k in by_id[tid]["keywords"]}
    for kw in kws:
        if kw.casefold() not in existing:
            by_id[tid]["keywords"].append(kw)
            existing.add(kw.casefold())
            added += 1
path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("added keywords", added)
