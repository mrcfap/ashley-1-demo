import pytest
from app.operations.continuous import ContinuousStore,free_fall

def test_memory(tmp_path):
    s=ContinuousStore(tmp_path/'db'); i=s.remember(1,'Pitu','animal','cachorro',True)
    assert s.recall(1,'Pitu')[0]['id']==i
    assert not s.recall(2,'Pitu'); assert not s.forget(2,i); assert s.forget(1,i)
    with pytest.raises(ValueError): s.remember(1,'a','b','c',False)

def test_job(tmp_path):
    s=ContinuousStore(tmp_path/'db'); i=s.enqueue(1,dict(baseline={'a':1,'b':2},edges=[['a','b',2]],interventions={'a':3}))
    assert s.job(2,i) is None; assert s.tick(); assert s.job(1,i)['status']=='done'; assert not s.tick()

def test_watch(tmp_path):
    s=ContinuousStore(tmp_path/'db'); s.watch(1,'latency_ms',100)
    assert s.observe(1,'latency_ms',101); assert not s.observe(1,'latency_ms',102); assert not s.observe(2,'latency_ms',102)
    s.observe(1,'latency_ms',99); assert s.observe(1,'latency_ms',101); assert len(s.alerts(1))==2

def test_physics():
    assert free_fall(2)['distance_m']==pytest.approx(19.6133)
    with pytest.raises(ValueError): free_fall(-1)
