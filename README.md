# pubmed-alert

**Keep up with biomedical literature: saved PubMed searches that report only the papers
you have not seen yet, as a clean Markdown digest.**

Part of the *Research Automation Toolkit*: 100 open tools for daily research work.

## Why

PubMed adds thousands of citations every day. Its built-in e-mail alerts are tied to an NCBI
account, cannot be versioned or shared with a lab, and are hard to post-process. `pubmed-alert`
keeps your searches in a JSON file, remembers which PMIDs you have seen, and produces a digest you
can schedule daily, commit to a lab wiki, or feed into a reading queue.

## Features

- Official NCBI E-utilities (`esearch`, `esummary`), JSON mode, full PubMed query syntax
- Per-query state of seen PMIDs; first run limited to the newest N hits
- Records with title, journal, date, first authors, DOI and PubMed link
- Respects NCBI rate limits (3 req/s, 10 req/s with an API key); `email` and `tool` parameters sent
- Config file for many named queries; Markdown output

## Usage

```bash
pip install .
pubmed-alert -q "crispr=CRISPR[tiab] AND delivery[tiab]" --state state.json
pubmed-alert --config examples/config.json -o today.md
```

Schedule it daily (cron or Windows Task Scheduler) to get a running literature feed.

## Testing

Tests use a fake E-utilities endpoint and run offline:

```bash
python -m unittest discover -s tests -t .
```

## License

MIT (c) JANIN A APURBA
