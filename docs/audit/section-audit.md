def test_generated_module_is_in_sync():
    assert gate_peb.rule_p02() == []


def test_csv_integrity():
    assert gate_peb.rule_p03() == []


def test_an_unverified_new_section_fires_p01(monkeypatch, tmp_path):
    ...  # deck fixture using a designation absent from the baseline


def test_the_hold_is_deduped():
    holds = HoldStore()
    for _ in range(5):
        resolve_section("ISMB100", holds)
    assert len(holds) == 1


def test_a_verified_section_emits_no_hold():
    holds = HoldStore()
    resolve_section("ISMB200", holds)     # verified in the fixture
    assert not holds
