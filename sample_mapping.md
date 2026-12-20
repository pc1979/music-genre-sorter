# Discogs label to subgenre bucket mapping

The sorter takes the highest-scoring Discogs style label from the Essentia MAEST
`genre_discogs519` model. If that score is below `--threshold` (default `0.3`),
or the label cannot be mapped, the file is placed in `Other/`.

Every `Electronic---` style from the official 519-label list is mapped below.
Styles with no dedicated bucket go to the closest bucket, or to `Other` when
no close electronic dance bucket exists.

Buckets with no dedicated Discogs 519 label: `Acid Techno`, `Industrial Techno`, `Minimal House`.

## Electronic styles

| Discogs label | Bucket |
| --- | --- |
| `Electronic---Abstract` | Experimental |
| `Electronic---Acid` | Acid House |
| `Electronic---Acid House` | Acid House |
| `Electronic---Acid Jazz` | Other |
| `Electronic---Ambient` | Ambient |
| `Electronic---Baltimore Club` | Breaks |
| `Electronic---Bassline` | Bassline |
| `Electronic---Beatdown` | Hardcore |
| `Electronic---Berlin-School` | Ambient |
| `Electronic---Big Beat` | Big Beat |
| `Electronic---Bleep` | Techno |
| `Electronic---Breakbeat` | Breakbeat |
| `Electronic---Breakcore` | Hardcore |
| `Electronic---Breaks` | Breaks |
| `Electronic---Broken Beat` | Broken Beat |
| `Electronic---Chillwave` | Synthwave |
| `Electronic---Chiptune` | Chiptune |
| `Electronic---Dance-pop` | Other |
| `Electronic---Dark Ambient` | Dark Ambient |
| `Electronic---Darkwave` | New Wave |
| `Electronic---Deep House` | Deep House |
| `Electronic---Deep Techno` | Deep Techno |
| `Electronic---Disco` | Disco |
| `Electronic---Disco Polo` | Other |
| `Electronic---Donk` | Other |
| `Electronic---Doomcore` | Hardcore |
| `Electronic---Downtempo` | Downtempo |
| `Electronic---Drone` | Drone |
| `Electronic---Drum n Bass` | Drum & Bass |
| `Electronic---Dub` | Dub Techno |
| `Electronic---Dub Techno` | Dub Techno |
| `Electronic---Dubstep` | Dubstep |
| `Electronic---Dungeon Synth` | Dark Ambient |
| `Electronic---EBM` | EBM |
| `Electronic---Electro` | Electro |
| `Electronic---Electro House` | Electro House |
| `Electronic---Electroacoustic` | Experimental |
| `Electronic---Electroclash` | Electroclash |
| `Electronic---Euro House` | Euro House |
| `Electronic---Euro-Disco` | Disco |
| `Electronic---Eurobeat` | Eurobeat |
| `Electronic---Eurodance` | Eurodance |
| `Electronic---Experimental` | Experimental |
| `Electronic---Footwork` | Other |
| `Electronic---Freestyle` | Freestyle |
| `Electronic---Future Jazz` | Downtempo |
| `Electronic---Gabber` | Gabber |
| `Electronic---Garage House` | Garage House |
| `Electronic---Ghetto` | House |
| `Electronic---Ghetto House` | House |
| `Electronic---Ghettotech` | Tech House |
| `Electronic---Glitch` | Glitch |
| `Electronic---Glitch Hop` | Glitch |
| `Electronic---Goa Trance` | Goa Trance |
| `Electronic---Grime` | Other |
| `Electronic---Halftime` | Drum & Bass |
| `Electronic---Hands Up` | Eurodance |
| `Electronic---Happy Hardcore` | Happy Hardcore |
| `Electronic---Hard Beat` | Hardcore |
| `Electronic---Hard House` | House |
| `Electronic---Hard Techno` | Hard Techno |
| `Electronic---Hard Trance` | Hard Trance |
| `Electronic---Hardcore` | Hardcore |
| `Electronic---Hardstyle` | Hardstyle |
| `Electronic---Harsh Noise Wall` | Experimental |
| `Electronic---Hi NRG` | Disco |
| `Electronic---Hip Hop` | Other |
| `Electronic---Hip-House` | House |
| `Electronic---House` | House |
| `Electronic---IDM` | IDM |
| `Electronic---Illbient` | Dark Ambient |
| `Electronic---Industrial` | Industrial |
| `Electronic---Italo House` | Euro House |
| `Electronic---Italo-Disco` | Disco |
| `Electronic---Italodance` | Eurodance |
| `Electronic---J-Core` | Happy Hardcore |
| `Electronic---Jazzdance` | House |
| `Electronic---Juke` | Other |
| `Electronic---Jumpstyle` | Hardstyle |
| `Electronic---Jungle` | Jungle |
| `Electronic---Latin` | Other |
| `Electronic---Leftfield` | Experimental |
| `Electronic---Lento Violento` | Hardstyle |
| `Electronic---Makina` | Hardcore |
| `Electronic---Minimal` | Minimal Techno |
| `Electronic---Minimal Techno` | Minimal Techno |
| `Electronic---Modern Classical` | Other |
| `Electronic---Musique Concrète` | Experimental |
| `Electronic---Neo Trance` | Trance |
| `Electronic---Neofolk` | Other |
| `Electronic---New Age` | Ambient |
| `Electronic---New Beat` | New Beat |
| `Electronic---New Wave` | New Wave |
| `Electronic---Noise` | Experimental |
| `Electronic---Nu-Disco` | Nu-Disco |
| `Electronic---Power Electronics` | Industrial |
| `Electronic---Progressive Breaks` | Progressive Breaks |
| `Electronic---Progressive House` | Progressive House |
| `Electronic---Progressive Trance` | Progressive Trance |
| `Electronic---Psy-Trance` | Psy-Trance |
| `Electronic---Rhythmic Noise` | Industrial |
| `Electronic---Schranz` | Hard Techno |
| `Electronic---Sound Collage` | Experimental |
| `Electronic---Speed Garage` | Speed Garage |
| `Electronic---Speedcore` | Speedcore |
| `Electronic---Synth-pop` | Synthwave |
| `Electronic---Synthwave` | Synthwave |
| `Electronic---Tech House` | Tech House |
| `Electronic---Tech Trance` | Tech Trance |
| `Electronic---Techno` | Techno |
| `Electronic---Trance` | Trance |
| `Electronic---Tribal` | Tribal House |
| `Electronic---Tribal House` | Tribal House |
| `Electronic---Trip Hop` | Trip-Hop |
| `Electronic---Tropical House` | House |
| `Electronic---UK Funky` | UK Garage |
| `Electronic---UK Garage` | UK Garage |
| `Electronic---Vaporwave` | Vaporwave |
| `Electronic---Witch House` | Downtempo |

