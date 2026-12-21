import asyncio
import tempfile
import unittest
from app.continuum.durable import Store, JobError
from app.continuum.worker import tick

class Continuity(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.now=[1000]
        self.path=self.temp.name+"/jobs.sqlite3"
        self.store=Store(self.path,url="",clock=lambda:self.now[0])
    def tearDown(self): self.temp.cleanup()
    def task(self):
        return self.store.create("A","Escrever documento","brief","document",2)
    def test_complete_after_restart(self):
        task=self.task()
        async def run(p): return "conteúdo sintético"
        for _ in range(4):
            store=Store(self.path,url="",clock=lambda:self.now[0])
            self.assertTrue(asyncio.run(tick(store,run)))
        job=self.store.get("A",task["id"])
        self.assertEqual(job["status"],"review")
        self.assertEqual(len(job["parts"]),4)
        self.assertEqual(self.store.decide("A",task["id"],"approve")["status"],"approved")
    def test_isolation(self):
        task=self.task()
        self.assertEqual(self.store.list("B"),[])
        with self.assertRaises(JobError): self.store.get("B",task["id"])
        with self.assertRaises(JobError): self.store.decide("B",task["id"],"cancel")
    def test_lease_expiration_and_fencing(self):
        task=self.task(); first=self.store.claim()
        self.assertIsNone(self.store.claim())
        self.now[0]+=151; second=self.store.claim()
        self.assertFalse(self.store.checkpoint(first,"old"))
        self.assertTrue(self.store.checkpoint(second,"new"))
        self.assertEqual(self.store.get("A",task["id"])["parts"],["new"])
    def test_cancel_inflight(self):
        t=self.task(); j=self.store.claim()
        self.store.decide("A",t["id"],"cancel")
        self.assertFalse(self.store.checkpoint(j,"late"))
        self.assertEqual(self.store.get("A",t["id"])["status"],"cancelled")
    def test_bounded_retry(self):
        t=self.task()
        for _ in range(3): self.store.fail(self.store.claim())
        self.assertEqual(self.store.get("A",t["id"])["status"],"failed")
        self.assertIsNone(self.store.claim())
        self.assertEqual(self.store.decide("A",t["id"],"redo")["parent"],t["id"])
    def test_quota(self):
        self.task(); self.task()
        with self.assertRaises(JobError): self.task()
    def test_heartbeat(self):
        self.assertFalse(self.store.worker_online())
        self.store.beat();self.assertTrue(self.store.worker_online())
        self.now[0]+=180;self.assertFalse(self.store.worker_online())

if __name__=="__main__":unittest.main()
