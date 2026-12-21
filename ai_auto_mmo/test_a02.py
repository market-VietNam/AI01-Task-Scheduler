import sqlite3
import unittest
from a02_queue import initialize, enqueue, claim, finish

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        initialize(self.db)

    def test_ten_stores(self):
        ids = [enqueue(self.db,str(i),"job") for i in range(10)]
        self.assertEqual(len(set(ids)),10)
        self.assertEqual(enqueue(self.db,"0","job"),ids[0])
        for i in range(10):
            task = claim(self.db,100)
            self.assertEqual(task["store_id"],str(i))
            self.assertIsNone(claim(self.db,100))
            self.assertTrue(finish(self.db,task,True,101))
        self.assertIsNone(claim(self.db,102))

    def test_retry(self):
        enqueue(self.db,"s","job")
        for now in (100,111,132):
            task = claim(self.db,now)
            self.assertTrue(finish(self.db,task,False,now))
        self.assertIsNone(claim(self.db,1000))
        self.assertEqual(self.db.execute("SELECT state FROM jobs").fetchone()[0],"failed")

    def test_expired_lease(self):
        enqueue(self.db,"s","job")
        task = claim(self.db,100)
        self.assertIsNone(claim(self.db,161))
        self.assertFalse(finish(self.db,task,True,162))
        self.assertEqual(self.db.execute("SELECT state FROM jobs").fetchone()[0],"review")
