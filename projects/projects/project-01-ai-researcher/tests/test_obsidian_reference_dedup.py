from pathlib import Path
from unittest.mock import patch
import pytest
from research_agent.obsidian_ideation import prepare_writing_inputs

@pytest.mark.parametrize('transform', [lambda s:s, lambda s:'\ufeff'+s.replace('\n','\r\n')+'\n'])
def test_duplicate_full_bundle_uses_selected_evidence_only(transform):
    bundle = 'Bundle\n' + 'evidence\n'*25000
    with patch('research_agent.obsidian_ideation.load_obsidian_bundle', return_value=(Path('bundle.md'),bundle,'hash')), patch('research_agent.obsidian_ideation.select_relevant_evidence', return_value=('selected evidence',[])), patch.dict('os.environ', {'OBSIDIAN_MAX_PROMPT_CHARS':'36000'}):
        result = prepare_writing_inputs('research objective', transform(bundle))
        assert result['duplicate_reference_omitted']
        assert len(result['prompt']) < 36000
        assert bundle not in result['prompt']
        assert 'selected evidence' in result['prompt']
        assert result['prompt'] == prepare_writing_inputs('research objective')['prompt']

def test_distinct_supplement_is_kept_and_budget_still_enforced():
    with patch('research_agent.obsidian_ideation.load_obsidian_bundle', return_value=(Path('bundle.md'),'bundle','hash')), patch('research_agent.obsidian_ideation.select_relevant_evidence', return_value=('selected',[])), patch.dict('os.environ', {'OBSIDIAN_MAX_PROMPT_CHARS':'36000'}):
        result = prepare_writing_inputs('objective','additional evidence')
        assert not result['duplicate_reference_omitted']
        assert 'additional evidence' in result['prompt']
        with pytest.raises(ValueError, match='over OBSIDIAN_MAX_PROMPT_CHARS'):
            prepare_writing_inputs('objective','x'*40000)
