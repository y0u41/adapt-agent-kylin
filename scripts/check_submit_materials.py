#!/usr/bin/env python3
"""复赛提交材料检查与最终整包生成。

用法：
    py -B scripts/check_submit_materials.py         # 只检查，不写文件
    py -B scripts/check_submit_materials.py --zip   # 检查全部通过后生成最终 zip

检查项对应官方任务书与《复赛须知》：
- 可运行作品（adapt-agent-submit.zip，含 README、run.sh、skill、源码，以及原始过程证据）；
- 适配报告.pdf、统一镜像自测.pdf、答辩.pdf、答辩.pptx；
- 完整运行视频（MP4，≤15 分钟；脚本只检查存在与大小，时长需人工确认）；
- 全部材料打成一个压缩包（--zip 时生成到 dist/，文件名含赛题名、作品名、团队、联系人、电话）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 复赛须知命名：赛题名 + 作品完整名称 + 团队名称 + 联系人 + 联系电话 + 复赛材料。
# 提交目录名目前是“赛题名-团队-联系人-电话-复赛材料”，最终整包在赛题名后补上作品名。
TOPIC = "基于AI智能体的开源软件编译适配与自动化测试工具"
WORK_FULL_NAME = "Adapt-Agent"

# 作品包根目录下的必需文件（后缀匹配）
INNER_REQUIRED = {
    "README.md": "一键说明",
    "run.sh": "一键入口",
    "skill/SKILL.md": "Skill 定义",
    "src/adapt_agent/cli.py": "工具源码",
}

# 评委需要能直接核验的原始过程证据（相对作品包根目录的路径后缀）
EVIDENCE_REQUIRED = (
    "docs/runs/2026-12-14-release/kpxc/state.json",
    "docs/runs/2026-12-14-release/kpxc/verify.json",
    "docs/runs/2026-12-14-release/kpxc/software-profile.json",
    "docs/runs/2026-12-14-release/kpxc/decision-log.jsonl",
    "docs/runs/2026-12-14-release/kpxc/logs/build.log",
    "docs/runs/2026-12-14-release/kpxc/logs/package-deps.log",
    "docs/runs/2026-12-14-release/kpxc/logs/install-deb.log",
    "docs/runs/2026-12-08-m2/b-minizip-diagnose/audit/llm-calls.jsonl",
)

# 公开材料：存在 + 非空
PUBLIC_MATERIALS = (
    ("适配报告.pdf", "适配报告"),
    ("统一镜像自测.pdf", "统一镜像自测"),
    ("答辩.pdf", "答辩 PDF"),
    ("答辩.pptx", "答辩 PPT"),
)


def find_submit_dir() -> Path | None:
    dirs = sorted(path for path in ROOT.glob("*-复赛材料") if path.is_dir())
    return dirs[0] if dirs else None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def final_zip_name(submit_dir: Path) -> str:
    """按复赛须知拼最终整包文件名；提交目录已含作品名时不重复插入。"""
    base = submit_dir.name
    prefix = TOPIC + "-"
    with_work = prefix + WORK_FULL_NAME + "-"
    if base.startswith(prefix) and not base.startswith(with_work):
        base = prefix + WORK_FULL_NAME + base[len(TOPIC):]
    return base + ".zip"


def _find(names: list[str], suffix: str) -> str | None:
    for name in names:
        if name.endswith("/" + suffix):
            return name
    return None


def _check_evidence(archive: zipfile.ZipFile, names: list[str]) -> tuple[list[str], list[str]]:
    """检查原始证据是否随作品包交付，并核对关键字段。返回 (通过项, 问题项)。"""
    ok: list[str] = []
    bad: list[str] = []
    missing = [rel for rel in EVIDENCE_REQUIRED if _find(names, rel) is None]
    if missing:
        bad.append("作品 zip 缺少原始过程证据：%s" % "、".join(missing))
        return ok, bad

    def _read(rel: str) -> bytes:
        name = _find(names, rel)
        assert name is not None
        return archive.read(name)

    state = json.loads(_read(EVIDENCE_REQUIRED[0]).decode("utf-8"))
    fields = (state.get("deb") or {}).get("fields") or {}
    depends = [item for item in str(fields.get("Depends", "")).split(",") if item.strip()]
    if state.get("status") == "ok" and (state.get("deb") or {}).get("size") and len(depends) >= 10:
        ok.append(
            "发布轮证据 state.json：status=ok，.deb %s B，Depends %d 项"
            % (state["deb"]["size"], len(depends))
        )
    else:
        bad.append("发布轮证据 state.json 异常：status=%r，Depends=%d 项" % (state.get("status"), len(depends)))

    verify = json.loads(_read(EVIDENCE_REQUIRED[1]).decode("utf-8"))
    if verify.get("install_ok") is True and verify.get("desktop_ok") is True and not verify.get("ldd_missing"):
        ok.append("安装验证 verify.json：install_ok=true，desktop_ok=true，ldd_missing=[]")
    else:
        bad.append("verify.json 未满足安装/桌面/依赖闭包验证")

    profile = json.loads(_read(EVIDENCE_REQUIRED[2]).decode("utf-8"))
    comp = profile.get("completeness_v2") or {}
    core, gui = comp.get("core") or {}, comp.get("gui") or {}
    if core.get("passed") == core.get("total") and core.get("total") and gui.get("passed") == gui.get("total") and gui.get("total"):
        ok.append("画像 software-profile.json：核心 %s/%s + GUI %s/%s" % (core["passed"], core["total"], gui["passed"], gui["total"]))
    else:
        bad.append("software-profile.json 的 completeness_v2 未满分")

    decisions = [json.loads(line) for line in _read(EVIDENCE_REQUIRED[3]).decode("utf-8").splitlines() if line.strip()]
    needed = ("action", "evidence", "rationale", "expected", "result")
    if decisions and all(all(key in row for key in needed) for row in decisions):
        ok.append("决策证据 decision-log.jsonl：%d 条五元组齐全" % len(decisions))
    else:
        bad.append("decision-log.jsonl 为空或五元组字段不全")

    build_log = _read(EVIDENCE_REQUIRED[4]).decode("utf-8", errors="replace")
    deps_log = _read(EVIDENCE_REQUIRED[5]).decode("utf-8", errors="replace")
    if ("# exit: 0" in build_log or "Built target keepassxc" in build_log) and "dpkg-shlibdeps" in deps_log:
        ok.append("过程日志 build.log / package-deps.log / install-deb.log 随包可查")
    else:
        bad.append("构建日志或 dpkg-shlibdeps 日志内容异常")

    audits = []
    for name in names:
        if name.endswith("/audit/llm-calls.jsonl") and "2026-12-08-m2" in name:
            audits.extend(json.loads(line) for line in archive.read(name).decode("utf-8").splitlines() if line.strip())
    good_calls = [row for row in audits if row.get("status") == "ok" and row.get("fallback") is False]
    if len(good_calls) >= 5:
        ok.append("LLM 审计：受控场景 %d 次真实调用 status=ok、fallback=false（审计不含密钥）" % len(good_calls))
    else:
        bad.append("LLM 审计记录不足：期望 ≥5 条真实调用，实际 %d" % len(good_calls))
    return ok, bad


def check_inner_zip(path: Path) -> tuple[list[str], list[str]]:
    """返回 (通过项, 问题项)。"""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            missing = [rel for rel, label in INNER_REQUIRED.items() if _find(names, rel) is None]
            if missing:
                return [], ["作品 zip 缺少：%s" % "、".join("%s（%s）" % (rel, INNER_REQUIRED[rel]) for rel in missing)]
            ok = ["作品 zip 含源码/README/run.sh/Skill"]
            ev_ok, ev_bad = _check_evidence(archive, names)
            return ok + ev_ok, ev_bad
    except (OSError, zipfile.BadZipFile, ValueError, KeyError) as exc:
        return [], ["作品 zip 无法读取或证据解析失败：%s" % exc]


def check(submit_dir: Path) -> tuple[list[str], list[str], list[Path]]:
    """返回 (通过项, 问题项, 视频文件列表)。"""
    ok: list[str] = []
    bad: list[str] = []

    work_zip = submit_dir / "adapt-agent-submit.zip"
    if not work_zip.is_file() or work_zip.stat().st_size == 0:
        bad.append("缺少作品包 adapt-agent-submit.zip")
    else:
        ev_ok, problems = check_inner_zip(work_zip)
        bad.extend(problems)
        if not problems:
            with zipfile.ZipFile(work_zip) as archive:
                count = len(archive.namelist())
            ok.append("作品包 adapt-agent-submit.zip（%.2f MB，%d 个文件，原始证据齐全）" % (work_zip.stat().st_size / 1048576, count))
            ok.extend(ev_ok)

    for name, label in PUBLIC_MATERIALS:
        path = submit_dir / name
        if not path.is_file() or path.stat().st_size == 0:
            bad.append("缺少 %s（%s）" % (name, label))
        else:
            ok.append("%s（%d B，sha256 %s…）" % (name, path.stat().st_size, sha256(path)[:12]))

    mp4s = sorted(p for p in submit_dir.glob("*.mp4") if p.is_file() and p.stat().st_size > 0)
    if not mp4s:
        bad.append("缺少完整运行视频（MP4，≤15 分钟）→ 录好后放入 %s/（建议命名 运行视频_复赛.mp4）" % submit_dir.name)
    else:
        for video in mp4s:
            ok.append("%s（%.2f MB；请人工确认时长 ≤15 分钟、1080p 可播放）" % (video.name, video.stat().st_size / 1048576))

    optional = submit_dir / "运行视频_复赛.mp4"
    if mp4s and optional not in mp4s:
        ok.append("提示：建议把最终视频命名为 %s，当前为 %s" % (optional.name, "、".join(p.name for p in mp4s)))

    outer = ROOT / "dist" / final_zip_name(submit_dir)
    if not outer.is_file():
        bad.append("最终整包尚未生成：dist/%s（补齐视频后运行 --zip）" % outer.name)
    else:
        newest = max(p.stat().st_mtime for p in submit_dir.rglob("*") if p.is_file() and p.name != outer.name)
        if outer.stat().st_mtime < newest:
            bad.append("最终整包早于当前材料，已过期：请重新运行 --zip（旧包不会自动更新）")
        else:
            ok.append("最终整包 %s（%.2f MB，sha256 %s…）" % (outer.name, outer.stat().st_size / 1048576, sha256(outer)[:12]))

    return ok, bad, mp4s


def make_outer_zip(submit_dir: Path) -> Path:
    out_dir = ROOT / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / final_zip_name(submit_dir)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(submit_dir.rglob("*")):
            if path.is_file():
                archive.write(path, (Path(submit_dir.name) / path.relative_to(submit_dir)).as_posix())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="复赛提交材料检查与最终整包生成")
    parser.add_argument("--zip", action="store_true", help="全部必需材料齐全后生成最终整包到 dist/")
    args = parser.parse_args(argv)

    submit_dir = find_submit_dir()
    if submit_dir is None:
        print("未找到 *-复赛材料 目录")
        return 1

    print("提交目录：%s" % submit_dir.name)
    ok, bad, _ = check(submit_dir)
    for item in ok:
        print("  [OK]   %s" % item)
    for item in bad:
        print("  [FAIL] %s" % item)

    if bad and not args.zip:
        print("结论：材料未齐（%d 项待处理）" % len(bad))
        return 1

    # --zip 只允许自动补“最终整包尚未生成/已过期”；其余问题必须先人工解决
    blocking = [item for item in bad if not item.startswith("最终整包")]
    if blocking:
        print("结论：仍有 %d 项必需材料或校验未通过，无法打包" % len(blocking))
        return 1

    if args.zip:
        target = make_outer_zip(submit_dir)
        print("最终整包：%s" % target)
        print("大小：%d B" % target.stat().st_size)
        print("SHA256：%s" % sha256(target))
    print("结论：材料齐全")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
