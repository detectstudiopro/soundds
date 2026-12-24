"""Codi TV: crear, pendent, aprovar, consumir un sol cop."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import servidor as s  # noqa: E402


def test_codi_tv():
    codi, ident = s._codi_tv_crear()
    assert len(codi) == 6 and codi.isdigit()
    assert s._codi_tv_estat(ident) == ""  # pendent
    assert not s._codi_tv_aprova("000000" if codi != "000000" else "111111", 7)
    assert s._codi_tv_aprova(codi, 7)
    assert not s._codi_tv_aprova(codi, 8)  # ja aprovat
    assert s._codi_tv_estat(ident) == 7
    assert s._codi_tv_estat(ident) is None  # un sol ús


if __name__ == "__main__":
    test_codi_tv()
    print("codi TV ok")
