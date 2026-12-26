"""Reproducible review of synthetic French tender documents."""
from io import BytesIO
import unittest

from docx import Document

from backend.engine import ERR, OK, UNKNOWN, checklist, price
from backend.lecture import extract


def read_doc(role, *lines):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    stream = BytesIO()
    doc.save(stream)
    chunks, warnings = extract(role + ".docx", stream.getvalue(), 1, role, use_ocr=False)
    if warnings:
        raise AssertionError(warnings)
    return chunks


class ReviewTests(unittest.TestCase):
    def test_count_each_clause_once_and_ignore_evidence_as_rules(self):
        clause = read_doc("reglement", "Attestation fiscale obligatoire")
        evidence = read_doc("piece", "Attestation CNSS obligatoire")
        rules = checklist(clause + clause + evidence)
        self.assertEqual(len(rules), 1)
        self.assertIn("fisc", rules[0]["types"])
        self.assertEqual(rules[0]["document"], "reglement.docx")
        self.assertFalse(rules[0]["reserve"])

    def test_optional_clause_requires_review(self):
        clause = read_doc("reglement", "Attestation fiscale non obligatoire")
        self.assertTrue(checklist(clause)[0]["reserve"])

    def test_700_mad_gap(self):
        items = read_doc("piece", "10 x 100 = 1000", "Total 1700")
        status, message, proof = price(items)
        self.assertEqual(status, ERR)
        self.assertIn("1000.00", message)
        self.assertIn("1700.00", message)
        self.assertTrue(proof)

    def test_corrected_total(self):
        self.assertEqual(price(read_doc("piece", "10 x 100 = 1000", "Total 1000"))[0], OK)

    def test_missing_total_is_inconclusive(self):
        self.assertEqual(price(read_doc("piece", "10 x 100 = 1000"))[0], UNKNOWN)


if __name__ == "__main__":
    unittest.main()
