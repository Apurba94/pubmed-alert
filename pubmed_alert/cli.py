"""Command-line interface for pubmed-alert."""
import argparse
import json
import sys

from .core import AlertState, PubMedClient, render_markdown, run_alerts


def main(argv=None, client=None):
    ap = argparse.ArgumentParser(prog="pubmed-alert", description="Report new PubMed hits for saved searches.")
    ap.add_argument("-q", "--query", action="append", default=[], help="NAME=TERM (repeatable)")
    ap.add_argument("--config", help='JSON {"queries": {"name": "term"}, "email": "...", "api_key": "..."}')
    ap.add_argument("--state", default="pubmed_alert_state.json")
    ap.add_argument("--retmax", type=int, default=100)
    ap.add_argument("-o", "--output", help="Markdown report file")
    args = ap.parse_args(argv)

    cfg = {}
    if args.config:
        with open(args.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
    queries = dict(cfg.get("queries", {}))
    for q in args.query:
        name, sep, term = q.partition("=")
        if not sep:
            ap.error("--query must look like NAME=TERM")
        queries[name.strip()] = term.strip()
    if not queries:
        ap.error("no queries given")
    client = client or PubMedClient(cfg.get("api_key"), cfg.get("email"))
    results = run_alerts(queries, client, AlertState(args.state), args.retmax)
    md = render_markdown(results)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(md)
    else:
        sys.stdout.write(md)
    return 0
