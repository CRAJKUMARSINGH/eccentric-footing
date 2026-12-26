def test_every_finding_carries_a_clause():
    for f in check_knee(KNEE):
        assert f.clause and f.clause.startswith("IS800 ")


def test_a_finding_without_a_clause_raises():
    with pytest.raises(ValueError):
        Finding("bolt_shear", True, 1.0, 2.0, "")


def test_shear_is_not_split_evenly():
    """The outer bolt carries more than the mean — the eccentric group."""
    forces = group_forces([(0, 0), (0, 60), (0, 120)], shear_kN=30.0,
                          moment_kNm=45.0)
    mags = [math.hypot(*f) for f in forces]
    assert max(mags) > 30.0 / 3.0 * 1.2


def test_block_shear_deducts_every_hole_on_the_path():
    bolts = [(0, 0), (0, 60), (60, 0), (60, 60)]
    got = net_path_length(bolts, edge_y=0.0, pitch=60.0, gauge=60.0, diameter=16.0)
    assert got == pytest.approx(60.0 - 2 * 18.0)      # §1


def test_the_samples_pass():
    for sample in SAMPLES:
        assert all(f.ok for f in check_knee(load_knee(sample)))
