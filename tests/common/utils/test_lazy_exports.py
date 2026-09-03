# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Tests for the PEP 562 lazy re-export helper."""

import sys
import types

import pytest

from motor.common.utils.lazy_exports import lazy_getattr


@pytest.fixture
def fake_package(monkeypatch):
    """A throwaway package module registered in ``sys.modules``."""
    name = "tests_lazy_exports_fake_pkg"
    module = types.ModuleType(name)
    monkeypatch.setitem(sys.modules, name, module)
    return module


def test_resolves_and_caches_on_first_access(fake_package):
    fake_package.__getattr__ = lazy_getattr(fake_package.__name__, {"OrderedDict": ("collections", "OrderedDict")})

    import collections

    assert fake_package.OrderedDict is collections.OrderedDict
    # Cached as a real attribute afterwards, so __getattr__ is no longer consulted.
    assert fake_package.__dict__["OrderedDict"] is collections.OrderedDict


def test_unknown_name_raises_attribute_error_with_module_name(fake_package):
    fake_package.__getattr__ = lazy_getattr(fake_package.__name__, {})

    with pytest.raises(AttributeError, match=fake_package.__name__):
        _ = fake_package.does_not_exist
    # ``hasattr`` relies on AttributeError, not on some other exception type.
    assert not hasattr(fake_package, "does_not_exist")


def test_target_module_is_imported_only_on_access(fake_package, monkeypatch):
    target = "tests_lazy_exports_target_mod"
    monkeypatch.delitem(sys.modules, target, raising=False)
    target_module = types.ModuleType(target)
    target_module.VALUE = 42

    fake_package.__getattr__ = lazy_getattr(fake_package.__name__, {"VALUE": (target, "VALUE")})
    assert target not in sys.modules

    monkeypatch.setitem(sys.modules, target, target_module)
    assert fake_package.VALUE == 42
