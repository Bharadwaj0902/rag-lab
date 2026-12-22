import unittest

from fastapi.testclient import TestClient

import app
import gitcontext as git
import lecturelens as lens
from engine import Keywords, UNCOVERED, NO_HISTORY, terms, supported


class Structure(unittest.TestCase):
    def test_python_symbols_include_decorators(self):
        src = "import re\n@cache\ndef parse(s):\n    return s\n\nclass Store:\n    def put(self):\n        pass"
        chunks = list(git.parts(src,"py"))
        self.assertIn((2, "parse", "@cache\ndef parse(s):\n    return s"),chunks)
        self.assertIn((1,"","import re"),chunks)
        self.assertIn("put",[s for _,s,_ in chunks])

    def test_programming_languages(self):
        examples = {"ts":"const run = (value:number) => value + 1;",
                    "tsx":"function run() { return <b/> }",
                    "js":"function run() { return 42; }",
                    "java":"class Test { void run() {} }",
                    "go":"package main\nfunc run() {}",
                    "rs":"fn run() {}",
                    "c":"void run(void) {}",
                    "cpp":"int run(int n) { return n; }"}
        for ext,source in examples.items():
            with self.subTest(language=ext):
                self.assertIn("run",[name for _,name,_ in git.parts(source,ext)])

    def test_blank_lines_and_failed_parse(self):
        self.assertEqual(list(git.parts("def unfinished(","py")),[(1,"","def unfinished(")])
        self.assertEqual(list(git.parts("","md")),[])

    def test_query_terms(self):
        self.assertTrue({"reserve_seat","reserve","seat","nearestroom","nearest","room"}
                        <= set(terms("reserve_seat nearestRoom")))
        self.assertEqual(Keywords(["boat", "raise RuntimeError('Workshop full')"]).search("Workshop full"),[1])

    def test_repo_input(self):
        self.assertEqual(git.remote_url("https://github.com/a/b.git"),"https://github.com/a/b")
        for value in ["file:///private","https://example.org/a/b","https://github.com/a/..",
                      "https://github.com/user/repo?auth=x","https://user@github.com/a/b"]:
            with self.assertRaises(ValueError):
                git.remote_url(value)

    def test_filtered_sources(self):
        for name in [".env","vendor/lib.py","static/x.min.js","build/out.js","secrets.yml","demo.png"]:
            self.assertFalse(git.use_file(name))
        self.assertNotIn("hidden",git.scrub('password = "hidden"'))

    def test_asr_spacing(self):
        self.assertTrue(supported("Where did the professor explain backpropagation?",
                                  "Back propagation computes gradients.",-8,.52))

    def test_long_notes(self):
        chunks = list(lens.blocks("First sentence. " * 300))
        self.assertTrue(all(len(c)<=850 for c in chunks))
        self.assertEqual(" ".join(chunks).count("sentence."),300)


class SearchApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = TestClient(app.app, base_url="http://127.0.0.1:8794",headers={"X-Local":"1"})
        for mode in ("gitcontext","lecturelens"):
            response = cls.http.post("/api/"+mode+"/open")
            assert response.status_code==200, response.text

    @classmethod
    def tearDownClass(cls):
        cls.http.close()

    def ask(self,q,mode="gitcontext",generate=False):
        r = self.http.post("/api/"+mode+"/ask",json={"question":q,"generate":generate})
        self.assertEqual(r.status_code,200)
        return r.json()

    def test_git_provenance(self):
        hit = self.ask("Where is login handled?")["sources"][0]
        self.assertEqual((hit["path"],hit["line"]),("accounts.py",1))
        self.assertRegex(hit["commit"],r"^[0-9a-f]{40}$")
        history = self.ask("Why was reserve_seat changed?")
        self.assertIn("browser retries",history["answer"])
        self.assertNotEqual(hit["commit"],history["sources"][0]["commit"])
        self.assertEqual(history["sources"][0]["kind"],"history")

    def test_undocumented_intent(self):
        self.assertEqual(self.ask("Why was sign_in changed?")["answer"],NO_HISTORY)

    def test_exact_error(self):
        result = self.ask('Where does "Workshop full" occur?')
        self.assertIn('Workshop full',result["answer"])
        self.assertEqual(result["sources"][0]["path"],"seats.py")

    def test_pdf(self):
        source = self.ask("How is precision defined?","lecturelens")["sources"][0]
        self.assertEqual(source["page"],2)
        self.assertEqual(source["url"],"/media/0#page=2")
        self.assertTrue(self.http.get("/media/0").content.startswith(b"%PDF"))

    def test_video(self):
        result = self.ask("Where did the professor explain backpropagation?","lecturelens")
        hit = result["sources"][0]
        self.assertAlmostEqual(hit["start"],30,delta=1)
        self.assertIn("chain rule",result["answer"])
        media = self.http.get(hit["url"],headers={"Range":"bytes=0-19"})
        self.assertEqual((media.status_code,len(media.content)),(206,20))

    def test_uncovered_skips_draft(self):
        result = self.ask("What is the capital of France?","lecturelens",True)
        self.assertEqual((result["answer"],result["draft"],result["sources"]),(UNCOVERED,"",[]))

    def test_related_but_missing(self):
        for q in ["How many training samples should I use for my model?",
                  "Which page explains stochastic gradient descent with momentum?",
                  "Does dropout prevent vanishing gradients?"]:
            with self.subTest(question=q):
                self.assertEqual(self.ask(q,"lecturelens")["answer"],UNCOVERED)

    def test_reject_invalid(self):
        r = self.http.post("/api/gitcontext/ask",json={"question":" "})
        self.assertEqual(r.status_code,400)
        r = self.http.post("/api/lecturelens/index",files={"files":("foo.exe",b"abc")})
        self.assertEqual(r.status_code,400)
        self.assertTrue(self.http.post("/api/lecturelens/open").json()["demo"])
        self.assertEqual(self.http.get("/media/unknown").status_code,404)

    def test_origin_and_localhost(self):
        self.assertEqual(self.http.get("/health",headers={"Host":"outside.invalid"}).status_code,403)
        r = self.http.post("/api/gitcontext/open",headers={"origin":"https://outside.invalid"})
        self.assertEqual(r.status_code,403)


if __name__ == "__main__":
    unittest.main()
