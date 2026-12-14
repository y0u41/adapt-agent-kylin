"""一键入口。

用法：
    python -m adapt_agent.cli analyze --src <源码目录> --out artifacts/<名字>
    python -m adapt_agent.cli profile --src <源码目录> --out profile.json
    python -m adapt_agent.cli adapt   --src <源码目录> --out artifacts/<名字> --yes

analyze 输出（--out 目录下）：
    repo-profile.json   源码工程感知结果
    env-snapshot.json   环境探测结果
    deps-diff.json      差异建模结果
    report.md           人读报告

adapt 输出（复赛 M1）：
    plan.json / logs/ / dist/*.deb / artifacts.json / software-profile.json / report.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .differ import build_decisions, diff, dump_decisions, dump_diff, load_kb
from .prober import dump_env, probe
from .profiler import dump_profile, profile_repo
from .analysis_report import render, write_report


def _cmd_analyze(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] 感知源码工程: {args.src}")
    profile = profile_repo(args.src)
    dump_profile(profile, out / "repo-profile.json")
    print(f"      构建系统={profile.build_system} 依赖声明={len(profile.find_packages)} "
          f"（必需 {sum(1 for d in profile.find_packages if d.required)}）")

    print("[2/5] 探测环境" + (f"（回放: {args.env}）" if args.env else ""))
    if args.env:
        env_dict = json.loads(Path(args.env).read_text(encoding="utf-8"))
        (out / "env-snapshot.json").write_text(
            json.dumps(env_dict, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        env_dict = json.loads(dump_env(probe(), out / "env-snapshot.json").read_text(encoding="utf-8"))
    if env_dict.get("warnings"):
        print("      告警: " + "；".join(env_dict["warnings"]))

    print("[3/5] 差异建模")
    kb = load_kb(Path(args.kb)) if args.kb else None
    result = diff(profile, env_dict, kb)
    dump_diff(result, out / "deps-diff.json")
    s = result.summary
    print(f"      阻塞={s['blocking']} 未知={s['unknown']} 可选={s['optional']}")

    print("[4/5] 生成决策日志")
    decisions = build_decisions(result)
    dump_decisions(decisions, out / "decision-log.jsonl")
    print(f"      五元组={len(decisions)} 条（result=pending，执行结果复赛回填）")

    print("[5/5] 生成报告")
    write_report(render(profile, result, env_dict, str(Path(args.src).resolve())), out / "report.md")

    print(f"\n完成: {(out / 'report.md').resolve()}")
    if s["install_plan"]:
        print("建议安装: sudo apt-get install -y " + " ".join(s["install_plan"]))
    return 0


def _cmd_profile(args: argparse.Namespace) -> int:
    profile = profile_repo(args.src)
    dump_profile(profile, args.out)
    print(json.dumps(profile.stats, ensure_ascii=False))
    return 0


def _cmd_adapt(args: argparse.Namespace) -> int:
    from .pipeline import AdaptOptions, run_adapt

    options = AdaptOptions(
        src=args.src,
        out=args.out,
        feature_mode=args.feature_mode,
        jobs=args.jobs,
        install_deps=not args.no_install_deps,
        dry_run=args.dry_run,
        fresh=args.fresh,
        install_deb=args.install_deb,
        verify=not args.no_verify,
        env_replay=args.env,
        kb=args.kb,
        manifest=args.manifest,
        allow_unverified=args.allow_unverified,
        extra_cmake_args=args.extra_cmake_arg or [],
        skip_install_packages=args.skip_package or [],
        no_rule_repair=args.no_rule_repair,
        extra_packages=args.extra_package or [],
        configure_timeout=args.configure_timeout,
        build_timeout=args.build_timeout,
        install_timeout=args.install_timeout,
        max_repairs=args.max_repairs,
        engine=args.engine,
    )
    return run_adapt(options)


def _cmd_bootstrap(args: argparse.Namespace) -> int:
    from .bootstrap import BootstrapOptions, run_bootstrap

    try:
        return run_bootstrap(
            BootstrapOptions(
                src=args.src,
                out=args.out,
                profile=args.profile,
                install=not args.no_install,
                check_only=args.check_only,
                ensure_swap=not args.no_swap,
                min_swap_gb=args.min_swap_gb,
                archive=args.archive,
                bundle=args.bundle,
                extra_packages=args.extra_package or [],
            )
        )
    except (RuntimeError, NotADirectoryError) as exc:
        print("bootstrap 失败: %s" % exc, file=sys.stderr)
        return 1


def _cmd_verify_env(args: argparse.Namespace) -> int:
    from .verify_env import verify_file

    result = verify_file(args.manifest, args.profile, src=args.src)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if result.get("ok") else 1


def _cmd_verify_run(args: argparse.Namespace) -> int:
    from .pipeline import run_verify_only

    return run_verify_only(args.out, install_deb=args.install_deb)


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("需要正整数：%s" % value)
    if number < 1:
        raise argparse.ArgumentTypeError("需要正整数：%s" % value)
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adapt-agent",
        description="在银河麒麟上把 C/C++ 开源软件源码适配为可安装的 .deb",
    )
    parser.add_argument("--version", action="version", version="adapt-agent %s" % __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="一键分析：感知 + 探测 + 差异 + 报告")
    p_analyze.add_argument("--src", required=True, help="源码目录")
    p_analyze.add_argument("--out", default="artifacts/analysis", help="输出目录")
    p_analyze.add_argument("--env", help="回放环境快照 JSON（不探测本机，用于离线/对比）")
    p_analyze.add_argument("--kb", help="替换依赖知识库 JSON（用于演示 unknown 分支）")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_profile = sub.add_parser("profile", help="仅做源码感知")
    p_profile.add_argument("--src", required=True)
    p_profile.add_argument("--out", default="repo-profile.json")
    p_profile.set_defaults(func=_cmd_profile)

    p_adapt = sub.add_parser("adapt", help="复赛全链路：分析 + 装依赖 + 编译 + 打包 + 画像 + 报告")
    p_adapt.add_argument("--src", required=True, help="源码目录")
    p_adapt.add_argument("--out", default="artifacts/adapt", help="产物目录")
    p_adapt.add_argument(
        "--feature-mode",
        choices=["auto", "minimal", "default", "full"],
        default="auto",
        help="特性策略：minimal 只编核心；full 打开全部特性",
    )
    p_adapt.add_argument("--yes", action="store_true", help="无人值守（默认不交互，保留参数兼容）")
    p_adapt.add_argument("--jobs", type=_positive_int, default=2, help="并行度，默认 2")
    p_adapt.add_argument("--no-install-deps", action="store_true", help="不自动 apt 安装依赖")
    p_adapt.add_argument("--dry-run", action="store_true", help="只做分析与计划，不编译")
    p_adapt.add_argument("--fresh", action="store_true", help="清空 build/stage 后重来")
    p_adapt.add_argument("--install-deb", action="store_true", help="打包后用 dpkg -i 安装冒烟")
    p_adapt.add_argument("--no-verify", action="store_true", help="跳过验证阶段")
    p_adapt.add_argument("--env", help="回放环境快照 JSON")
    p_adapt.add_argument("--kb", help="替换依赖知识库 JSON")
    p_adapt.add_argument("--manifest", help="bootstrap 生成的 env-manifest.json；缺省时自动查找 <out>/../bootstrap/")
    p_adapt.add_argument("--allow-unverified", action="store_true", help="跳过 bootstrap 门禁（仅调试用）")
    p_adapt.add_argument("--extra-cmake-arg", action="append", help="额外 CMake 参数，可重复（受控场景用）")
    p_adapt.add_argument("--skip-package", action="append", help="install 阶段跳过指定包，可重复（受控场景用）")
    p_adapt.add_argument("--no-rule-repair", action="store_true", help="禁用确定性修复，强制走 LLM 诊断（受控场景用）")
    p_adapt.add_argument("--extra-package", action="append", help="额外 apt 包，可重复")
    p_adapt.add_argument("--configure-timeout", type=_positive_int, default=300)
    p_adapt.add_argument("--build-timeout", type=_positive_int, default=7200)
    p_adapt.add_argument("--install-timeout", type=_positive_int, default=300)
    p_adapt.add_argument("--max-repairs", type=_positive_int, default=3)
    p_adapt.add_argument(
        "--engine",
        choices=["legacy", "next"],
        default="next",
        help="已废弃：现在只有一条编排路径，传入任何值都按默认方式执行",
    )
    p_adapt.set_defaults(func=_cmd_adapt)

    p_boot = sub.add_parser("bootstrap", help="环境准备与硬门禁：建 manifest、装依赖、检查头文件/命令/swap")
    p_boot.add_argument("--src", required=True, help="源码目录")
    p_boot.add_argument("--out", default="/data/work/adapt/bootstrap", help="bootstrap 输出目录")
    p_boot.add_argument("--profile", choices=["minimal", "full"], default="full", help="按哪个模式准备环境")
    p_boot.add_argument("--no-install", action="store_true", help="只检查，不安装依赖")
    p_boot.add_argument("--check-only", action="store_true", help="不装包、不造 swap，只做检查")
    p_boot.add_argument("--no-swap", action="store_true", help="不自动创建 swap")
    p_boot.add_argument("--min-swap-gb", type=int, default=4)
    p_boot.add_argument("--archive", help="源码压缩包路径（记录 sha256）")
    p_boot.add_argument("--bundle", help="工具包路径（记录 sha256）")
    p_boot.add_argument("--extra-package", action="append", help="额外 apt 包，可重复")
    p_boot.set_defaults(func=_cmd_bootstrap)

    p_verify = sub.add_parser("verify-env", help="读取 env-manifest 校验当前环境")
    p_verify.add_argument("--manifest", required=True, help="env-manifest.json")
    p_verify.add_argument("--profile", choices=["minimal", "full"], default="full")
    p_verify.add_argument("--src", help="覆盖 manifest 中的源码路径")
    p_verify.add_argument("--out", help="把结果写到 JSON 文件")
    p_verify.set_defaults(func=_cmd_verify_env)

    p_verify_run = sub.add_parser("verify", help="对已有 out 重跑验证与报告（不重新编译）")
    p_verify_run.add_argument("--out", required=True, help="已有 adapt 输出目录")
    p_verify_run.add_argument("--install-deb", action="store_true", help="重新安装 deb 做冒烟")
    p_verify_run.set_defaults(func=_cmd_verify_run)

    p_version = sub.add_parser("version", help="打印版本与已注册构建系统")
    p_version.set_defaults(func=_cmd_version)

    return parser


def _cmd_version(args: argparse.Namespace) -> int:
    from . import __version__
    from .buildsystems import supported_text

    print("adapt-agent %s" % __version__)
    print("构建系统: %s" % supported_text())
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (NotADirectoryError, FileNotFoundError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
