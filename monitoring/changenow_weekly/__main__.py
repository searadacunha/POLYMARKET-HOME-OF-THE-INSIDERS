"""Command line of the weekly ChangeNOW flow collector. Run from the `monitoring` folder.

    python3 -m changenow_weekly run --raw <folder outside the repository> [--week 2026-W46]
    python3 -m changenow_weekly update --raw <folder>                        # the current week, and last week until it is frozen
    python3 -m changenow_weekly report --raw <folder> --week 2026-W46        # rebuild the files from the analysis, offline
    python3 -m changenow_weekly verify                                      # checksums of every frozen week, offline
    python3 -m changenow_weekly registry                                    # rebuild registry.csv from the label snapshot

ETHERSCAN_API_KEY, when set, adds native transfers on the chains its free plan serves. Without it those are counted
as not read. No other secret is used.
"""
import argparse
import sys
import time

from . import analyse, chainio, registry


def main(argv=None):
    parser = argparse.ArgumentParser(prog="changenow_weekly", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["run", "update", "analyse", "report", "verify", "registry"])
    parser.add_argument("--raw", help="folder for raw rows and checkpoints, outside the repository")
    parser.add_argument("--week", help="ISO week such as 2026-W46; default: the current week")
    parser.add_argument("--chains", default=",".join(str(c) for c in analyse.CHAINS))
    parser.add_argument("--no-read", action="store_true", help="analyse what is already on disk without reading new blocks")
    args = parser.parse_args(argv)
    week = args.week or chainio.week_of(time.time())
    chains = tuple(int(c) for c in args.chains.split(","))
    if args.command == "registry":
        print(registry.build())
        return 0
    from . import report
    if args.command == "verify":
        return report.verify()
    if not args.raw:
        parser.error("--raw is required for this command")
    if args.command == "update":
        weeks, previous = [week], chainio.week_of(chainio.week_bounds(week)[0] - 3600)
        if (report.OUT / "weeks" / previous / "STATUS.json").exists() and not (report.OUT / "weeks" / previous / "SHA256SUMS").exists():
            weeks.insert(0, previous)                  # last week is still provisional: read it to its end and freeze it
        for one in weeks:
            analyse.analyse(args.raw, one, chains)
            report.write(args.raw, one)
        return 0
    if args.command in ("run", "analyse"):
        analyse.analyse(args.raw, week, chains, read=not args.no_read and args.command == "run")
    if args.command in ("run", "report"):
        report.write(args.raw, week)
    return 0


if __name__ == "__main__":
    sys.exit(main())
