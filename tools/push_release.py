# -*- coding: utf-8 -*-
"""一键提交并推送（含打 tag / 移动 tag）

用途：把「提交 → 推送 → 打 tag → 推 tag」这几步固定成一个可复用命令，
避免每次手动复制长命令、也避免漏推 tag 或忘了移动旧 tag。

用法（在仓库根目录执行）：

    # 只提交并推送主分支（不带 tag）
    python tools/push_release.py -m "docs: 记录验证结果"

    # 提交并打新 tag（版本号取自 version.py）
    python tools/push_release.py -m "release: v2.26.47" --tag

    # 已推送但需要把 tag 指到新提交（发布失败后修复重试）
    python tools/push_release.py --retag

    # 预览将要做什么，不写任何东西
    python tools/push_release.py --tag --dry-run

安全设计：
  * 默认先跑 check_version / check_workflow_gates / ruff check，失败即停；
  * 暂存后打印文件清单，要求确认（--yes 跳过）；
  * push 失败自动重试（网络抖动常见）；
  * 移动 tag 必须显式 --retag，避免误删已发布版本。
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CmdError(RuntimeError):
    pass


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """执行命令并返回结果（文本模式）。"""
    proc = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise CmdError(
            "命令失败（%d）：%s\n%s\n%s"
            % (proc.returncode, " ".join(args), proc.stdout.strip(), proc.stderr.strip())
        )
    return proc


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return run(["git", *args], check=check)


def read_version() -> str:
    text = open(os.path.join(ROOT, "version.py"), encoding="utf-8").read()
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not m:
        raise CmdError("version.py 中找不到 __version__")
    return m.group(1)


def message_version(message: str) -> str | None:
    """从提交信息里提取版本号。

    只认两类写法，避免把普通数字误判成版本：
      * `release: v2.27.0` / `release: 2.27.0`
      * 任意位置带 v 前缀的 `v2.27.0`
    """
    text = message or ""
    m = re.search(r"release:\s*v?(\d+\.\d+\.\d+)", text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"\bv(\d+\.\d+\.\d+)\b", text)
    return m.group(1) if m else None


def check_message_version(message: str, version: str) -> None:
    """提交信息里写了版本号时，必须与 version.py 一致。

    防止「消息写 release: v2.27.0，但忘记改 version.py」导致 tag 打在旧版本上。
    """
    stated = message_version(message)
    if stated and stated != version:
        raise CmdError(
            "提交信息里的版本 %s 与 version.py 的 %s 不一致。\n"
            "请先把 version.py / VERSION / installer.iss / README 升到 %s 再发版。"
            % (stated, version, stated)
        )


def repo_slug() -> str:
    url = git("remote", "get-url", "origin").stdout.strip()
    if url.startswith("git@"):
        slug = url.split(":", 1)[1]
    else:
        slug = "/".join(url.rstrip("/").split("/")[-2:])
    return slug[:-4] if slug.endswith(".git") else slug


def preflight(skip: bool) -> None:
    if skip:
        print("[push] 跳过预检（--skip-checks）")
        return
    checks = [
        ("版本一致", [sys.executable, "-m", "tools.check_version"]),
        ("CI 纪律门禁", [sys.executable, "tools/check_workflow_gates.py"]),
        ("ruff", [sys.executable, "-m", "ruff", "check", "--no-cache", "."]),
    ]
    for name, cmd in checks:
        print("[push] 预检：%s ..." % name, flush=True)
        proc = run(cmd, check=False)
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr)
            raise CmdError("预检失败：%s（用 --skip-checks 可跳过，但不建议）" % name)
    print("[push] 预检通过")


def pending_files() -> list[str]:
    out = git("status", "--porcelain").stdout
    return [line for line in out.splitlines() if line.strip()]


def stage_all(dry_run: bool) -> list[str]:
    if dry_run:
        out = git("status", "--porcelain").stdout
        return [line[3:] if len(line) > 3 else line for line in out.splitlines() if line.strip()]
    git("add", "-A", "--", ".")
    staged = git("diff", "--cached", "--name-status").stdout.strip()
    return [line for line in staged.splitlines() if line.strip()]


def confirm(files: list[str], assume_yes: bool) -> bool:
    if not files:
        return True
    print("\n[push] 将提交以下 %d 个文件：" % len(files))
    for line in files:
        print("   ", line)
    if assume_yes:
        return True
    try:
        answer = input("\n确认提交并推送？[y/N] ").strip().lower()
    except EOFError:
        answer = ""
    return answer in ("y", "yes")


def commit(message: str, body: str, dry_run: bool) -> bool:
    args = ["commit", "-m", message]
    if body:
        args += ["-m", body]
    if dry_run:
        print("[push] 将执行：git %s" % " ".join(args))
        return True
    proc = git(*args, check=False)
    print(proc.stdout.strip() or proc.stderr.strip())
    return proc.returncode == 0


def push_main(dry_run: bool, retries: int = 3) -> None:
    if dry_run:
        print("[push] 将执行：git push origin main")
        return
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "main"
    for attempt in range(1, retries + 1):
        proc = git("push", "origin", "%s:%s" % (branch, branch), check=False)
        if proc.returncode == 0:
            print(proc.stderr.strip() or proc.stdout.strip())
            return
        print("[push] 推送失败（第 %d 次）：%s" % (attempt, proc.stderr.strip().splitlines()[-1:]))
        if attempt < retries:
            wait = 5 * attempt
            print("[push] %d 秒后重试..." % wait)
            time.sleep(wait)
    raise CmdError("git push 连续失败 %d 次，请检查网络/VPN" % retries)


def tag_sha(tag: str, remote: bool = False) -> str:
    if remote:
        proc = git("ls-remote", "--tags", "origin", tag, check=False)
        line = (proc.stdout or "").strip().splitlines()
        return line[0].split()[0] if line else ""
    proc = git("rev-parse", "-q", "--verify", "refs/tags/" + tag, check=False)
    return proc.stdout.strip()


def validate_tag_request(tag: str, move: bool) -> None:
    """提交前先确认 tag 是否允许创建/移动，避免推完 main 才发现 tag 冲突。"""
    remote = tag_sha(tag, remote=True)
    if not remote:
        return
    if not move:
        raise CmdError(
            "远端已存在 tag %s（%s）。\n"
            "如果要把它移到本次提交请加 --retag；如果这次发布不需要 tag，去掉 --tag。"
            % (tag, remote[:8])
        )


def handle_tag(tag: str, move: bool, dry_run: bool) -> None:
    local = tag_sha(tag)
    remote = tag_sha(tag, remote=True)
    head = git("rev-parse", "HEAD").stdout.strip()

    if local == head and remote == head:
        print("[push] tag %s 已指向当前提交，无需操作" % tag)
        return

    if remote and remote != head and not move:
        raise CmdError(
            "远端已存在 tag %s（指向 %s），与当前提交 %s 不同。\n"
            "确认要移动请加 --retag（发布失败重试时才这样做）。" % (tag, remote[:8], head[:8])
        )

    if move and remote and remote != head:
        print(
            "[push] 警告：将把 tag %s 从 %s 移到 %s，这会重新触发该版本的发布流水线。"
            % (tag, remote[:8], head[:8])
        )

    actions = []
    if remote and remote != head:
        actions.append(["push", "origin", ":refs/tags/" + tag])
    if local:
        actions.append(["tag", "-d", tag])
    actions.append(["tag", tag])
    actions.append(["push", "origin", tag])

    for args in actions:
        if dry_run:
            print("[push] 将执行：git %s" % " ".join(args))
        else:
            git(*args)
    if not dry_run:
        print("[push] tag %s → %s（已推送）" % (tag, head[:8]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="一键提交并推送（可选打 tag）")
    ap.add_argument("-m", "--message", default="", help="提交标题")
    ap.add_argument("-b", "--body", default="", help="提交正文（可选）")
    ap.add_argument("--tag", action="store_true", help="推送后创建并推送 v<version> tag")
    ap.add_argument("--retag", action="store_true", help="移动已存在的 tag 到当前提交")
    ap.add_argument("-y", "--yes", action="store_true", help="跳过确认")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不写任何内容")
    ap.add_argument("--skip-checks", action="store_true", help="跳过预检（不推荐）")
    ap.add_argument("--no-push", action="store_true", help="只提交，不推送")
    args = ap.parse_args(argv)

    version = read_version()
    tag = "v" + version
    slug = repo_slug()

    print("[push] 仓库：%s" % slug)
    print("[push] 当前版本：%s" % version)

    preflight(args.skip_checks)
    check_message_version(args.message, version)
    if args.tag or args.retag:
        if not args.dry_run:
            validate_tag_request(tag, args.retag)
            if args.retag:
                remote = tag_sha(tag, remote=True)
                head = git("rev-parse", "HEAD").stdout.strip()
                if remote and remote != head and not args.yes:
                    print(
                        "[push] 注意：tag %s 当前指向 %s，将移动到 %s，"
                        "并重新触发该版本的发布流水线。" % (tag, remote[:8], head[:8])
                    )
                    try:
                        answer = input("确认移动 tag？[y/N] ").strip().lower()
                    except EOFError:
                        answer = ""
                    if answer not in ("y", "yes"):
                        print("[push] 已取消")
                        return 1
        else:
            print("[push] 计划 tag：%s（移动=%s）" % (tag, args.retag))

    files = pending_files()
    if not files and not (args.tag or args.retag) and not args.no_push:
        print("[push] 没有待提交的改动")
        return 0

    if files:
        staged = stage_all(args.dry_run)
        if not confirm(staged, args.yes):
            print("[push] 已取消")
            return 1
        if args.dry_run:
            print("[push] 将执行：git commit -m %r" % (args.message or "chore: update"))
        else:
            message = args.message or ("chore: 更新至 %s" % version)
            if not commit(message, args.body, args.dry_run):
                return 1

    if args.no_push:
        print("[push] 已提交（--no-push），未推送")
        return 0

    push_main(args.dry_run)

    if args.tag or args.retag:
        handle_tag(tag, args.retag, args.dry_run)

    if not args.dry_run:
        print("\n[push] 完成")
        print("[push] 发布流水线：https://github.com/%s/actions" % slug)
        if args.tag or args.retag:
            print(
                "[push] 查看本次 tag 的 Release：https://github.com/%s/releases/tag/%s"
                % (slug, tag)
            )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CmdError as exc:
        print("[push] 错误：%s" % exc, file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        print("[push] 已中断", file=sys.stderr)
        sys.exit(130)
