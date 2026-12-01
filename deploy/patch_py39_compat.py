"""Python 3.9 兼容补丁（在服务器上执行）。

修复四类问题：
  1. datetime.UTC（Python 3.11+ 才有）-> timezone.utc（3.9 即可用）
  2. 使用 X | None 联合注解的模块缺少 from __future__ import annotations
  3. SQLAlchemy 的 Mapped[X | None] -> Mapped[Optional[X]]
  4. Pydantic/FastAPI 会 eval 字符串注解，X | None 在 3.9 仍失败 -> Optional[X]

用法（推荐在 backend 目录下执行，脚本自动定位 app）：
    cd /opt/workbench/backend
    python3 /opt/workbench/deploy/patch_py39_compat.py

也可显式指定 backend 目录：
    python3 patch_py39_compat.py /opt/workbench/backend

特性：幂等（可重复执行）、执行前自动备份 app 目录到 <backend>/app_bak_<时间戳>。
"""

from __future__ import annotations

import datetime as _dt
import pathlib
import re
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
# 优先用命令行参数；否则从当前工作目录/脚本位置探测 backend
if len(sys.argv) > 1:
    BACKEND = pathlib.Path(sys.argv[1]).expanduser().resolve()
elif (pathlib.Path.cwd() / "app").is_dir():
    BACKEND = pathlib.Path.cwd()
elif (HERE / "app").is_dir():
    BACKEND = HERE
elif (HERE.parent / "backend" / "app").is_dir():
    BACKEND = HERE.parent / "backend"
else:
    raise SystemExit("找不到 backend/app 目录，请在 backend 目录下执行，或把 backend 路径作为参数传入")

APP = BACKEND / "app"
stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
backup = BACKEND / f"app_bak_{stamp}"
shutil.copytree(APP, backup)
print(f"[备份] 原 app 目录已备份到 {backup}")

UTC_REPLACEMENTS: dict[str, list[tuple[str, str]]] = {
    "models/entities.py": [
        ("from datetime import UTC, date, datetime", "from datetime import date, datetime, timezone"),
        ("datetime.now(UTC)", "datetime.now(timezone.utc)"),
    ],
    "core/logging_conf.py": [
        ("from datetime import UTC, datetime", "from datetime import datetime, timezone"),
        ("datetime.now(UTC)", "datetime.now(timezone.utc)"),
    ],
    "services/workbench_service.py": [
        (
            "from datetime import UTC, date, datetime, timedelta",
            "from datetime import date, datetime, timedelta, timezone",
        ),
        ("tzinfo=UTC", "tzinfo=timezone.utc"),
    ],
}

changed = 0
for rel, pairs in UTC_REPLACEMENTS.items():
    path = APP / rel
    if not path.exists():
        print(f"[跳过] 找不到 {path}")
        continue
    text = path.read_text(encoding="utf-8")
    patched = text
    for old, new in pairs:
        patched = patched.replace(old, new)
    if patched != text:
        path.write_text(patched, encoding="utf-8")
        changed += 1
        print(f"[修复 UTC] {rel}")

FUTURE_LINE = "from __future__ import annotations\n\n"
NEED_FUTURE = [
    "models/entities.py",
    "api/deps.py",
    "api/routes.py",
    "core/errors.py",
    "schemas/dto.py",
    "repositories/base.py",
    "repositories/items.py",
    "services/workbench_service.py",
]

for rel in NEED_FUTURE:
    path = APP / rel
    if not path.exists():
        print(f"[跳过] 找不到 {path}")
        continue
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    if any("from __future__ import annotations" in line for line in lines):
        continue
    insert_at = 0
    if lines and lines[0].lstrip().startswith(('"""', "'''")):
        quote = lines[0].lstrip()[:3]
        if lines[0].count(quote) >= 2:
            insert_at = 1  # 单行 docstring
        else:
            for i in range(1, len(lines)):
                if quote in lines[i]:
                    insert_at = i + 1
                    break
    lines.insert(insert_at, FUTURE_LINE)
    path.write_text("".join(lines), encoding="utf-8")
    changed += 1
    print(f"[加 future] {rel}")

# 3) SQLAlchemy 的 Mapped[X | None] 在 3.9 上即使有 future 也会被 eval 报错，
#    必须改为 Mapped[Optional[X]]，并确保导入 Optional。
MAPPED_OPTIONAL = re.compile(r"Mapped\[([\w.]+)\s*\|\s*None\]")
for path in APP.rglob("*.py"):
    text = path.read_text(encoding="utf-8")
    if not MAPPED_OPTIONAL.search(text):
        continue
    patched = MAPPED_OPTIONAL.sub(r"Mapped[Optional[\1]]", text)
    # 确保 from typing import ... Optional
    if "from typing import Optional" not in patched:
        if re.search(r"^from typing import ", patched, re.M):
            patched = re.sub(
                r"^from typing import (.+)$",
                lambda m: f"from typing import {m.group(1)}, Optional",
                patched,
                count=1,
                flags=re.M,
            )
        else:
            # 插到 future import 行之后（若无则插到 docstring 之后）
            fm = re.search(r"^from __future__ import annotations\n", patched, re.M)
            if fm:
                patched = patched[: fm.end()] + "from typing import Optional\n" + patched[fm.end() :]
            else:
                first = patched.find("\n")
                patched = patched[: first + 1] + "from typing import Optional\n" + patched[first + 1 :]
    path.write_text(patched, encoding="utf-8")
    changed += 1
    print(f"[修复 Mapped Optional] {path.relative_to(APP)}")

# 4) Pydantic v2 / FastAPI 在 3.9 上会主动 eval 注解字符串，
#    from __future__ import annotations 并不能阻止，X | None 仍报错：
#    TypeError: Unable to evaluate type annotation 'str | None'
#    统一改成 Optional[X]（Python 3.9 原生支持）。
UNION_NONE = re.compile(r"(?<![\w.])(\w+(?:\.\w+)?)\s*\|\s*None\b")
for path in APP.rglob("*.py"):
    text = path.read_text(encoding="utf-8")
    patched = UNION_NONE.sub(r"Optional[\1]", text)
    if patched == text:
        continue
    if "from typing import Optional" not in patched:
        if re.search(r"^from typing import ", patched, re.M):
            patched = re.sub(
                r"^from typing import (.+)$",
                lambda m: f"from typing import {m.group(1)}, Optional",
                patched,
                count=1,
                flags=re.M,
            )
        else:
            fm = re.search(r"^from __future__ import annotations\n", patched, re.M)
            if fm:
                patched = patched[: fm.end()] + "from typing import Optional\n" + patched[fm.end() :]
            else:
                first = patched.find("\n")
                patched = patched[: first + 1] + "from typing import Optional\n" + patched[first + 1 :]
    path.write_text(patched, encoding="utf-8")
    changed += 1
    print(f"[修复 Optional 注解] {path.relative_to(APP)}")

print(f"[完成] 共修改 {changed} 个文件；若为 0 说明代码已是 Python 3.9 兼容版本")
