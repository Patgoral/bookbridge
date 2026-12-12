from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.db.models import Book
from src.web import mapping_creation


@pytest.fixture
def mapping_web(monkeypatch):
    web = MagicMock()
    web._LIBRARY_AUDIO_SOURCES = ("BookLore", "BookOrbit")
    web._build_bridge_key.side_effect = lambda source, item_id: f"{source.lower()}:{item_id}"
    web._existing_mapping_access.return_value = "allow"
    web._conflicting_audio_mapping.return_value = False
    web._may_absorb_mapping.return_value = True
    web.database_service.get_book.return_value = None
    web.database_service.get_book_by_audio_source.return_value = None
    web.database_service.save_book.side_effect = lambda book: book
    web.get_kosync_id_for_ebook.return_value = "ebook-hash"
    web.get_current_user_id.return_value = None
    web.resolve_series_details.return_value = SimpleNamespace(name=None)
    web.uc.return_value.booklore_client.is_configured.return_value = False
    web.uc.return_value.storyteller_client.is_configured.return_value = False
    web.uc.return_value.bookorbit_client.get_audiobook_info.return_value = {
        "duration_seconds": 51969.0,
    }
    monkeypatch.setattr(mapping_creation, "_WEB_MODULE", web)
    monkeypatch.setattr(mapping_creation, "_link_bookfusion_ebook_source", lambda book, book_id: None)
    return web


def _create_mapping(kind, duration):
    common = dict(
        audio_source="BookOrbit", audio_source_id="47",
        audio_title="Between Two Fires", audio_duration=duration,
    )
    if kind == "library":
        return mapping_creation._create_or_update_library_audio_mapping(
            **common, audio_cover_url=None, audio_provider_book_id=None,
            audio_provider_file_id=None, ebook_filename="book.epub",
            ebook_source="BookOrbit", ebook_source_id="47", storyteller_uuid=None,
        )
    if kind == "audio_only":
        return mapping_creation._create_or_update_audio_only_mapping(**common)
    return mapping_creation._create_or_update_bookfusion_progress_mapping(
        **common, bookfusion_id="bf-47",
    )


@pytest.mark.parametrize("kind", ["library", "audio_only", "bookfusion"])
@pytest.mark.parametrize("duration", [None, 0.0])
def test_manual_bookorbit_mapping_backfills_duration(mapping_web, kind, duration):
    saved, error, _ = _create_mapping(kind, duration)

    assert error is None
    assert saved.audio_duration == 51969.0
    assert saved.duration == 51969.0
    mapping_web.uc.return_value.bookorbit_client.get_audiobook_info.assert_called_once_with("47")


@pytest.mark.parametrize("kind", ["library", "audio_only", "bookfusion"])
def test_manual_bookorbit_mapping_keeps_supplied_duration(mapping_web, kind):
    saved, error, _ = _create_mapping(kind, 3600.0)

    assert error is None
    assert saved.audio_duration == saved.duration == 3600.0
    mapping_web.uc.return_value.bookorbit_client.get_audiobook_info.assert_not_called()


@pytest.mark.parametrize("kind", ["library", "audio_only", "bookfusion"])
def test_rematching_backfills_existing_zero_duration(mapping_web, kind):
    existing = Book(abs_id="bookorbit:47", audio_source="BookOrbit", audio_source_id="47",
                    audio_duration=0.0, duration=0.0)
    mapping_web.database_service.get_book.return_value = existing

    saved, error, _ = _create_mapping(kind, 0.0)

    assert error is None
    assert saved is existing
    assert saved.audio_duration == saved.duration == 51969.0


@pytest.mark.parametrize("kind", ["library", "audio_only", "bookfusion"])
def test_manual_missing_duration_preserves_existing_value(mapping_web, kind, caplog):
    existing = Book(abs_id="bookorbit:47", audio_source="BookOrbit", audio_source_id="47",
                    audio_duration=7200.0, duration=7200.0)
    mapping_web.database_service.get_book.return_value = existing
    mapping_web.uc.return_value.bookorbit_client.get_audiobook_info.return_value = None

    saved, error, _ = _create_mapping(kind, 0.0)

    assert error is None
    assert saved.audio_duration == saved.duration == 7200.0
    assert "no usable duration" in caplog.text
