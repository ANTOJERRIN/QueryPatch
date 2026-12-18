"""Check SQLite settings on the application's existing connection."""

import sqlite3


def check_setting(connection, name, expected, remediation):
    # Callers within this module supply the fixed PRAGMA names below.
    row = connection.execute(f'PRAGMA {name}').fetchone()
    observed = row[0] if row else None
    if observed is None:
        return {
            'check': name,
            'status': 'unavailable',
            'observed': None,
            'expected': expected,
            'remediation': 'Check whether the SQLite runtime supports this setting.',
        }
    if observed != expected:
        return {
            'check': name,
            'status': 'review',
            'observed': observed,
            'expected': expected,
            'remediation': remediation,
        }
    return {'check': name, 'status': 'pass', 'observed': observed, 'expected': expected}


def audit_connection(connection: sqlite3.Connection, *, expect_readonly: bool) -> dict:
    """Report connection settings without changing them or reading application rows.

    Call after connection setup. Set expect_readonly for dashboards, previews,
    and other connections your application intends to use exclusively for reads.
    """
    foreign_keys_remediation = 'Enable PRAGMA foreign_keys=ON during connection setup.'
    if connection.in_transaction:
        foreign_keys_remediation += ' Apply it before the transaction starts.'
    checks = [
        check_setting(connection, 'foreign_keys', 1, foreign_keys_remediation),
        check_setting(
            connection, 'trusted_schema', 0,
            'Set PRAGMA trusted_schema=OFF after checking schema compatibility '
            'with application-defined SQL functions and virtual tables.',
        ),
    ]
    if expect_readonly:
        checks.append(check_setting(
            connection, 'query_only', 1,
            'Set PRAGMA query_only=ON for this connection. Open file-backed read-only '
            'connections with URI mode=ro as an additional control.',
        ))

    return {
        'sqlite_version': connection.execute('SELECT sqlite_version()').fetchone()[0],
        'expected_role': 'read_only' if expect_readonly else 'read_write',
        'checks': checks,
    }
