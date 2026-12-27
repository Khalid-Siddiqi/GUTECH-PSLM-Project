"""Command line:  python -m hiespk <command>

    concepts                         list the concept dictionary
    rounds                           list rounds that have a specification
    validate [ROUND ...]             check specifications for internal errors (no data needed)
    check ROUND --data DIR [--manifest FILE]
                                     check a specification against the round's raw files and save a run manifest
    crosswalk [--out FILE]           concept x round availability table
"""
import argparse
import sys

from .specs import crosswalk, list_rounds, load_concepts, load_round, validate_round


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hiespk", description="HIES/PSLM processing toolkit (Phase 0)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("concepts")
    sub.add_parser("rounds")
    v = sub.add_parser("validate"); v.add_argument("rounds", nargs="*")
    c = sub.add_parser("check"); c.add_argument("round"); c.add_argument("--data", required=True)
    c.add_argument("--manifest")
    x = sub.add_parser("crosswalk"); x.add_argument("--out")
    a = p.parse_args(argv)

    if a.cmd == "concepts":
        for cid, c in load_concepts().items():
            print(f"{cid:28s} {c['label']}")
    elif a.cmd == "rounds":
        print("\n".join(list_rounds()))
    elif a.cmd == "validate":
        bad = 0
        for rid in a.rounds or list_rounds():
            probs = validate_round(load_round(rid))
            print(f"{rid}: {'OK' if not probs else f'{len(probs)} problem(s)'}")
            for msg in probs:
                print("  -", msg)
            bad += bool(probs)
        return 1 if bad else 0
    elif a.cmd == "check":
        from .check import check_round, summary, write_manifest
        rep = check_round(a.round, a.data)
        print(summary(rep))
        if a.manifest:
            print("manifest written to", write_manifest(rep, a.manifest))
        return 1 if rep["errors"] or rep["spec_problems"] else 0
    elif a.cmd == "crosswalk":
        t = crosswalk()
        if a.out:
            t.to_csv(a.out, index=False)
            print("written", a.out)
        else:
            print(t.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
