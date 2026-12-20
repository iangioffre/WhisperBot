"""Read the editable game list once at startup."""
from pathlib import Path
from typing import NamedTuple, Optional


class Game(NamedTuple):
    name: str
    size: Optional[int]
    mode: str
    aliases: tuple

    @property
    def keys(self):
        return (self.name.casefold(), *self.aliases)


def load_games(path):
    games = []
    seen = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            name, count, mode, *extra = [field.strip() for field in line.split("|")]
            aliases = tuple(a.strip().casefold() for a in extra[0].split(",") if a.strip()) if extra else ()
            game = Game(name, None if count.casefold() == "unlimited" else int(count), mode, aliases)
            if (not name or not mode or len(extra) > 1 or (game.size is not None and not 1 <= game.size <= 99)
                    or len(name) + len(mode) > (85 if game.size is None else 88) or seen.intersection(game.keys)):
                raise ValueError("invalid fields or duplicate game/alias")
        except ValueError as error:
            raise ValueError(f"{path}:{line_number}: {error}") from error
        games.append(game)
        seen.update(game.keys)
    if not games:
        raise ValueError(f"{path}: no games configured")
    return games


GAMES = load_games(Path(__file__).with_name("games.txt"))
LOOKUP = {key: game for game in GAMES for key in game.keys}


def suggestions(query):
    query = query.strip().casefold()
    matches = [game for game in GAMES if any(query in key for key in game.keys)]
    return sorted(matches, key=lambda game: (
        query not in game.keys, not any(key.startswith(query) for key in game.keys)
    ))[:25]
