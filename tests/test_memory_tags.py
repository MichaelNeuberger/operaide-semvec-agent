"""extract_tags must pull category tags but ignore pure-digit/junk bracket tokens."""
from runner.memory import SemvecMemory


def test_extract_tags_basic():
    assert SemvecMemory.extract_tags("[AUTH] x [PAGE] y [A11Y] z") == ["AUTH", "PAGE", "A11Y"]


def test_extract_tags_ignores_pure_digits():
    # semvec context can contain tokens like [9999] / [1.00] — not categories
    assert "9999" not in SemvecMemory.extract_tags("[9999] junk [DATA] real")
    assert SemvecMemory.extract_tags("[9999] junk [DATA] real") == ["DATA"]
