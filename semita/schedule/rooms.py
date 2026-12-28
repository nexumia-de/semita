"""Which place on the map a room of the schedule is."""


def match(schedule, places):
    """{room name: place} for the rooms that are on the map. Checked with
    40C3 (docs/schedule.md); in this order:

    1. the room's id is among the place's search words,
    2. the place has the room's name,
    3. the id of the assembly that runs the room is among the search words,
    4. the place's slug is the assembly's.

    3 and 4 give the assembly's area for each of its rooms."""
    by_word, by_title, by_slug = {}, {}, {}
    for place in places:
        if place.point is None:  # a level, a group, somebody moving
            continue
        for word in place.add_search.split():
            by_word.setdefault(word, place)
        by_title.setdefault(place.title.casefold(), place)
        by_slug.setdefault(place.slug, place)
    found = {}
    for room in schedule.rooms:
        place = (
            by_word.get(room.guid)
            or by_title.get(room.name.casefold())
            or by_word.get(room.assembly_guid)
            or by_slug.get(room.assembly_slug)
        )
        if place is not None:
            found[room.name] = place
    return found
