from jinjarope import inspectfilters


class A: ...


class B(A): ...


class C(A): ...


class D(B, C): ...


def test_classes_are_listed_once():
    assert inspectfilters.list_subclasses(A) == [D, B, C]
    assert inspectfilters.list_baseclasses(D) == [object, A, B, C]


def test_changing_the_list_does_not_change_the_cache():
    inspectfilters.list_subclasses(A).clear()
    inspectfilters.list_baseclasses(D).clear()
    assert inspectfilters.list_subclasses(A, recursive=False) == [B, C]
    assert inspectfilters.list_subclasses(A) == [D, B, C]
    assert inspectfilters.list_baseclasses(D) == [object, A, B, C]
