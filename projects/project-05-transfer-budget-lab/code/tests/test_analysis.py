"""Portable postprocessing checks using synthetic predictions, not a GPU."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from transfer_budget_lab import analyze
from transfer_budget_lab import multiplicity


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def saved_fixture(root):
    """A nonstandard subset name, one target, three methods and five BSR seeds."""
    ids = list(range(101, 121))
    seed_list = [10, 60, 110, 160, 210]
    methods = {
        'mi_g12_fixed_step': {'method': 'mi', 'seeds': [None], 'gradient_budget': 12, 'views': 1, 'steps': 12, 'alpha_kind': 'fixed_epsilon_over_denominator'},
        'mi_g12': {'method': 'mi', 'seeds': [None], 'gradient_budget': 12, 'views': 1, 'steps': 12, 'alpha_kind': 'epsilon_over_steps'},
        'bsr_m2_g12': {'method': 'bsr', 'seeds': seed_list, 'gradient_budget': 12, 'views': 2, 'steps': 6, 'alpha_kind': 'epsilon_over_steps'},
    }
    predictions, summaries, seed_rows, means = [], [], [], {}
    target, subset, clean = 'synthetic_cnn', 'eval20', np.array([0] * 19 + [1])
    for index, (name, method) in enumerate(methods.items()):
        vectors = []
        numerators = []
        accuracies = []
        for sequence, seed in enumerate(method['seeds']):
            adv = np.array([int((i + sequence) % (3 if index == 0 else 4 if index == 1 else 2) == 0) for i in range(20)])
            vectors.append(adv)
            numerators.append(int((adv[:19] != 0).sum()))
            accuracies.append(float((adv == 0).mean()))
            for image_id, raw, attacked in zip(ids, clean, adv):
                predictions.append({'target': target, 'method': name, 'seed': seed, 'test_id': image_id,
                                    'label': 0, 'clean_prediction': int(raw), 'adversarial_prediction': int(attacked),
                                    'source_clean_prediction': 0, 'source_adversarial_prediction': 1,
                                    'gradient_budget': 12, 'linf': .01, 'in_pilot200': False})
            seed_rows.append({'target': target, 'subset': subset, 'method': name, 'steps': method['steps'],
                              'views': method['views'], 'gradient_budget': 12, 'alpha': .001,
                              'alpha_kind': method['alpha_kind'], 'seed_index': sequence,
                              'robust_accuracy': accuracies[-1], 'asr_numerator': numerators[-1],
                              'asr_denominator': 19, 'asr': numerators[-1]/19, 'seed': seed,
                              'source_asr': 1, 'attack_seconds': 1+index/10})
        means[name] = float(np.mean(numerators)/19)
        summaries.append({'target': target, 'subset': subset, 'method': name, 'steps': method['steps'],
                          'views': method['views'], 'gradient_budget': 12, 'alpha': .001,
                          'alpha_kind': method['alpha_kind'], 'sample_count': 20,
                          'attack_seed_count': len(method['seeds']), 'clean_accuracy': .95,
                          'robust_accuracy': float(np.mean(accuracies)), 'asr_numerator': float(np.mean(numerators)),
                          'asr_denominator': 19, 'asr': means[name],
                          'asr_seed_min': min(numerators)/19, 'asr_seed_max': max(numerators)/19,
                          'asr_seed_std': float(np.std(np.array(numerators)/19, ddof=1)) if len(numerators)>1 else 0,
                          'source_asr': 1, 'mean_attack_seconds': 1+index/10, 'timing_scope': 'Whole selected set'})
    comparisons = [{'target': target, 'subset': subset, 'method_a': 'bsr_m2_g12', 'method_b': name,
                    'gradient_budget': 12, 'sample_count': 20, 'asr_denominator': 19,
                    'asr_a': means['bsr_m2_g12'], 'asr_b': means[name],
                    'difference_a_minus_b': means['bsr_m2_g12']-means[name], 'ci95': [-.4,.4]}
                   for name in ['mi_g12_fixed_step','mi_g12']]
    config = {'source_model': 'synthetic_source', 'target_models': [target], 'batch_size': 4,
              'bootstrap_seed': 123, 'bootstrap_replicates': 10, 'fixed_step_denominator': 10}
    results = {'source': 'synthetic_source', 'targets': {target: {}}, 'methods': methods,
               'subsets': {subset: 20}, 'comparisons': comparisons}
    for name, value in [('results.json',results),('config.frozen.json',config),
                        ('selection.json',{'final_ids':ids,'subsets':{subset:list(range(20))}})]:
        (root/name).write_text(json.dumps(value),encoding='utf-8')
    write_csv(root/'predictions.csv',predictions)
    write_csv(root/'summary.csv',summaries)
    write_csv(root/'per_seed.csv',seed_rows)
    write_csv(root/'comparisons.csv',[{**{k:v for k,v in row.items() if k!='ci95'},'ci95_lower':-.4,'ci95_upper':.4} for row in comparisons])
    return results


class PortableAnalysisTests(unittest.TestCase):
    def test_missing_pair_is_computed_without_replacing_saved_intervals(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            saved_fixture(root)
            context=multiplicity.inspect_run(root,'eval20','all')
            pairs=analyze.complete_pairs(context,multiplicity.load_predictions(context),10)
            self.assertEqual(len(pairs),3)
            saved=[p for p in pairs if p['comparison_origin']=='原运行记录']
            added=[p for p in pairs if p['comparison_origin']=='由保存预测补算']
            self.assertEqual(len(saved),2)
            self.assertTrue(all(p['ci95']==[-.4,.4] for p in saved))
            self.assertEqual((added[0]['method_a'],added[0]['method_b']),('mi_g12_fixed_step','mi_g12'))

    def test_end_to_end_accepts_one_target_five_seeds_and_keeps_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            run=base/'input';run.mkdir()
            saved_fixture(run)
            before={p.name:multiplicity.sha256(p) for p in run.iterdir()}
            output=base/'output'
            result=analyze.analyze_run(run,output,no_plots=True)
            self.assertEqual(result['family_sizes_per_subset'],{'eval20':3})
            self.assertEqual(result['all_pair_comparison_rows'],3)
            self.assertEqual(result['row_counts']['predictions.csv'],140)
            self.assertTrue((output/'report.md').is_file())
            self.assertFalse((output/'figures').exists())
            self.assertEqual(before,{p.name:multiplicity.sha256(p) for p in run.iterdir()})
            with self.assertRaises(FileExistsError): analyze.analyze_run(run,output,no_plots=True)
            with self.assertRaises(ValueError): analyze.analyze_run(run,run/'report',no_plots=True)

    def test_reverse_record_retains_sign_correct_interval_and_seed_counts(self):
        reversed_row=analyze.reverse_comparison({'method_a':'x','method_b':'y','difference_a_minus_b':.2,
                                               'asr_a':.7,'asr_b':.5,'ci95':[.1,.4],
                                               'attack_seed_count_a':3,'attack_seed_count_b':1})
        self.assertEqual(reversed_row['ci95'],[-.4,-.1])
        self.assertEqual(reversed_row['attack_seed_count_a'],1)
        self.assertEqual(reversed_row['asr_a'],.5)

    def test_all_sign_changes_are_reported_without_a_unique_threshold(self):
        methods={'a':{'method':'bsr','views':2},'b':{'method':'mi','alpha_kind':'fixed'}}
        rows=[{'target':'t','subset':'s','method_a':'a','method_b':'b','gradient_budget':g,
               'difference_a_minus_b':delta,'ci95':[-.1,.1]} for g,delta in [(4,-.01),(8,.02),(12,-.03)]]
        described=analyze.describe_crossovers(rows,methods)[0]
        self.assertEqual([f['direction'] for f in described['flips']],['负转正','正转负'])
        self.assertTrue(all(not f['both_endpoint_image_intervals_exclude_zero'] for f in described['flips']))

    def test_importing_analysis_does_not_import_torch(self):
        command=[sys.executable,'-c','import sys; import transfer_budget_lab.analyze; assert "torch" not in sys.modules']
        subprocess.run(command,check=True,capture_output=True,text=True)


if __name__=='__main__': unittest.main()
