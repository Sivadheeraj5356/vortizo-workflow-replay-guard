"""Offline invoice-action replay guard demo. No external services or customer data."""
import hashlib
import json
import sqlite3
import unittest


class Guard:
    def __init__(self, connection):
        self.db = connection
        self.db.execute('CREATE TABLE IF NOT EXISTS actions (tenant TEXT, key TEXT, digest TEXT, result TEXT, PRIMARY KEY (tenant,key))')

    def record(self, tenant, key, invoice, actor_tenant):
        if not tenant or tenant != actor_tenant:
            raise PermissionError('tenant mismatch')
        if not key or len(key) > 128:
            raise ValueError('invalid key')
        if set(invoice) != {'invoice_id', 'amount_paise'} or not isinstance(invoice['invoice_id'], str) or not invoice['invoice_id']:
            raise ValueError('invalid invoice')
        if type(invoice['amount_paise']) is not int or invoice['amount_paise'] <= 0:
            raise ValueError('invalid amount')
        digest = hashlib.sha256(json.dumps(invoice, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        result = json.dumps({'status': 'recorded', 'invoice_id': invoice['invoice_id']}, sort_keys=True)
        with self.db:
            inserted = self.db.execute('INSERT OR IGNORE INTO actions VALUES (?,?,?,?)', (tenant, key, digest, result)).rowcount
            old_digest, old_result = self.db.execute('SELECT digest,result FROM actions WHERE tenant=? AND key=?', (tenant, key)).fetchone()
            if old_digest != digest:
                raise ValueError('idempotency key reused with different payload')
        return {'replayed': not bool(inserted), 'result': json.loads(old_result)}


class Tests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.g = Guard(self.db)
        self.invoice = {'invoice_id': 'demo-001', 'amount_paise': 15000}

    def test_first(self):
        self.assertFalse(self.g.record('a', 'k', self.invoice, 'a')['replayed'])

    def test_replay(self):
        first = self.g.record('a', 'k', self.invoice, 'a')
        second = self.g.record('a', 'k', self.invoice, 'a')
        self.assertTrue(second['replayed'])
        self.assertEqual(first['result'], second['result'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM actions').fetchone()[0], 1)

    def test_conflict(self):
        self.g.record('a', 'k', self.invoice, 'a')
        with self.assertRaises(ValueError):
            self.g.record('a', 'k', dict(self.invoice, amount_paise=1), 'a')

    def test_tenant_denied(self):
        with self.assertRaises(PermissionError):
            self.g.record('a', 'k', self.invoice, 'b')
        self.assertEqual(self.db.execute('SELECT count(*) FROM actions').fetchone()[0], 0)

    def test_tenant_isolation(self):
        self.g.record('a', 'k', self.invoice, 'a')
        self.assertFalse(self.g.record('b', 'k', self.invoice, 'b')['replayed'])

    def test_bool_amount_denied(self):
        with self.assertRaises(ValueError):
            self.g.record('a', 'k', dict(self.invoice, amount_paise=True), 'a')

    def test_bad_amounts(self):
        for amount in [0, -1, 1.5, '100']:
            with self.assertRaises(ValueError):
                self.g.record('a', 'k', dict(self.invoice, amount_paise=amount), 'a')

    def test_empty_key(self):
        with self.assertRaises(ValueError):
            self.g.record('a', '', self.invoice, 'a')

    def test_canonical_order(self):
        self.g.record('a', 'k', self.invoice, 'a')
        self.assertTrue(self.g.record('a', 'k', dict(reversed(list(self.invoice.items()))), 'a')['replayed'])

    def test_database_reopen(self):
        self.g.record('a', 'k', self.invoice, 'a')
        self.assertTrue(Guard(self.db).record('a', 'k', self.invoice, 'a')['replayed'])

    def tearDown(self):
        self.db.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
