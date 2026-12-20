from music_genre_sorter.discogs519_labels import DISCOGS519_LABELS
from music_genre_sorter.mapper import (
    BUCKETS,
    ELECTRONIC_STYLE_TO_BUCKET,
    OTHER_BUCKET,
    choose_bucket,
    electronic_labels,
    map_label,
    validate_mapping,
)


def test_discogs_label_count() -> None:
    assert len(DISCOGS519_LABELS) == 519
    assert len(electronic_labels()) == 119


def test_mapping_covers_every_electronic_style() -> None:
    validate_mapping()
    styles = {label.split("---", 1)[1] for label in electronic_labels()}
    assert styles == set(ELECTRONIC_STYLE_TO_BUCKET)


def test_direct_bucket_names() -> None:
    assert map_label("Electronic---Deep House") == "Deep House"
    assert map_label("Electronic---Drum n Bass") == "Drum & Bass"
    assert map_label("Electronic---Trip Hop") == "Trip-Hop"
    assert map_label("Electronic---Psy-Trance") == "Psy-Trance"
    assert map_label("Electronic---UK Garage") == "UK Garage"


def test_nearest_bucket_aliases() -> None:
    assert map_label("Electronic---Schranz") == "Hard Techno"
    assert map_label("Electronic---Minimal") == "Minimal Techno"
    assert map_label("Electronic---Tropical House") == "House"


def test_unmapped_and_non_electronic_labels_go_to_other() -> None:
    assert map_label("Electronic---Grime") == OTHER_BUCKET
    assert map_label("Rock---Hardcore") is None
    assert map_label("Jazz---Fusion") is None


def test_cross_genre_aliases() -> None:
    assert map_label("Funk / Soul---Disco") == "Disco"
    assert map_label("Hip Hop---Electro") == "Electro"
    assert map_label("Hip Hop---Trip Hop") == "Trip-Hop"


def test_choose_bucket_uses_highest_score() -> None:
    ranked = [
        ("Electronic---Techno", 0.81),
        ("Electronic---House", 0.40),
    ]
    decision = choose_bucket(ranked, threshold=0.3)
    assert decision.bucket == "Techno"
    assert decision.reason == "mapped"
    assert decision.low_confidence is False


def test_choose_bucket_threshold_sends_to_other() -> None:
    ranked = [("Electronic---Techno", 0.29)]
    decision = choose_bucket(ranked, threshold=0.3)
    assert decision.bucket == OTHER_BUCKET
    assert decision.reason == "below_threshold"
    assert decision.low_confidence is True


def test_choose_bucket_unmapped_label_sends_to_other() -> None:
    ranked = [("Rock---Techno", 0.99)]
    decision = choose_bucket(ranked, threshold=0.3)
    assert decision.bucket == OTHER_BUCKET
    assert decision.reason == "unmapped_label"


def test_all_mapped_buckets_are_known() -> None:
    known = set(BUCKETS)
    assert OTHER_BUCKET in known
    for bucket in ELECTRONIC_STYLE_TO_BUCKET.values():
        assert bucket in known
