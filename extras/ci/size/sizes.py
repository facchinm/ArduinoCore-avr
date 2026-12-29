#!/usr/bin/env python3
"""Code size regression tool for Arduino cores.

Two sub-commands:

  measure  Compile a set of sketches for a set of boards with arduino-cli and
           write flash/RAM usage (plus per-symbol sizes) to a JSON file.

  compare  Compare two JSON files produced by `measure` (typically: the base
           branch and the PR head) and fail if any sketch grew more than the
           allowed tolerance, or stopped compiling. Writes a Markdown report.

The set of boards and sketches comes from a JSON config file (see
config.json next to this script). Only the Python standard library is used.
"""

import argparse
import concurrent.futures
import fnmatch
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config(path):
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    root = os.path.normpath(os.path.join(os.path.dirname(path), cfg.get("root", ".")))
    sketches = []
    for pattern in cfg["sketches"]:
        matches = sorted(glob.glob(os.path.join(root, pattern)))
        sketches += [m for m in matches if os.path.isdir(m)]
    boards = cfg["boards"]
    for b in boards:
        b.setdefault("exclude", [])
    return root, boards, sketches


def sketch_id(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def nm_symbols(props):
    """Return {symbol: size} for the ELF of a finished build."""
    cc_path = props.get("compiler.path", "")
    nm = "nm"
    # avr uses "avr-gcc" for linking, samd "arm-none-eabi-g++": derive the prefix.
    for cc in (props.get("compiler.c.elf.cmd", ""), props.get("compiler.c.cmd", "")):
        for suffix in ("gcc", "g++"):
            if cc.endswith(suffix):
                nm = os.path.join(cc_path, cc[: -len(suffix)] + "nm")
                break
        if nm != "nm":
            break
    elf = os.path.join(props["build.path"], props["build.project_name"] + ".elf")
    try:
        out = subprocess.run([nm, "--size-sort", "-C", "-S", elf], capture_output=True,
                             text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    syms = {}
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) != 4:
            continue
        _addr, size, kind, name = parts
        key = "%s [%s]" % (name, kind.lower())
        syms[key] = syms.get(key, 0) + int(size, 16)
    return syms


def compile_one(cli, cli_args, fqbn, sketch, build_root, retries=1):
    # A failed build is retried once: on shared runners (and Windows) an
    # occasional failure is caused by the environment, not by the code.
    for _ in range(retries + 1):
        res = compile_attempt(cli, cli_args, fqbn, sketch, build_root)
        if res["ok"]:
            break
    return res


def compile_attempt(cli, cli_args, fqbn, sketch, build_root):
    build_path = tempfile.mkdtemp(prefix="b_", dir=build_root)
    global_args, compile_args = cli_args
    cmd = [cli] + global_args + ["compile", "-b", fqbn, sketch, "--format", "json",
                                 "--build-path", build_path, "--warnings", "none"]
    cmd += compile_args
    proc = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(proc.stdout)
    except ValueError:
        data = {"success": False, "compiler_err": proc.stdout + proc.stderr}
    res = {"ok": bool(data.get("success"))}
    if res["ok"]:
        br = data["builder_result"]
        sec = {s["name"]: s for s in br.get("executable_sections_size") or []}
        res["flash"] = sec.get("text", {}).get("size", 0)
        res["ram"] = sec.get("data", {}).get("size", 0)
        props = dict(p.split("=", 1) for p in br.get("build_properties", []) if "=" in p)
        props["build.path"] = br.get("build_path", build_path)
        res["symbols"] = nm_symbols(props)
    else:
        err = (data.get("compiler_err") or "") + (data.get("error") or "")
        keys = ("error", "undefined reference", "multiple definition", "overflowed")
        lines = [l for l in err.splitlines() if any(k in l.lower() for k in keys)]
        if len(lines) <= 2:  # only the generic collect2/"Error during build": keep the tail
            lines = err.splitlines()[-30:]
        res["error"] = "\n".join(lines)[-2000:]
    shutil.rmtree(build_path, ignore_errors=True)
    return res


def cmd_measure(args):
    root, boards, sketches = load_config(args.config)
    cli_args = (["--config-file", args.cli_config] if args.cli_config else [],
                args.compile_arg or [])
    build_root = tempfile.mkdtemp(prefix="sizes_")
    jobs = []
    for b in boards:
        fqbn = b["fqbn"].replace("{vendor}", args.vendor)
        for s in sketches:
            sid = sketch_id(root, s)
            if any(fnmatch.fnmatch(sid, pat) for pat in b["exclude"]):
                continue
            if args.only_board and not any(fnmatch.fnmatch(b["fqbn"], "*" + x + "*") for x in args.only_board):
                continue
            if args.only_sketch and not any(fnmatch.fnmatch(sid, "*" + x + "*") for x in args.only_sketch):
                continue
            jobs.append((b["fqbn"], fqbn, sid, s))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(compile_one, args.cli, cli_args, fqbn, s, build_root): (key, sid)
                for key, fqbn, sid, s in jobs}
        for n, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            key, sid = futs[fut]
            r = fut.result()
            results.setdefault(key, {})[sid] = r
            status = "flash=%-6d ram=%-5d" % (r["flash"], r["ram"]) if r["ok"] else "FAILED"
            print("[%3d/%d] %-45s %-40s %s" % (n, len(jobs), key, sid, status), flush=True)
    shutil.rmtree(build_root, ignore_errors=True)
    for key in results:
        results[key] = dict(sorted(results[key].items()))
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump({"label": args.label, "results": results}, f, indent=1, sort_keys=True)
    failed = sum(1 for b in results.values() for r in b.values() if not r["ok"])
    print("wrote %s (%d builds, %d failed)" % (args.output, len(jobs), failed))
    return 0


