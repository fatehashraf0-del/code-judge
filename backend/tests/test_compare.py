import pytest

from app.compare import outputs_match


def test_exact_is_strict():
    assert outputs_match("1\n", "1\n", "exact")
    assert not outputs_match("1\n", "1", "exact")
    assert not outputs_match("1 \n", "1\n", "exact")


def test_ignore_trailing_whitespace():
    assert outputs_match("1 2  \n3\n\n\n", "1 2\n3", "ignore_trailing_ws")
    assert outputs_match("a\r\nb\r\n", "a\nb\n", "ignore_trailing_ws")
    assert not outputs_match("1  2\n", "1 2\n", "ignore_trailing_ws")  # inner spaces matter
    assert not outputs_match("a\nb\n", "a\n\nb\n", "ignore_trailing_ws")


def test_token_mode_ignores_all_spacing():
    assert outputs_match("1   2\n\n3", "1 2 3", "token")
    assert not outputs_match("1 2", "1 2 3", "token")


def test_float_mode():
    assert outputs_match("3.1415927", "3.1415926", "float", 1e-6)
    assert not outputs_match("3.15", "3.14", "float", 1e-6)
    assert outputs_match("1.0 abc", "1 abc", "float")
    assert not outputs_match("1.0 abd", "1 abc", "float")
    assert not outputs_match("1 2", "1", "float")
    assert not outputs_match("nan", "1", "float")


def test_empty_outputs():
    assert outputs_match("", "", "ignore_trailing_ws")
    assert outputs_match("\n\n", "", "ignore_trailing_ws")


def test_unknown_mode_is_an_error():
    with pytest.raises(ValueError):
        outputs_match("a", "a", "magic")
