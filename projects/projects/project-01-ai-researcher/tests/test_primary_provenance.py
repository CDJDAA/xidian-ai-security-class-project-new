import hashlib
from types import SimpleNamespace

import pytest

from research_agent.primary_sources import verify_provenance,primary_fingerprints
from research_agent.obsidian_ideation import writing_signature


def test_provenance_checks_actual_hash_page_and_quote(tmp_path,monkeypatch):
    path=tmp_path/'paper.pdf';path.write_bytes(b'pdf fixture')
    text='Actual complete evidence on this PDF page.'
    proof=[dict(pdf_path=str(path),pdf_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),pdf_page=1,
        excerpt=text,excerpt_sha256=hashlib.sha256(text.encode()).hexdigest())]
    monkeypatch.setattr('pypdf.PdfReader',lambda _:SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda:text)]))
    verify_provenance(proof)
    path.write_bytes(b'changed PDF')
    with pytest.raises(ValueError,match='PDF已变化'):verify_provenance(proof)
    proof[0]['pdf_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    proof[0]['excerpt']='not present in the PDF'
    proof[0]['excerpt_sha256']=hashlib.sha256(proof[0]['excerpt'].encode()).hexdigest()
    with pytest.raises(ValueError,match='页码或原文'):verify_provenance(proof)
    with pytest.raises(ValueError,match='缺少PDF'):verify_provenance([])


def test_pdf_changes_invalidate_signature_and_path_escape_is_rejected(tmp_path,monkeypatch):
    (tmp_path/'note.md').write_text('---\npdf: paper.pdf\n---',encoding='utf-8')
    (tmp_path/'paper.pdf').write_bytes(b'original')
    inputs=dict(prompt='same question',selected_sources=[{'path':'note.md'}])
    monkeypatch.setenv('OBSIDIAN_VAULT_PATH',str(tmp_path));monkeypatch.setenv('OBSIDIAN_STRUCTURED_WRITING','true')
    first=writing_signature(inputs,'model')
    (tmp_path/'paper.pdf').write_bytes(b'revised')
    assert writing_signature(inputs,'model')!=first
    with pytest.raises(ValueError):primary_fingerprints({'selected_sources':[{'path':'../escape.md'}]},tmp_path)
