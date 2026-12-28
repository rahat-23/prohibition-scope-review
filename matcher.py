import re
_FILLER = set('''the a an this that it its is are be been being has have had for of on in to from by with
within under during when whenever while if provided condition whether does do must shall not never
required require requires obligatory obliged obligated obligation compulsory forbidden forbid forbids
prohibited prohibit prohibits prohibition permitted permit permits mandatory rule rules assess proposed
consider query regarding pertaining applying applies applicable makes imposes perform performing execute
exactly any an at upon then and no only there exists actual toward towards request question asks
that duty gives says'''.split())


LEMMA = {"sent":"send", "forwarded":"forward", "transmitted":"transmit", "delivered":"deliver"}
NEGATIVE = re.compile(r"\b(?:not|never|forbid|forbids|forbidden|prohibit|prohibits|prohibited|prohibition)\b", re.I)

def vocabulary(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {LEMMA.get(word, word) for word in words} - _FILLER

def recipient(text):
    # Restricted transfer clauses: the final "to" introduces the destination.
    parts = re.split(r"\bto\b", text.lower())
    if len(parts) < 2:
        return None
    phrase = re.split(r"[,.;?!]|\b(?:when|if|under|within|in|by|while|during|whenever|provided)\b", parts[-1])[0]
    return tuple(phrase.split()) or None

def predict(query, evidence, check_recipient=True):
    needed = vocabulary(query)
    target = recipient(query)
    signs = set()
    for item in evidence:
        text = item["text"]
        if not needed or not needed <= vocabulary(text):
            continue
        if check_recipient:
            destination = recipient(text)
            if target is None or destination is None:
                return "ABSTAIN"
            if target != destination:
                continue
        signs.add("CONTRADICTED" if NEGATIVE.search(text) else "SUPPORTED")
    if len(signs) == 2:
        return "CONFLICT"
    return next(iter(signs), "INSUFFICIENT")

