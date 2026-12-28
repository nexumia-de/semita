"""Which tiles are downloaded, and how the download goes on and ends."""

import time
from types import SimpleNamespace

import pytest
from phosh_toolkit.testing import run_until

from semita.api import NotFound, Refused
from semita.api.models import Bounds, Location, Settings, parse_levels
from semita.map.tiles import MIN_ZOOM, Tile
from semita.offline import Download, Phase, Plan, Storage
from semita.offline import download as module
from semita.offline.plan import FINEST, TYPICAL
from semita.offline.storage import Record
from semita.venue.venue import Venue
from tests import recorded_server

SETTINGS = Settings(None, None, "https://tiles.example/")


def make_venue(recorded, places, bounds=((0, 0), (1000, 600))):
    return Venue(
        "https://example.org",
        SETTINGS,
        Bounds.parse(bounds),
        parse_levels(recorded("levels")),
        places,
    )


def place(recorded, level, box):
    data = recorded("location_custom") | {"id": 1, "point": [level, *box[0]], "bounds": box}
    return Location.parse(data)


def test_only_the_part_with_places_down_to_a_middle_zoom(recorded):
    # A landing on level 2 counts for level 2.
    venue = make_venue(recorded, [place(recorded, 2, ((20, 20), (100, 50)))])
    plan = Plan.for_venue(venue)
    assert {tile.level for tile in plan.tiles} == {2}
    assert plan.finest == FINEST
    # 10 to 110 m and 10 to 60 m, in tiles of 32 m.
    finest = [tile for tile in plan.tiles if tile.zoom == FINEST]
    assert {(t.x, t.y) for t in finest} == {(x, y) for x in range(4) for y in (-2, -1)}
    assert [t.zoom for t in plan.tiles] == sorted(t.zoom for t in plan.tiles)
    assert plan.tiles[0] == Tile(2, MIN_ZOOM, 0, -1)


def test_without_places_the_whole_main_levels(recorded):
    plan = Plan.for_venue(make_venue(recorded, []))
    main = [level["id"] for level in recorded("levels") if level["on_top_of"] is None]
    assert {tile.level for tile in plan.tiles} == set(main)


def test_a_large_map_gets_coarser_and_a_silly_one_nothing(recorded):
    venue = make_venue(recorded, [])
    whole = Plan.for_venue(venue, most=10**6)
    some = Plan.for_venue(venue, most=len(whole.tiles) - 1)
    assert some.finest == whole.finest - 1
    assert Plan.for_venue(make_venue(recorded, [], ((0, 0), (10**6, 10**6)))).tiles == ()
    assert Plan(()).finest is None


def test_the_size_is_a_guess_until_tiles_are_known():
    plan = Plan((Tile(1, 0, 0, 0),) * 10)
    assert plan.size() == 10 * TYPICAL
    assert plan.size((3, 30)) == 10 * TYPICAL
    assert plan.size((100, 5000)) == 500


# With a server


@pytest.fixture
def server():
    server = recorded_server.serve()
    yield server
    server.stop()


@pytest.fixture
def job(server, client, recorded):
    """A download of the recorded venue's coarser tiles from localhost."""
    venue = Venue(
        client.server,
        client.settings(),
        client.bounds(),
        client.levels(),
        client.locations(),
    )
    plan = Plan.for_venue(venue, most=40)
    storage = Storage(client)

    def make(**options):
        return Download(client, storage, **{"rest": 0, "pauses": (0, 0)} | options)

    return SimpleNamespace(
        make=make, plan=plan, settings=venue.settings, storage=storage, server=server
    )


def ended(download):
    run_until(lambda: download.phase is not Phase.RUNNING)


def asked(server):
    return [line for line in server.lines() if line.startswith("GET /map/")]


def test_a_download_ends_with_every_tile_and_the_places(job, client):
    download = job.make()
    download.start(job.plan, job.settings)
    ended(download)
    assert download.record.complete and download.record.done == len(job.plan.tiles)
    assert len(asked(job.server)) == len(set(asked(job.server))) == len(job.plan.tiles)
    assert client.locations(stored=True) and client.locations(stored=True, searchable=True)
    count, size = job.storage.tiles()
    assert count == len(job.plan.tiles) and 0 < size < job.storage.size()
    # The next start of the app knows.
    assert job.make().record == download.record