## Cross-genre aliases

These labels reuse the same electronic style names under another Discogs genre.

| Discogs label | Bucket |
| --- | --- |
| `Funk / Soul---Disco` | Disco |
| `Hip Hop---Electro` | Electro |
| `Hip Hop---Trip Hop` | Trip-Hop |

## Destination buckets

- House
- Deep House
- Tech House
- Progressive House
- Electro House
- Acid House
- Garage House
- Euro House
- Tribal House
- Minimal House
- Techno
- Acid Techno
- Dub Techno
- Minimal Techno
- Hard Techno
- Deep Techno
- Industrial Techno
- Electro
- Electroclash
- Breakbeat
- Breaks
- Big Beat
- Progressive Breaks
- Broken Beat
- Drum & Bass
- Jungle
- Dubstep
- UK Garage
- Speed Garage
- Bassline
- Trance
- Progressive Trance
- Tech Trance
- Psy-Trance
- Goa Trance
- Hard Trance
- Ambient
- Dark Ambient
- Drone
- Downtempo
- Trip-Hop
- IDM
- Experimental
- Glitch
- Hardcore
- Gabber
- Hardstyle
- Happy Hardcore
- Speedcore
- Synthwave
- Vaporwave
- Chiptune
- Disco
- Nu-Disco
- EBM
- Industrial
- New Beat
- New Wave
- Eurodance
- Eurobeat
- Freestyle
- Other
