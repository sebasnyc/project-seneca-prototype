import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seneca_desktop.citations_bib import format_citation_ref, parse_bibtex, parse_ris
from seneca_desktop.fsrs import (
    QuizQuestionRef,
    compute_weak_topics,
    create_initial_card_state,
    daily_quiz_queue,
    schedule_fsrs,
)
from seneca_desktop.phone_sync import (
    CHECK_TEXT,
    PhoneSyncClient,
    create_vault,
    open_record,
    seal_record,
    unlock_vault,
)


class _FakeAccountClient:
    def __init__(self):
        self.session = {"access_token": "tok_test"}
        self.vault = None
        self.pushed = []
        self.remote_rows = []

    def request(self, path, data=None, method="GET", token=None):
        assert token == "tok_test"
        if path.startswith("/rest/v1/vaults") and method == "GET":
            return [self.vault] if self.vault else []
        if path == "/rest/v1/vaults" and method == "POST":
            self.vault = data
            return None
        if path.startswith("/rest/v1/records") and method == "GET":
            return self.remote_rows
        raise AssertionError(f"Unexpected request {method} {path}")

    def rpc(self, name, data):
        assert name == "push_records"
        self.pushed.extend(data["rows"])
        self.remote_rows.extend({**row, "seq": idx + 1} for idx, row in enumerate(data["rows"]))
        return {"ok": True}


class TestDesktopUpgrades(unittest.TestCase):
    def test_fsrs_schedule_queue_and_weak_topics(self):
        t0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
        c1 = create_initial_card_state("q1", "quiz-1", t0)
        c2 = create_initial_card_state("q2", "quiz-1", t0)

        # Good on c1 pushes it into future review; Again on c2 keeps it re-queued soon
        c1_next = schedule_fsrs(c1, 3, t0)
        c2_next = schedule_fsrs(c2, 1, t0)
        self.assertEqual(c1_next.state, "review")
        self.assertGreaterEqual(c1_next.scheduled_days, 1)
        self.assertEqual(c2_next.lapses, 1)

        questions = [
            QuizQuestionRef(id="q1", quiz_id="quiz-1", topic="Thermodynamics", difficulty=3, question="First law"),
            QuizQuestionRef(id="q2", quiz_id="quiz-1", topic="Quantum Mechanics", difficulty=4, question="Uncertainty"),
        ]
        # 1 hour later: c2 is overdue, c1 is scheduled days ahead
        t1 = t0 + timedelta(hours=1)
        q = daily_quiz_queue(questions, {"q1": c1_next, "q2": c2_next}, now=t1, limit=10)
        self.assertEqual([item.question_id for item in q], ["q2"])

        weak = compute_weak_topics(
            questions,
            {"q1": c1_next, "q2": c2_next},
            reviews=[
                {"question_id": "q1", "correct": True},
                {"question_id": "q2", "correct": False},
            ],
            now=t1,
        )
        self.assertEqual(weak[0].topic, "Quantum Mechanics")
        self.assertGreater(weak[0].weakness_score, weak[1].weakness_score)

    def test_bibtex_and_ris_parsing(self):
        bib = """
        @article{shannon1948,
          author = {Shannon, Claude E.},
          title = {A Mathematical Theory of Communication},
          journal = {Bell System Technical Journal},
          year = {1948},
          doi = {10.1002/j.1538-7305.1948.tb01338.x}
        }
        """
        entries = parse_bibtex(bib)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].cite_key, "shannon1948")
        self.assertEqual(entries[0].year, "1948")
        self.assertIn("Bell System Technical Journal", format_citation_ref(entries[0]))

        ris = "\n".join([
            "TY  - JOUR",
            "AU  - Turing, Alan M.",
            "TI  - Computing Machinery and Intelligence",
            "JO  - Mind",
            "PY  - 1950",
            "ER  - ",
        ])
        ris_entries = parse_ris(ris)
        self.assertEqual(len(ris_entries), 1)
        self.assertEqual(ris_entries[0].short_label(), "Turing (1950)")

    def test_phone_sync_e2ee_roundtrip(self):
        try:
            vault, key = create_vault("correct-horse-battery-staple")
        except RuntimeError as exc:
            if "cryptography" in str(exc):
                self.skipTest("cryptography package not installed in this Python runtime")
            raise

        self.assertEqual(open_record(key, "vault", "check", vault.check_nonce, vault.check_ciphertext), CHECK_TEXT)
        self.assertEqual(unlock_vault("correct-horse-battery-staple", vault), key)
        with self.assertRaises(ValueError):
            unlock_vault("wrong-passphrase-123", vault)

        acct = _FakeAccountClient()
        client = PhoneSyncClient(acct, device_name="desktop-win")
        ensured_key = client.ensure_vault("correct-horse-battery-staple")
        pushed_count = client.sync_workspace_records(
            ensured_key,
            [("note", "n1", {"title": "Linear Algebra", "body": "$Ax=b$"}, "2026-12-04T12:00:00Z")],
        )
        self.assertEqual(pushed_count, 1)
        pulled = client.pull_encrypted(since_seq=0)
        self.assertEqual(len(pulled), 1)
        decoded = open_record(ensured_key, pulled[0]["kind"], pulled[0]["id"], pulled[0]["nonce"], pulled[0]["ciphertext"])
        self.assertEqual(decoded["title"], "Linear Algebra")


if __name__ == "__main__":
    unittest.main()
