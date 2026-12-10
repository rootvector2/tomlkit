from datetime import date
from datetime import datetime as dt
from datetime import time
from datetime import timedelta as td
from datetime import timezone as tz
from enum import Enum
from typing import Union

import pytest

import tomlkit

from tomlkit._utils import _utc
from tomlkit._utils import escape_string
from tomlkit._utils import parse_rfc3339
from tomlkit._utils import plain_str


@pytest.mark.parametrize(
    "string, expected",
    [
        ("1979-05-27T07:32:00", dt(1979, 5, 27, 7, 32, 0)),
        ("1979-05-27T07:32:00Z", dt(1979, 5, 27, 7, 32, 0, tzinfo=_utc)),
        (
            "1979-05-27T07:32:00-07:00",
            dt(1979, 5, 27, 7, 32, 0, tzinfo=tz(td(seconds=-7 * 3600), "-07:00")),
        ),
        (
            "1979-05-27T00:32:00.999999-07:00",
            dt(
                1979,
                5,
                27,
                0,
                32,
                0,
                999999,
                tzinfo=tz(td(seconds=-7 * 3600), "-07:00"),
            ),
        ),
        (
            "1979-05-27T07:32:00+05:30",
            dt(
                1979,
                5,
                27,
                7,
                32,
                0,
                tzinfo=tz(td(seconds=5 * 3600 + 30 * 60), "+05:30"),
            ),
        ),
    ],
)
def test_parse_rfc3339_datetime(string: str, expected: Union[dt, date, time]) -> None:
    assert parse_rfc3339(string) == expected


@pytest.mark.parametrize("string, expected", [("1979-05-27", date(1979, 5, 27))])
def test_parse_rfc3339_date(string: str, expected: Union[dt, date, time]) -> None:
    assert parse_rfc3339(string) == expected


@pytest.mark.parametrize(
    "string, expected",
    [("12:34:56", time(12, 34, 56)), ("12:34:56.123456", time(12, 34, 56, 123456))],
)
def test_parse_rfc3339_time(string: str, expected: Union[dt, date, time]) -> None:
    assert parse_rfc3339(string) == expected


class _Color(str, Enum):
    RED = "red"


class _Quoted(str):
    def __str__(self) -> str:
        return f'"{super().__str__()}"'


def test_escape_string_returns_plain_str() -> None:
    result = escape_string("hello")

    assert result == "hello"
    assert type(result) is str


def test_escape_string_str_subclass_stays_plain_str() -> None:
    """Issue #725: a ``str`` subclass must keep its characters, not its ``__str__``."""
    result = escape_string(_Quoted("plain"))

    assert result == "plain"
    assert type(result) is str


def test_escape_string_str_subclass_with_sequences_stays_plain_str() -> None:
    """Issue #725: the escaping branch must not leak the subclass either."""
    result = escape_string(_Quoted("a\nb"))

    assert result == "a\\nb"
    assert type(result) is str


def test_dumps_str_enum_writes_value() -> None:
    """Issue #725: ``dumps`` wrote ``"Color.RED"`` instead of ``"red"``."""
    document = tomlkit.document()
    document["color"] = _Color.RED

    assert tomlkit.dumps(document) == 'color = "red"\n'


def test_dumps_str_subclass_with_custom_str_round_trips() -> None:
    """Issue #725: the emitted document could not be re-parsed."""
    document = tomlkit.document()
    document["k"] = _Quoted("shown")

    dumped = tomlkit.dumps(document)

    assert dumped == 'k = "shown"\n'
    assert tomlkit.parse(dumped)["k"] == "shown"


class _Level(int, Enum):
    ONE = 1


class _Broken(str):
    """A ``str`` subclass whose ``__str__`` adds a line of its own."""

    def __str__(self) -> str:
        return f"{str.__str__(self)}\ninjected = 1"


class _IsoDate(date):
    def isoformat(self) -> str:
        return "not a date"


def test_plain_str_returns_the_characters_of_a_str_subclass() -> None:
    result = plain_str(_Quoted("plain"))

    assert result == "plain"
    assert type(result) is str


def test_dumps_str_enum_key_writes_value() -> None:
    """Issue #725: the key was written as ``Color.RED``, a dotted key."""
    document = tomlkit.document()
    document[_Color.RED] = 1

    dumped = tomlkit.dumps(document)

    assert dumped == "red = 1\n"
    assert tomlkit.parse(dumped) == {"red": 1}


def test_dumps_str_enum_keys_in_tables_write_values() -> None:
    """Issue #725: table headers and nested keys took the same path."""
    table = tomlkit.table()
    table[_Color.RED] = 1
    document = tomlkit.document()
    document[_Color.RED] = table

    dumped = tomlkit.dumps(document)

    assert dumped == "[red]\nred = 1\n"
    assert tomlkit.parse(dumped) == {"red": {"red": 1}}


def test_dumps_str_subclass_key_in_inline_table_round_trips() -> None:
    inline = tomlkit.inline_table()
    inline[_Broken("k")] = 1
    document = tomlkit.document()
    document["x"] = inline

    dumped = tomlkit.dumps(document)

    assert dumped == "x = {k = 1}\n"
    assert tomlkit.parse(dumped) == {"x": {"k": 1}}


def test_dumps_int_enum_writes_the_number() -> None:
    """Issue #725: ``item()`` wrote ``level = _Level.ONE``, invalid TOML."""
    document = tomlkit.document()
    document["level"] = _Level.ONE

    dumped = tomlkit.dumps(document)

    assert dumped == "level = 1\n"
    assert tomlkit.parse(dumped) == {"level": 1}


def test_integer_keeps_the_characters_of_a_str_subclass_literal() -> None:
    document = tomlkit.document()
    document["k"] = tomlkit.integer(_Broken("1_000"))

    assert tomlkit.dumps(document) == "k = 1_000\n"


def test_item_comment_from_a_str_subclass_stays_on_one_line() -> None:
    """Issue #725: validate_comment() checks the characters, not ``__str__``."""
    document = tomlkit.document()
    document["k"] = 1
    document["k"].comment(_Broken("# hi"))

    dumped = tomlkit.dumps(document)

    assert dumped == "k = 1 # hi\n"
    assert tomlkit.parse(dumped) == {"k": 1}


def test_add_line_comment_from_a_str_subclass_stays_on_one_line() -> None:
    array = tomlkit.array()
    array.add_line(1, comment=_Broken("hi"))
    array.add_line(indent="")
    document = tomlkit.document()
    document["k"] = array

    dumped = tomlkit.dumps(document)

    assert dumped == "k = [\n    1, # hi\n]\n"
    assert tomlkit.parse(dumped) == {"k": [1]}


def test_string_with_escape_false_keeps_the_characters_of_a_str_subclass() -> None:
    document = tomlkit.document()
    document["k"] = tomlkit.string(_Broken("v"), escape=False)

    dumped = tomlkit.dumps(document)

    assert dumped == 'k = "v"\n'
    assert tomlkit.parse(dumped) == {"k": "v"}


def test_string_from_a_str_subclass_keeps_its_characters_as_the_value() -> None:
    """Issue #725: the value came from ``__str__`` while the written text did not."""
    value = tomlkit.string(_Broken("v"))

    assert value.unwrap() == "v"
    assert value.as_string() == '"v"'


def test_dumps_date_subclass_writes_the_date() -> None:
    document = tomlkit.document()
    document["d"] = _IsoDate(1979, 5, 27)

    assert tomlkit.dumps(document) == "d = 1979-05-27\n"
