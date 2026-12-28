from api.services import local_review_runner as local
from api.services import review_bridge as bridge
import pytest

def test_partial_job_has_deduplication_and_never_starts_full_worker(tmp_path,monkeypatch):
    report=tmp_path/'report.md';evidence=tmp_path/'selected_evidence.md'
    report.write_text('| C1 | statement | S1 | E1 | note | scope | sec | gap |',encoding='utf-8')
    evidence.write_text('Source note: a.md\nSource note SHA-256: h\n[Evidence E1 | source S1 | kind note_analysis]\nstatement',encoding='utf-8')
    monkeypatch.setattr(bridge,'report_files',lambda *a:(tmp_path,report,evidence))
    monkeypatch.setattr(bridge,'task_root',lambda:tmp_path)
    threads=[]
    class Thread:
        def __init__(self,**kwargs):threads.append(kwargs)
        def start(self):pass
    monkeypatch.setattr(local.threading,'Thread',Thread)
    bridge.ACTIVE.clear()
    try:
        first=local.start('report','qwen3.7-flash',['C1'])
        second=local.start('report','qwen3.7-flash',['C1'])
        assert first['id']==second['id'] and len(threads)==1
        assert first['scope']=='partial'
        assert threads[0]['target']==local.worker
        with pytest.raises(ValueError):local.start('report','qwen3.7-flash',['C99'])
    finally:bridge.ACTIVE.clear()