def symbol_deltas(base_syms, head_syms, limit):
    names = set(base_syms) | set(head_syms)
    d = [(head_syms.get(n, 0) - base_syms.get(n, 0), n) for n in names]
    d = [x for x in d if x[0] != 0]
    d.sort(key=lambda x: -abs(x[0]))
    return d[:limit]


def cmd_compare(args):
    with open(args.base, encoding="utf-8") as f:
        base = json.load(f)
    with open(args.head, encoding="utf-8") as f:
        head = json.load(f)
    rows, problems, details = [], [], []
    for key in sorted(set(base["results"]) | set(head["results"])):
        b_res = base["results"].get(key, {})
        h_res = head["results"].get(key, {})
        board = key.replace("{vendor}:", "")
        for sk in sorted(set(b_res) | set(h_res)):
            b, h = b_res.get(sk), h_res.get(sk)
            if h is None:
                continue  # sketch removed from the set
            if not h["ok"]:
                if b is None or b["ok"]:
                    problems.append("`%s` on `%s` no longer compiles" % (sk, board))
                    details.append("#### %s / %s\n```\n%s\n```" % (board, sk, h.get("error", "")))
                rows.append((board, sk, None, None, None, None, "build failed"))
                continue
            if b is None or not b["ok"]:
                rows.append((board, sk, None, h["flash"], None, h["ram"], "new"))
                continue
            df, dr = h["flash"] - b["flash"], h["ram"] - b["ram"]
            flag = ""
            f_lim = max(args.flash_tolerance, b["flash"] * args.flash_tolerance_pct / 100.0)
            r_lim = max(args.ram_tolerance, b["ram"] * args.ram_tolerance_pct / 100.0)
            if df > f_lim or dr > r_lim:
                flag = "REGRESSION"
                problems.append("`%s` on `%s`: flash %+d, RAM %+d bytes" % (sk, board, df, dr))
                deltas = symbol_deltas(b.get("symbols", {}), h.get("symbols", {}), 15)
                if deltas:
                    details.append("#### %s / %s\n| delta | symbol |\n|---:|---|\n" % (board, sk) +
                                   "\n".join("| %+d | `%s` |" % x for x in deltas))
            rows.append((board, sk, b["flash"], h["flash"], b["ram"], h["ram"], flag))

    def fmt(a, b):
        if a is None and b is None:
            return "-"
        if a is None:
            return str(b)
        return "%d -> %d (%+d)" % (a, b, b - a) if a != b else str(a)

    out = ["## Code size: `%s` -> `%s`\n" % (base.get("label"), head.get("label"))]
    changed = [r for r in rows if r[6] or r[2] != r[3] or r[4] != r[5]]
    # per board overview
    per_board = {}
    for board, sk, bf, hf, br, hr, flag in rows:
        if bf is not None and hf is not None:
            per_board.setdefault(board, []).append((hf - bf, hr - br))
    summary = []
    if per_board:
        summary.append("| board | builds | changed | flash min / max | RAM min / max |\n|---|---:|---:|---|---|")
        for board, d in sorted(per_board.items()):
            fl = [x for x, _ in d]
            rm = [y for _, y in d]
            summary.append("| %s | %d | %d | %+d / %+d | %+d / %+d |" % (
                board, len(d), sum(1 for x, y in d if x or y), min(fl), max(fl), min(rm), max(rm)))
        summary.append("")
    out += summary
    if problems:
        out.append("**:x: %d problem(s) found**\n" % len(problems))
        out += ["- " + p for p in problems]
        out.append("")
    else:
        out.append(":white_check_mark: No size regressions (%d builds checked, %d changed).\n"
                   % (len(rows), len(changed)))
    show = rows if args.all else changed
    if show:
        out.append("| board | sketch | flash | RAM | |\n|---|---|---|---|---|")
        for board, sk, bf, hf, br, hr, flag in show:
            out.append("| %s | %s | %s | %s | %s |" % (board, sk, fmt(bf, hf), fmt(br, hr), flag))
        out.append("")
    if details:
        out.append("<details><summary>Details</summary>\n")
        out += details
        out.append("\n</details>")
    report = "\n".join(out) + "\n"
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(report)
    return 1 if problems else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure", help="compile sketches and record sizes")
    m.add_argument("--config", default=os.path.join(HERE, "config.json"))
    m.add_argument("--cli", default=os.environ.get("ARDUINO_CLI", "arduino-cli"))
    m.add_argument("--cli-config", help="arduino-cli --config-file")
    m.add_argument("--compile-arg", action="append", metavar="ARG",
                   help="extra arduino-cli compile argument (repeatable), e.g. "
                        "--compile-arg=--build-property=compiler.path=/opt/avr-gcc/bin/")
    m.add_argument("--vendor", default="arduino", help="replaces {vendor} in FQBNs")
    m.add_argument("--label", default="")
    m.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 2)
    m.add_argument("-o", "--output", required=True)
    m.add_argument("--only-board", action="append", help="glob filter on FQBN (repeatable)")
    m.add_argument("--only-sketch", action="append", help="glob filter on sketch path (repeatable)")
    c = sub.add_parser("compare", help="compare two measurements")
    c.add_argument("base")
    c.add_argument("head")
    c.add_argument("--flash-tolerance", type=int, default=0, help="allowed growth, bytes")
    c.add_argument("--ram-tolerance", type=int, default=0, help="allowed growth, bytes")
    c.add_argument("--flash-tolerance-pct", type=float, default=0.0)
    c.add_argument("--ram-tolerance-pct", type=float, default=0.0)
    c.add_argument("--all", action="store_true", help="list unchanged builds too")
    c.add_argument("--report", help="write Markdown report to this file")
    args = p.parse_args()
    return cmd_measure(args) if args.cmd == "measure" else cmd_compare(args)


if __name__ == "__main__":
    sys.exit(main())
