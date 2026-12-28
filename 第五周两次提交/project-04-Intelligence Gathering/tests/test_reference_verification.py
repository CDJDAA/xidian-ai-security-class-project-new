import json
import pytest
from api.services import reference_verification as svc

REF={'source_id':'S1','title':'Test Paper','authors':'Jane Doe; John Smith','year':'2024','venue':'Test Journal','doi':'10.1234/example'}
CR={'title':['Test Paper'],'author':[{'given':'Jane','family':'Doe'},{'given':'John','family':'Smith'}],'published-print':{'date-parts':[[2024]]},'container-title':['Test Journal'],'DOI':'10.1234/example'}
OA={'title':'Test Paper','authorships':[{'author':{'display_name':'Jane Doe'}},{'author':{'display_name':'John Smith'}}],'publication_year':2024,'primary_location':{'source':{'display_name':'Test Journal'}},'doi':'https://doi.org/10.1234/example'}

def mock_fetch(url,params=None):return {'status':'found','url':url,'data':{'message':CR} if 'crossref' in url else OA}

def test_two_provider_match_does_not_claim_semantic_verification(monkeypatch):
    monkeypatch.setattr(svc,'fetch',mock_fetch)
    row=svc.lookup(REF)
    assert row['status']=='metadata_matched'
    assert len(row['providers'])==2 and '主张' in row['notes'][0]

def test_doi_points_to_different_title(monkeypatch):
    monkeypatch.setattr(svc,'fetch',mock_fetch)
    row=svc.lookup({**REF,'title':'Unrelated invented title'})
    assert row['status']=='needs_fix'

def test_authors_order_discrepancy_is_visible(monkeypatch):
    monkeypatch.setattr(svc,'fetch',mock_fetch)
    row=svc.lookup({**REF,'authors':'John Smith; Jane Doe'})
    assert row['status']=='check_suggested'
    assert any(f['field']=='authors' and f['status']=='difference' for p in row['providers'] for f in p['fields'])

def test_single_source_and_404_are_not_two_source_match(monkeypatch):
    monkeypatch.setattr(svc,'fetch',lambda url,params=None:mock_fetch(url) if 'crossref' in url else {'status':'not_found','url':url})
    assert svc.lookup(REF)['status']=='single_source_or_incomplete'
    monkeypatch.setattr(svc,'fetch',lambda url,params=None:{'status':'not_found','url':url})
    assert svc.lookup(REF)['status']=='unverifiable'

def test_missing_doi_produces_candidates_only(monkeypatch):
    monkeypatch.setattr(svc,'fetch',lambda url,params=None:{'status':'found','url':url,'data':{'message':{'items':[CR]}}})
    row=svc.lookup({**REF,'doi':''})
    assert row['status']=='candidate_only' and 'suggested' not in row

def test_publication_date_variant_does_not_use_doi_year():
    record=svc.crossref({**CR,'published-online':{'date-parts':[[2023]]}})
    assert record['year']=='2024'
    assert next(f for f in svc.compare({**REF,'year':'2023'},record) if f['field']=='year')['status']=='publication_date_variant'

@pytest.fixture
def context(tmp_path,monkeypatch):
    report=tmp_path/'report.md';report.write_text('| C1 | Claim | S1 | E1 |',encoding='utf-8')
    evidence=tmp_path/'selected_evidence.md';evidence.write_text('[Evidence E1 | source S1 | kind note_analysis]\nExact excerpt.',encoding='utf-8')
    monkeypatch.setattr(svc.bridge,'report_files',lambda rid:(tmp_path,report,evidence))
    monkeypatch.setattr(svc.bridge,'project_root',lambda:tmp_path/'vault')
    monkeypatch.setattr(svc,'fetch',mock_fetch)
    return tmp_path,report,evidence

def test_cache_bound_to_metadata_and_report(context):
    directory,report,_=context
    svc.verify('r',[REF])
    assert svc.cached_rows(directory,[REF])['S1']['status']=='metadata_matched'
    assert svc.cached_rows(directory,[{**REF,'title':'changed'}])=={}
    report.write_text('changed',encoding='utf-8')
    assert svc.cached_rows(directory,[REF])=={}

def test_trace_preserves_excerpt_kind_and_missing_pdf_status(context):
    directory,_,_=context
    svc.verify('r',[REF])
    value=svc.trace(directory,[{'chapter_id':'CH1','markdown':'Assertion.[C1]'}],[REF])
    row=value['rows'][0]
    assert row['evidence'][0]['kind']=='note_analysis'
    assert row['originals'][0]['bibliographic_status']=='metadata_matched'
    assert 'no_verified_pdf_page' in row['gaps']

def test_trace_marks_changed_pdf_and_does_not_assign_claim_pages_to_every_source(context):
    directory,report,_=context
    pdf=directory/'paper.pdf';pdf.write_bytes(b'original')
    value={'report_sha256':svc.bridge.sha(report),'bindings':[{'claim_id':'C1','file':'paper.pdf','sha256':svc.bridge.sha(pdf),'pdf_page':2,'quote':'quote'}]}
    (directory/'primary_source_bindings.json').write_text(json.dumps(value),encoding='utf-8')
    chapters=[{'chapter_id':'CH1','markdown':'Assertion.[C1] [E1]'}]
    rows=svc.trace(directory,chapters,[REF])['rows']
    assert rows[0]['pdf_bindings'][0]['status']=='recorded_quote_file_current'
    assert rows[1]['pdf_bindings']==[]
    pdf.write_bytes(b'changed')
    assert svc.trace(directory,chapters,[REF])['rows'][0]['pdf_bindings'][0]['status']=='stale_or_missing_pdf'

def test_validation_rejects_duplicate_sources_and_large_batches():
    with pytest.raises(ValueError):svc.validate_references([REF,REF])
    with pytest.raises(ValueError):svc.verify('r',[{**REF,'source_id':f'S{i}'} for i in range(11)])


def test_verification_endpoint_and_history_mapping(context):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.routers.literature_reviews import router
    app=FastAPI();app.include_router(router)
    client=TestClient(app)
    response=client.post('/literature-reviews/reports/r/reference-verifications',json={'references':[REF]})
    assert response.status_code==200
    assert response.json()['rows'][0]['status']=='metadata_matched'
    assert client.post('/literature-reviews/reports/r/reference-verifications',json={'references':[REF,REF]}).status_code==400
