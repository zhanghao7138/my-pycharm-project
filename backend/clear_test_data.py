"""安全清空测试数据（绝不碰正式库）。

原理：先 GET /health 确认目标服务 environment=test 且 reset_enabled=true，
只有两项都满足才允许 POST /api/reset。默认指向测试服务 8001 端口。

用法：
    python clear_test_data.py                    # 交互确认
    python clear_test_data.py --yes              # 脚本/自动化直接确认
    python clear_test_data.py --base http://127.0.0.1:8001
"""

import argparse

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="清空个人日常工作台的测试数据")
    parser.add_argument(
        "--base",
        default="http://127.0.0.1:8001",
        help="测试服务地址，默认 http://127.0.0.1:8001",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="跳过交互确认（仅在确认目标是测试服务后使用）",
    )
    args = parser.parse_args()

    with httpx.Client(base_url=args.base, timeout=10) as client:
        try:
            health = client.get("/health").json()
        except Exception as exc:  # noqa: BLE001 - 这里需要给出明确中文提示
            raise SystemExit(f"无法连接测试服务 {args.base}：{exc}") from exc

        # 关键安全检查：环境不对就直接退出，连 POST 都不会发出
        if health.get("environment") != "test":
            raise SystemExit(
                f"拒绝清空：目标服务环境为 {health.get('environment')!r}，不是 test。"
                "请确认测试服务已用 run_test_server.py 启动在 8001 端口。"
            )
        if not health.get("reset_enabled"):
            raise SystemExit(
                "拒绝清空：目标服务未开启 reset。"
                "请检查 .env.test 是否设置 ALLOW_RESET=true 并重启测试服务。"
            )

        print(f"目标环境: {health['environment']} / 数据库类型: {health.get('database')}")
        if not args.yes:
            answer = input("确认清空【测试数据】？输入 yes 继续：")
            if answer.strip().lower() != "yes":
                raise SystemExit("已取消，未做任何修改。")

        response = client.post("/api/reset")
        if response.status_code != 204:
            raise SystemExit(f"清空失败：HTTP {response.status_code} {response.text}")

        boot = client.get("/api/bootstrap").json()
        counts = {
            key: len(boot.get(key, []))
            for key in ("tasks", "schedules", "goals", "memos", "projects")
        }
        print("测试数据已清空。当前各模块条数：" + "，".join(
            f"{key}={value}" for key, value in counts.items()
        ))
        print("正式库（8000 端口）未被访问，数据不受影响。")


if __name__ == "__main__":
    main()