def test_a_cancelled_download_goes_on_without_what_is_there(job):
    download = job.make()
    download.start(job.plan, job.settings)
    run_until(lambda: download.record.done >= 5)
    download.cancel()
    assert download.phase is Phase.IDLE and download.record.partial
    download = job.make()
    before = len(asked(job.server))
    download.start(job.plan, job.settings)
    ended(download)
    assert download.record.complete
    # One may have been on its way when it was cancelled.
    assert before + len(asked(job.server)[before:]) <= len(job.plan.tiles) + 1


def test_a_changed_map_is_asked_for_again(job, recorded):
    download = job.make()
    download.start(job.plan, job.settings)
    ended(download)
    download.record.finished = 0
    job.server.api("updates/fetch/", recorded("updates_fetch") | {"last_map_update": "newer"})
    before = len(asked(job.server))
    download.start(job.plan, job.settings)
    ended(download)
    assert len(asked(job.server)) == before + len(job.plan.tiles)
    assert download.record.version == "newer"


def test_without_server_it_stops_after_some_tries(job):
    download = job.make()
    job.server.stop()
    download.start(job.plan, job.settings)
    ended(download)
    assert download.phase is Phase.FAILED and download.error.kind == "offline"


def test_a_server_that_goes_away_is_not_a_finished_download(job, client, monkeypatch):
    download = job.make()
    tries = []
    load = client.tile_reply

    def failing(url, **options):
        if len(tries) or download.record.done >= 3:
            tries.append(url)
            job.server.stop() if len(tries) == 1 else None
        return load(url, **options)

    monkeypatch.setattr(client, "tile_reply", failing)
    download.start(job.plan, job.settings)
    ended(download)
    assert download.phase is Phase.FAILED and download.record.partial
    assert len(tries) == 3  # the first and one per pause


@pytest.mark.parametrize(("error", "phase"), [(NotFound, Phase.IDLE), (Refused, Phase.FAILED)])
def test_tiles_that_are_not_there_and_a_server_that_refuses(job, client, monkeypatch, error, phase):
    def answer(_url, renew):
        raise error("no")

    monkeypatch.setattr(client, "tile_reply", answer)
    download = job.make()
    download.start(job.plan, job.settings)
    ended(download)
    assert download.phase is phase
    assert download.record.complete is (phase is Phase.IDLE)


def test_a_full_disk_stops_the_download(job, client, monkeypatch):
    monkeypatch.setattr(client.caches[1], "put", lambda *_: None)
    download = job.make()
    download.start(job.plan, job.settings)
    ended(download)
    assert download.phase is Phase.FAILED and download.error.kind == "storage"
    assert not download.record.complete and len(asked(job.server)) == 1


def test_an_interrupted_update_is_told_apart(job):
    download = job.make()
    download.start(job.plan, job.settings)
    run_until(lambda: download.record.done)
    assert not download.record.updates
    ended(download)
    download.start(job.plan, job.settings)
    run_until(lambda: download.record.partial)
    download.cancel()
    assert job.make().record.updates


def test_requests_come_one_after_the_other_with_a_rest(job, client, monkeypatch):
    times = []
    load = client.tile_reply

    def timed(url, **options):
        start = time.monotonic()
        try:
            return load(url, **options)
        finally:
            times.append((start, time.monotonic()))

    monkeypatch.setattr(client, "tile_reply", timed)
    download = job.make(rest=20)
    download.start(Plan(job.plan.tiles[:5]), job.settings)
    ended(download)
    assert len(times) == 5
    gaps = [after[0] - before[1] for before, after in zip(times, times[1:], strict=False)]
    assert min(gaps) >= 0.019
    assert module.REST >= 100


def test_delete_with_a_way_back(job, client):
    download = job.make()
    download.start(Plan(job.plan.tiles[:3]), job.settings)
    ended(download)
    record, size = download.record, job.storage.size()
    job.storage.set_aside()
    assert job.storage.size() == 0 and job.storage.load() == Record()
    client.levels()  # read again meanwhile
    job.storage.restore(record)
    assert job.storage.size() == size and job.storage.load() == record
    job.storage.set_aside()
    job.storage.drop()
    assert [path.name for path in client.folder.iterdir()] == ["offline.json"]


@pytest.mark.parametrize("content", ["no", '{"account": {"started": "x"}}', '{"account": []}'])
def test_a_damaged_record_counts_as_none(client, content):
    client.folder.mkdir(parents=True, exist_ok=True)
    (client.folder / "offline.json").write_text(content)
    assert Storage(client).load() == Record()
