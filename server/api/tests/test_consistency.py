from app.services.consistency import check, supplies


def ratings(n="medium", p="medium", k="medium"):
    return [{"key": "nitrogen", "level": n}, {"key": "phosphorus", "level": p}, {"key": "potassium", "level": k}]


def test_supplies_known_and_npk():
    assert supplies("DAP") == {"nitrogen", "phosphorus"}
    assert supplies("Urea") == {"nitrogen"}
    assert supplies("MOP") == {"potassium"}
    assert supplies("17-17-17") == {"nitrogen", "phosphorus", "potassium"}
    assert supplies("20-20") == {"nitrogen", "phosphorus"}


def test_unknown_fertilizer_is_not_guessed():
    assert supplies("TAP") == set()


def test_dap_with_high_phosphorus_is_flagged_as_excess():
    out = check(ratings(p="high"), [{"fertilizer": "DAP"}])
    assert any(w["kind"] == "excess" and "phosphorus" in w["nutrients"] for w in out)


def test_low_potassium_not_covered_by_urea_is_flagged():
    out = check(ratings(k="low"), [{"fertilizer": "Urea"}])
    assert any(w["kind"] == "uncovered" and "potassium" in w["nutrients"] for w in out)


def test_no_warning_when_consistent():
    assert check(ratings(), [{"fertilizer": "Urea"}]) == []


def test_warnings_carry_english_message():
    out = check(ratings(p="high"), [{"fertilizer": "DAP"}])
    assert all(w["message"] for w in out)
