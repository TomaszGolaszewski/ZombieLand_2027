import numpy as np

from zombieland.units import CIVIL, SOLDER, Units


def test_ids_survive_removal_and_growth():
    units = Units()
    first = units.add(SOLDER, np.array([[1, 1], [2, 2], [3, 3], [4, 4]]))
    units.remove(first[[0, 3]])
    assert units.indices(first[[0, 3]]).tolist() == [-1, -1]
    second = units.add(CIVIL, np.full((1000, 2), 7.0))
    units.remove(second[10:990:3])

    assert units.position[units.indices(first[[1, 2]])].tolist() == [[2, 2], [3, 3]]
    left = units.id[: units.count]
    assert len(set(left.tolist())) == units.count == 2 + 1000 - len(second[10:990:3])
    np.testing.assert_array_equal(units.indices(left), np.arange(units.count))
    assert (units.type[units.indices(second[:10])] == CIVIL).all()


def test_removing_everything():
    units = Units()
    units.remove(units.add(SOLDER, np.zeros((5, 2))))
    assert units.count == 0
