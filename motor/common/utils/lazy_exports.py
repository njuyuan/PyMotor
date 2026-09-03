# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""PEP 562 lazy re-exports for package ``__init__`` modules.

A package that eagerly re-exports every submodule forces ``import pkg.a`` to also
load ``pkg.b`` and ``pkg.c``. Binding ``__getattr__ = lazy_getattr(__name__, {...})``
instead resolves each public name on first access and caches it on the module, so
importing one submodule no longer drags in its siblings.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from importlib import import_module

# public name -> (module path, attribute name inside that module)
LazyExports = dict[str, tuple[str, str]]


def lazy_getattr(package_name: str, exports: LazyExports) -> Callable[[str], object]:
    """Build a module-level ``__getattr__`` that imports ``exports`` on demand."""

    def __getattr__(name: str) -> object:
        target = exports.get(name)
        if target is None:
            # Plain AttributeError keeps ``hasattr`` / ``getattr(default)`` semantics intact.
            raise AttributeError(f"module {package_name!r} has no attribute {name!r}")
        module_name, attribute = target
        value = getattr(import_module(module_name), attribute)
        # Cache on the package so later lookups (and ``patch``) bypass ``__getattr__``.
        setattr(sys.modules[package_name], name, value)
        return value

    return __getattr__
