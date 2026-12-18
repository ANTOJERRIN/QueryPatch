from contextlib import closing
import sqlite3
import unittest

from audit_connection import audit_connection


class ConnectionAuditTests(unittest.TestCase):
    def test_settings_are_observed_and_left_unchanged(self):
        with closing(sqlite3.connect(':memory:')) as connection:
            connection.execute('PRAGMA foreign_keys=OFF')
            connection.execute('PRAGMA trusted_schema=ON')
            connection.execute('PRAGMA query_only=OFF')
            report = audit_connection(connection, expect_readonly=True)
            self.assertEqual(report['expected_role'], 'read_only')
            self.assertEqual([check['status'] for check in report['checks']], ['review'] * 3)
            self.assertEqual([check['observed'] for check in report['checks']], [0, 1, 0])
            for check in report['checks']:
                observed = connection.execute('PRAGMA ' + check['check']).fetchone()[0]
                self.assertEqual(observed, check['observed'])

    def test_hardened_readonly_connection_passes(self):
        with closing(sqlite3.connect(':memory:')) as connection:
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('PRAGMA trusted_schema=OFF')
            connection.execute('PRAGMA query_only=ON')
            report = audit_connection(connection, expect_readonly=True)
            self.assertEqual([check['status'] for check in report['checks']], ['pass'] * 3)

    def test_writer_is_not_asked_to_disable_writes(self):
        with closing(sqlite3.connect(':memory:')) as connection:
            connection.execute('PRAGMA foreign_keys=OFF')
            connection.execute('BEGIN')
            report = audit_connection(connection, expect_readonly=False)
            self.assertEqual(report['expected_role'], 'read_write')
            self.assertEqual([check['check'] for check in report['checks']],
                             ['foreign_keys', 'trusted_schema'])
            self.assertIn('before the transaction starts', report['checks'][0]['remediation'])
            self.assertTrue(connection.in_transaction)


if __name__ == '__main__':
    unittest.main()
