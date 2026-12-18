from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from repair_sqlite import repair_database


class RepairDatabaseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / 'app #test.db'
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('CREATE TABLE customers (name TEXT, active INTEGER)')
            db.execute("INSERT INTO customers VALUES ('private customer', 1)")
            db.execute('CREATE VIEW active_customers AS SELECT name FROM customers WHERE active = 1')

    def repair(self, corrected_sql, **kwargs):
        def complete(messages):
            self.assertIn('CREATE TABLE customers', messages[1]['content'])
            self.assertIn('SQLite error: no such column', messages[1]['content'])
            self.assertNotIn('private customer', messages[1]['content'])
            return {
                'status': 'fixed' if corrected_sql is not None else 'needs_clarification',
                'corrected_sql': corrected_sql,
                'explanation': 'Use the actual customer name column.',
                'error_type': 'test',
            }

        return repair_database(self.database, 'Return active customer names',
                               'SELECT full_name FROM customers', complete,
                               error='no such column', **kwargs)

    def test_parameterized_readonly_query_compiles_with_bindings(self):
        result = self.repair('SELECT name FROM customers WHERE active = :active',
                             bindings={'active': 1})
        self.assertEqual(result['validation']['status'], 'compiled_readonly')

    def test_queries_against_views_compile(self):
        result = self.repair('SELECT name FROM active_customers')
        self.assertEqual(result['validation']['status'], 'compiled_readonly')

    def test_invalid_proposals_are_rejected(self):
        for sql in ('SELECT missing FROM customers', 'SELECT name FROM customers WHERE active = ?',
                    'DELETE FROM customers', 'SELECT 1; SELECT 2;'):
            with self.subTest(sql=sql):
                self.assertEqual(self.repair(sql)['validation']['status'], 'rejected')
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM customers').fetchone(), (1,))

    def test_clarification_has_no_sql_to_check(self):
        self.assertEqual(self.repair(None)['validation']['status'], 'not_applicable')

    def test_schema_changes_during_inference_are_reported(self):
        def complete(messages):
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute('ALTER TABLE customers ADD COLUMN email TEXT')
            return {
                'status': 'fixed', 'corrected_sql': 'SELECT name FROM customers',
                'explanation': 'Use the name column.', 'error_type': 'test',
            }

        result = repair_database(self.database, 'Return names', 'SELECT full_name', complete)
        self.assertEqual(result['validation']['status'], 'rejected')
        self.assertIn('schema changed', result['validation']['reason'])


if __name__ == '__main__':
    unittest.main()
