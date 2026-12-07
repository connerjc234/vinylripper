"""The search dialog must not destroy a worker QThread that is still running.

Each worker emits its result from inside run(), so the result slot can fire
before run() has returned. Dropping the last reference there made Qt abort
("QThread: Destroyed while thread is still running").
"""

import time

import pytest

from vinylripper.core.metadata import AlbumMetadata
from vinylripper.ui import search_dialog
from vinylripper.ui.search_dialog import SearchDialog


class _FakeClient:
    def search(self, query, page=1):
        return [], None


def _slow_return(run):
    """Keep the thread alive after it emits, widening the race to certainty."""

    def wrapped(self):
        run(self)
        time.sleep(0.3)

    return wrapped


@pytest.fixture
def dialog(qtbot, monkeypatch, tmp_path):
    monkeypatch.setenv("VINYLRIPPER_DISCOGS_TOKEN", "")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    d = SearchDialog()
    qtbot.addWidget(d)
    d._client = _FakeClient()
    return d


def test_search_result_does_not_destroy_running_thread(dialog, qtbot, monkeypatch):
    monkeypatch.setattr(
        search_dialog.SearchThread, "run", _slow_return(search_dialog.SearchThread.run)
    )
    dialog._search_input.setText("anything")
    dialog._do_search()
    thread = dialog._search_thread
    qtbot.waitUntil(lambda: dialog._search_thread is None, timeout=3000)
    assert thread.isFinished()


def test_detail_result_does_not_destroy_running_thread(dialog, qtbot, monkeypatch):
    def run(self):
        self.finished.emit(AlbumMetadata())
        time.sleep(0.3)

    monkeypatch.setattr(search_dialog.DetailThread, "run", run)
    thread = search_dialog.DetailThread(dialog._client, None)
    dialog._detail_thread = thread
    thread.finished.connect(dialog._on_detail_ready)
    thread.start()
    qtbot.waitUntil(lambda: dialog._detail_thread is None, timeout=3000)
    assert thread.isFinished()
