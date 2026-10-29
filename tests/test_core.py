import io
import os
import tempfile
import unittest
import urllib.parse
from contextlib import redirect_stdout

from pubmed_alert.cli import main
from pubmed_alert.core import AlertState, PubMedClient, render_markdown, run_alerts


class FakeAPI:
    def __init__(self, ids):
        self.ids = ids
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "esearch" in url:
            return {"esearchresult": {"count": str(len(self.ids)), "idlist": self.ids}}
        ids = q["id"][0].split(",")
        res = {"uids": ids}
        for i in ids:
            res[i] = {"title": "Paper %s." % i, "fulljournalname": "J Test", "pubdate": "2026 Jan",
                      "authors": [{"name": "Doe J"}, {"name": "Roe R"}, {"name": "Poe P"}, {"name": "Moe M"}],
                      "articleids": [{"idtype": "doi", "value": "10.1/%s" % i}]}
        return {"result": res}


class ClientTests(unittest.TestCase):
    def test_url_parameters(self):
        api = FakeAPI(["1"])
        c = PubMedClient(api_key="KEY", email="me@x.org", get_json=api)
        c.search("cancer[ti]", retmax=5, days=7)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(api.urls[0]).query)
        self.assertEqual(q["term"], ["cancer[ti]"])
        self.assertEqual(q["reldate"], ["7"])
        self.assertEqual(q["api_key"], ["KEY"])
        self.assertEqual(q["email"], ["me@x.org"])

    def test_summaries(self):
        s = PubMedClient(get_json=FakeAPI([])).summaries(["42"])
        self.assertEqual(s["42"]["title"], "Paper 42")
        self.assertEqual(s["42"]["doi"], "10.1/42")
        self.assertEqual(PubMedClient(get_json=FakeAPI([])).summaries([]), {})


class AlertTests(unittest.TestCase):
    def test_only_new_ids_reported_on_later_runs(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "state.json")
            api = FakeAPI(["3", "2", "1"])
            r1 = run_alerts({"q": "x"}, PubMedClient(get_json=api), AlertState(path), first_run_limit=2)
            self.assertTrue(r1["q"]["first_run"])
            self.assertEqual([x["pmid"] for x in r1["q"]["new"]], ["3", "2"])
            api.ids = ["5", "4", "3", "2"]
            r2 = run_alerts({"q": "x"}, PubMedClient(get_json=api), AlertState(path))
            self.assertEqual([x["pmid"] for x in r2["q"]["new"]], ["5", "4"])
            self.assertEqual(AlertState(path).data["q"]["seen"], ["1", "2", "3", "4", "5"])

    def test_render(self):
        res = run_alerts({"q": "x"}, PubMedClient(get_json=FakeAPI(["9"])), AlertState(None))
        md = render_markdown(res, "2026-01-01")
        self.assertIn("## q (1 new, first run; 1 total)", md)
        self.assertIn("[Paper 9](https://pubmed.ncbi.nlm.nih.gov/9/) - Doe J, Roe R, Poe P et al.", md)

    def test_cli_query_parsing(self):
        with tempfile.TemporaryDirectory() as d:
            buf = io.StringIO()
            with redirect_stdout(buf):
                main(["-q", "mine=asthma[ti]", "--state", os.path.join(d, "s.json")],
                     client=PubMedClient(get_json=FakeAPI(["7"])))
            self.assertIn("## mine", buf.getvalue())
            with self.assertRaises(SystemExit):
                with redirect_stdout(io.StringIO()), unittest.mock.patch("sys.stderr", io.StringIO()):
                    main(["-q", "noequals"], client=PubMedClient(get_json=FakeAPI([])))


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
