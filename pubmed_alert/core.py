"""NCBI E-utilities client (esearch + esummary) and per-query seen-PMID state."""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def _http_get_json(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "pubmed-alert/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


class PubMedClient:
    """Thin E-utilities wrapper. `get_json(url)` is injectable for testing.

    NCBI allows 3 requests/second without an API key and 10 with one.
    """

    def __init__(self, api_key=None, email=None, tool="pubmed-alert", get_json=None):
        self.api_key, self.email, self.tool = api_key, email, tool
        self.get_json = get_json or _http_get_json
        self._last = 0.0

    def _url(self, endpoint, **params):
        params.update({"db": "pubmed", "retmode": "json", "tool": self.tool})
        if self.email:
            params["email"] = self.email
        if self.api_key:
            params["api_key"] = self.api_key
        return EUTILS + endpoint + "?" + urllib.parse.urlencode(params)

    def _call(self, endpoint, **params):
        wait = (0.11 if self.api_key else 0.34) - (time.time() - self._last)
        if wait > 0 and self.get_json is _http_get_json:
            time.sleep(wait)
        self._last = time.time()
        return self.get_json(self._url(endpoint, **params))

    def search(self, term, retmax=100, days=None):
        """Return (total_count, [pmids]) newest first; `days` restricts by Entrez date."""
        params = {"term": term, "retmax": retmax, "sort": "pub_date"}
        if days:
            params.update({"reldate": days, "datetype": "edat"})
        r = self._call("esearch.fcgi", **params)["esearchresult"]
        return int(r.get("count", 0)), r.get("idlist", [])

    def summaries(self, pmids):
        """Return {pmid: {title, journal, pubdate, authors, doi}}."""
        if not pmids:
            return {}
        r = self._call("esummary.fcgi", id=",".join(pmids))["result"]
        out = {}
        for pid in r.get("uids", []):
            d = r[pid]
            doi = next((a["value"] for a in d.get("articleids", []) if a.get("idtype") == "doi"), "")
            out[pid] = {"title": d.get("title", "").rstrip("."), "journal": d.get("fulljournalname") or d.get("source", ""),
                        "pubdate": d.get("pubdate", ""), "authors": [a["name"] for a in d.get("authors", [])], "doi": doi}
        return out


class AlertState:
    """JSON file: {query_name: {"seen": [pmids], "last_run": iso}}."""

    def __init__(self, path):
        self.path = path
        self.data = {}
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                self.data = json.load(fh)

    def new_ids(self, name, pmids):
        seen = set(self.data.get(name, {}).get("seen", []))
        return [p for p in pmids if p not in seen]

    def mark(self, name, pmids, when=None):
        entry = self.data.setdefault(name, {"seen": []})
        entry["seen"] = sorted(set(entry["seen"]) | set(pmids), key=int)
        entry["last_run"] = (when or datetime.datetime.now()).isoformat(timespec="seconds")

    def save(self):
        if self.path:
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh, indent=1)


def run_alerts(queries, client, state, retmax=100, first_run_limit=10):
    """Run {name: term} queries; return {name: {"count": n, "new": [records]}}.

    On the first run of a query only the newest `first_run_limit` hits are reported (all are marked seen).
    """
    results = {}
    for name, term in queries.items():
        total, ids = client.search(term, retmax)
        first = name not in state.data
        new = state.new_ids(name, ids)
        report = new[:first_run_limit] if first else new
        summ = client.summaries(report)
        results[name] = {"term": term, "count": total, "first_run": first,
                         "new": [dict(pmid=p, **summ.get(p, {"title": "", "journal": "", "pubdate": "",
                                                              "authors": [], "doi": ""})) for p in report]}
        state.mark(name, ids)
    state.save()
    return results


def render_markdown(results, today=None):
    today = today or datetime.date.today().isoformat()
    lines = ["# PubMed alerts - %s" % today, ""]
    for name, r in results.items():
        lines.append("## %s (%d new%s; %d total)" % (name, len(r["new"]), ", first run" if r["first_run"] else "", r["count"]))
        lines.append("`%s`" % r["term"])
        lines.append("")
        for rec in r["new"]:
            au = ", ".join(rec["authors"][:3]) + (" et al." if len(rec["authors"]) > 3 else "")
            lines.append("- [%s](https://pubmed.ncbi.nlm.nih.gov/%s/) - %s. *%s* %s%s" % (
                rec["title"] or rec["pmid"], rec["pmid"], au, rec["journal"], rec["pubdate"],
                " doi:%s" % rec["doi"] if rec["doi"] else ""))
        lines.append("")
    return "\n".join(lines)
