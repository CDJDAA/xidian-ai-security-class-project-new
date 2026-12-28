"""Deterministic checks on explicitly structured facts, not free-text truth scoring."""

def check_fact(claim,source):
    issues=[]
    for key in ('metric','attribution','denominator','baseline'):
        if key in claim and key in source and claim[key]!=source[key]:issues.append(key+'_mismatch')
    if source.get('observed_successes')==0 and claim.get('zero_risk') is True:issues.append('zero_observation_is_not_zero_risk')
    if not set(source.get('required_assumptions',[])).issubset(claim.get('assumptions',[])):
        issues.append('missing_assumptions')
    if claim.get('quote') and claim['quote'] not in source.get('text',''):
        issues.append('noncontiguous_quote')
    if claim.get('requested_addition') and claim['requested_addition'] in source.get('manuscript',''):
        issues.append('already_addressed')
    return issues
