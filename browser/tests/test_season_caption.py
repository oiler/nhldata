"""The season caption above a page's results (v3.10.3)."""
from browser.filters import season_caption_text


def test_caption_names_the_season_and_dates():
    assert season_caption_text("2024", "2024-10-04", "2025-04-17") == "2024-25 \u00b7 Oct 4, 2024 to Apr 17, 2025"


def test_caption_reads_datetime_strings():
    assert season_caption_text("2023", "2023-10-10T00:00:00", "2024-04-18T00:00:00") == (
        "2023-24 \u00b7 Oct 10, 2023 to Apr 18, 2024")


def test_caption_without_dates_is_just_the_season():
    assert season_caption_text("2026", None, "2026-12-22") == "2026-27"


def test_caption_normalizes_an_unknown_season():
    assert season_caption_text("../x", None, None) == "2026-27"


def test_the_caption_comes_first_in_the_callbacks_output():
    from browser.filters import with_season_caption

    @with_season_caption
    def update(date_start, date_end, home_away, season):
        return f"tables for {season} {home_away}"

    caption, tables = update("2024-10-04", "2025-04-17", "home", "2024")
    assert caption.children == "2024-25 \u00b7 Oct 4, 2024 to Apr 17, 2025"
    assert caption.className == "season-caption"
    assert tables == "tables for 2024 home"
