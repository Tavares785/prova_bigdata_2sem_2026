import unittest
from src.nosql import parse_catalog, print_catalog


class TestCatalogRoundTrip(unittest.TestCase):
    def test_parse_print_parse(self):
        original = '[{"product_id":"2001","category":"livros","brand":"acme","price":"12.5","title":"livro"}]'

        parsed = parse_catalog(original)
        printed = print_catalog(parsed)
        parsed_again = parse_catalog(printed)

        self.assertEqual(parsed_again, parsed)
        self.assertIsInstance(parsed[0]["product_id"], int)
        self.assertIsInstance(parsed[0]["price"], float)


if __name__ == "__main__":
    unittest.main()
