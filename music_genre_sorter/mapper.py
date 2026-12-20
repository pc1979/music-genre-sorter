"""Map Discogs style labels to electronic subgenre buckets."""

from __future__ import annotations

from dataclasses import dataclass

from music_genre_sorter.discogs519_labels import DISCOGS519_LABELS

OTHER_BUCKET = "Other"
DEFAULT_THRESHOLD = 0.3

# Destination folder names. Keep these identical to the user-facing bucket labels.
BUCKETS: tuple[str, ...] = (
    # House family
    "House",
    "Deep House",
    "Tech House",
    "Progressive House",
    "Electro House",
    "Acid House",
    "Garage House",
    "Euro House",
    "Tribal House",
    "Minimal House",
    # Techno family
    "Techno",
    "Acid Techno",
    "Dub Techno",
    "Minimal Techno",
    "Hard Techno",
    "Deep Techno",
    "Industrial Techno",
    # Electro / Breaks family
    "Electro",
    "Electroclash",
    "Breakbeat",
    "Breaks",
    "Big Beat",
    "Progressive Breaks",
    "Broken Beat",
    # Bass / UK family
    "Drum & Bass",
    "Jungle",
    "Dubstep",
    "UK Garage",
    "Speed Garage",
    "Bassline",
    # Trance family
    "Trance",
    "Progressive Trance",
    "Tech Trance",
    "Psy-Trance",
    "Goa Trance",
    "Hard Trance",
    # Ambient / Down tempo family
    "Ambient",
    "Dark Ambient",
    "Drone",
    "Downtempo",
    "Trip-Hop",
    "IDM",
    "Experimental",
    "Glitch",
    # Hardcore / Hard Dance family
    "Hardcore",
    "Gabber",
    "Hardstyle",
    "Happy Hardcore",
    "Speedcore",
    # Other electronic
    "Synthwave",
    "Vaporwave",
    "Chiptune",
    "Disco",
    "Nu-Disco",
    "EBM",
    "Industrial",
    "New Beat",
    "New Wave",
    "Eurodance",
    "Eurobeat",
    "Freestyle",
    OTHER_BUCKET,
)

BUCKET_SET = frozenset(BUCKETS)

# Every Electronic--- style from the official 519-label Discogs taxonomy.
# Styles that are electronic but have no dedicated bucket map to the closest
# bucket, or to Other when no close match exists.
ELECTRONIC_STYLE_TO_BUCKET: dict[str, str] = {
    "Abstract": "Experimental",
    "Acid": "Acid House",
    "Acid House": "Acid House",
    "Acid Jazz": OTHER_BUCKET,
    "Ambient": "Ambient",
    "Baltimore Club": "Breaks",
    "Bassline": "Bassline",
    "Beatdown": "Hardcore",
    "Berlin-School": "Ambient",
    "Big Beat": "Big Beat",
    "Bleep": "Techno",
    "Breakbeat": "Breakbeat",
    "Breakcore": "Hardcore",
    "Breaks": "Breaks",
    "Broken Beat": "Broken Beat",
    "Chillwave": "Synthwave",
    "Chiptune": "Chiptune",
    "Dance-pop": OTHER_BUCKET,
    "Dark Ambient": "Dark Ambient",
    "Darkwave": "New Wave",
    "Deep House": "Deep House",
    "Deep Techno": "Deep Techno",
    "Disco": "Disco",
    "Disco Polo": OTHER_BUCKET,
    "Donk": OTHER_BUCKET,
    "Doomcore": "Hardcore",
    "Downtempo": "Downtempo",
    "Drone": "Drone",
    "Drum n Bass": "Drum & Bass",
    "Dub": "Dub Techno",
    "Dub Techno": "Dub Techno",
    "Dubstep": "Dubstep",
    "Dungeon Synth": "Dark Ambient",
    "EBM": "EBM",
    "Electro": "Electro",
    "Electro House": "Electro House",
    "Electroacoustic": "Experimental",
    "Electroclash": "Electroclash",
    "Euro House": "Euro House",
    "Euro-Disco": "Disco",
    "Eurobeat": "Eurobeat",
    "Eurodance": "Eurodance",
    "Experimental": "Experimental",
    "Footwork": OTHER_BUCKET,
    "Freestyle": "Freestyle",
    "Future Jazz": "Downtempo",
    "Gabber": "Gabber",
    "Garage House": "Garage House",
    "Ghetto": "House",
    "Ghetto House": "House",
    "Ghettotech": "Tech House",
    "Glitch": "Glitch",
    "Glitch Hop": "Glitch",
    "Goa Trance": "Goa Trance",
    "Grime": OTHER_BUCKET,
    "Halftime": "Drum & Bass",
    "Hands Up": "Eurodance",
    "Happy Hardcore": "Happy Hardcore",
    "Hard Beat": "Hardcore",
    "Hard House": "House",
    "Hard Techno": "Hard Techno",
    "Hard Trance": "Hard Trance",
    "Hardcore": "Hardcore",
    "Hardstyle": "Hardstyle",
    "Harsh Noise Wall": "Experimental",
    "Hi NRG": "Disco",
    "Hip Hop": OTHER_BUCKET,
    "Hip-House": "House",
    "House": "House",
    "IDM": "IDM",
    "Illbient": "Dark Ambient",
    "Industrial": "Industrial",
    "Italo House": "Euro House",
    "Italo-Disco": "Disco",
    "Italodance": "Eurodance",
    "J-Core": "Happy Hardcore",
    "Jazzdance": "House",
    "Juke": OTHER_BUCKET,
    "Jumpstyle": "Hardstyle",
    "Jungle": "Jungle",
    "Latin": OTHER_BUCKET,
    "Leftfield": "Experimental",
    "Lento Violento": "Hardstyle",
    "Makina": "Hardcore",
    "Minimal": "Minimal Techno",
    "Minimal Techno": "Minimal Techno",
    "Modern Classical": OTHER_BUCKET,
    "Musique Concrète": "Experimental",
    "Neo Trance": "Trance",
    "Neofolk": OTHER_BUCKET,
    "New Age": "Ambient",
    "New Beat": "New Beat",
    "New Wave": "New Wave",
    "Noise": "Experimental",
    "Nu-Disco": "Nu-Disco",
    "Power Electronics": "Industrial",
    "Progressive Breaks": "Progressive Breaks",
    "Progressive House": "Progressive House",
    "Progressive Trance": "Progressive Trance",
    "Psy-Trance": "Psy-Trance",
    "Rhythmic Noise": "Industrial",
    "Schranz": "Hard Techno",
    "Sound Collage": "Experimental",
    "Speed Garage": "Speed Garage",
    "Speedcore": "Speedcore",
    "Synth-pop": "Synthwave",
    "Synthwave": "Synthwave",
    "Tech House": "Tech House",
    "Tech Trance": "Tech Trance",
    "Techno": "Techno",
    "Trance": "Trance",
    "Tribal": "Tribal House",
    "Tribal House": "Tribal House",
    "Trip Hop": "Trip-Hop",
    "Tropical House": "House",
    "UK Funky": "UK Garage",
    "UK Garage": "UK Garage",
    "Vaporwave": "Vaporwave",
    "Witch House": "Downtempo",
}

