import tempfile, unittest
from pathlib import Path
from maya.knowledge.ledger import KnowledgeLedger, canonical_url

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.ledger=KnowledgeLedger(Path(self.tmp.name)/"k.db")
    def tearDown(self): self.tmp.cleanup()
    def add(self, claim, stance="supports", status="exact", url="https://example.com/a#frag"):
        return self.ledger.add(url=url,title="Example",claim=claim,quote="A short quote",quote_status=status,stance=stance,page_text="A short quote")
    def test_canonical_url(self): self.assertEqual(canonical_url("HTTPS://Example.com/a#b"),"https://example.com/a")
    def test_reject_bad_url(self):
        with self.assertRaises(ValueError): canonical_url("file:///etc/passwd")
    def test_source_dedup_and_provenance(self):
        self.add("The sky is blue"); self.add("The sky is blue",url="https://example.com/a")
        self.assertEqual(self.ledger.summary()["sources"],1)
        self.assertEqual(self.ledger.summary()["findings"],2)
    def test_unverified_not_counted_as_verified(self):
        self.add("Claim",status="missing")
        self.assertEqual(self.ledger.summary()["verified"],0)
    def test_contradictions_require_verified_evidence(self):
        self.add("Water freezes at zero", "supports")
        self.add("Water freezes at zero", "contradicts", url="https://example.org/b")
        self.assertEqual(len(self.ledger.contradictions()),1)
        self.add("Water freezes at zero", "contradicts", status="unread", url="https://example.net/c")
        self.assertEqual(len(self.ledger.contradictions()),1)

if __name__ == "__main__": unittest.main()
