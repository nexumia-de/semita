"""Search in the places on the device, ranked as in c3nav's web client
(_locationinput_input in c3nav.js), so that both show the same."""


class SearchIndex:
    """`locations` in the server's order of importance, as
    Client.locations(searchable=True) gives them. Making the index takes
    longer than a search: make it on a worker."""

    def __init__(self, locations):
        self.places = tuple(locations)
        self._entries = []
        for place in self.places:
            title = place.title.lower().split()
            subtitle = " ".join(place.subtitle.lower().split())
            text = f" {' '.join(title)} {subtitle}  {place.slug} {place.add_search.lower()}"
            self._entries.append((place, title, text))

    def search(self, text, limit=50):
        """The best matches. Every word has to be in the title, the
        subtitle, the slug or the other search words."""
        words = text.lower().split()
        if not words:
            return []
        matches = [
            ((*_rank(words, title, haystack), len(place.title)), order, place)
            for order, (place, title, haystack) in enumerate(self._entries)
            if all(word in haystack for word in words)
        ]
        matches.sort(key=lambda match: match[:2])
        return [place for *_, place in matches[:limit]]


def _rank(words, title, haystack):
    """Lower is better: words the title starts with (the last one may be
    unfinished), then whole words and word beginnings."""
    leading = 0
    for index, word in enumerate(words):
        if index >= len(title):
            break
        last = index == len(words) - 1
        if title[index] != word and not (last and title[index].startswith(word)):
            break
        leading += 1
    whole = sum(f" {word} " in haystack for word in words)
    begun = sum(f" {word}" in haystack for word in words) - whole
    return -leading, -whole, -begun