# Same electronic styles that Discogs also lists under another genre heading.
CROSS_GENRE_ALIASES: dict[str, str] = {
    "Funk / Soul---Disco": "Disco",
    "Hip Hop---Electro": "Electro",
    "Hip Hop---Trip Hop": "Trip-Hop",
}

# Discogs has no dedicated Acid Techno / Industrial Techno / Minimal House labels.
# These buckets still exist as destinations if a future label is added.
UNMAPPED_BUCKETS: tuple[str, ...] = ("Acid Techno", "Industrial Techno", "Minimal House")


@dataclass(frozen=True)
class MappingDecision:
    bucket: str
    reason: str
    mapped_from: str | None
    top_label: str | None
    top_score: float | None
    low_confidence: bool


def split_discogs_label(label: str) -> tuple[str, str]:
    if "---" not in label:
        return "", label
    genre, style = label.split("---", 1)
    return genre, style


def map_label(label: str | None) -> str | None:
    """Return a bucket for a Discogs label, or None if the label cannot be mapped."""
    if not label:
        return None
    if label in CROSS_GENRE_ALIASES:
        return CROSS_GENRE_ALIASES[label]
    genre, style = split_discogs_label(label)
    if genre != "Electronic":
        return None
    return ELECTRONIC_STYLE_TO_BUCKET.get(style)


def choose_bucket(
    ranked_labels: list[tuple[str, float]],
    threshold: float = DEFAULT_THRESHOLD,
) -> MappingDecision:
    """Pick a bucket from the highest-scoring Discogs label."""
    if not ranked_labels:
        return MappingDecision(
            bucket=OTHER_BUCKET,
            reason="no_predictions",
            mapped_from=None,
            top_label=None,
            top_score=None,
            low_confidence=True,
        )

    top_label, top_score = ranked_labels[0]
    mapped = map_label(top_label)
    low_confidence = top_score < threshold

    if low_confidence:
        return MappingDecision(
            bucket=OTHER_BUCKET,
            reason="below_threshold",
            mapped_from=mapped,
            top_label=top_label,
            top_score=top_score,
            low_confidence=True,
        )
    if mapped is None or mapped == OTHER_BUCKET:
        return MappingDecision(
            bucket=OTHER_BUCKET,
            reason="unmapped_label" if mapped is None else "mapped_to_other",
            mapped_from=mapped,
            top_label=top_label,
            top_score=top_score,
            low_confidence=False,
        )
    return MappingDecision(
        bucket=mapped,
        reason="mapped",
        mapped_from=mapped,
        top_label=top_label,
        top_score=top_score,
        low_confidence=False,
    )


def electronic_labels() -> list[str]:
    return [label for label in DISCOGS519_LABELS if label.startswith("Electronic---")]


def mapping_rows() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for label in electronic_labels():
        bucket = map_label(label)
        rows.append((label, bucket or OTHER_BUCKET))
    for label, bucket in CROSS_GENRE_ALIASES.items():
        rows.append((label, bucket))
    return rows


def validate_mapping() -> None:
    missing = []
    unknown_buckets = []
    for label in electronic_labels():
        style = split_discogs_label(label)[1]
        if style not in ELECTRONIC_STYLE_TO_BUCKET:
            missing.append(label)
            continue
        bucket = ELECTRONIC_STYLE_TO_BUCKET[style]
        if bucket not in BUCKET_SET:
            unknown_buckets.append((label, bucket))
    extra_styles = sorted(
        set(ELECTRONIC_STYLE_TO_BUCKET) - {split_discogs_label(label)[1] for label in electronic_labels()}
    )
    if missing or unknown_buckets or extra_styles:
        raise ValueError(
            "Incomplete Discogs mapping: "
            f"missing={missing} unknown_buckets={unknown_buckets} extra_styles={extra_styles}"
        )
    for bucket in ELECTRONIC_STYLE_TO_BUCKET.values():
        if bucket not in BUCKET_SET:
            raise ValueError(f"Unknown bucket {bucket}")
    for bucket in CROSS_GENRE_ALIASES.values():
        if bucket not in BUCKET_SET:
            raise ValueError(f"Unknown alias bucket {bucket}")
