"""Portable analysis of saved predictions; never loads a model or an API key."""
from __future__ import annotations

import argparse
import csv
from itertools import combinations
import json
from pathlib import Path
import re
import sys

import numpy as np

from . import multiplicity
from .metrics import paired_bootstrap


TARGET_LABELS = {
    'cifar10_resnet20': 'ResNet20',
    'cifar10_mobilenetv2_x1_0': 'MobileNetV2',
    'cifar10_vgg11_bn': 'VGG11-BN',
}
SUBSET_LABELS = {'full1000': '全部1000张', 'pilot200': '原预实验200张', 'new800': '排除原预实验的800张'}
HEADERS_CN = {
    'target': '目标模型', 'subset': '图片集合', 'method': '方法编号', 'steps': '更新步数T',
    'views': '每步视图数M', 'gradient_budget': '每图梯度预算G', 'alpha': '单步像素步长',
    'alpha_kind': '步长规则', 'sample_count': '集合图片数', 'attack_seed_count': '攻击种子数',
    'clean_accuracy': '原图准确率', 'robust_accuracy': '攻击后准确率',
    'asr_numerator': '攻击成功图片数_种子均值', 'asr_denominator': '目标原图认对数量',
    'asr': '条件攻击成功率', 'asr_seed_min': '种子成功率最低值',
    'asr_seed_max': '种子成功率最高值', 'asr_seed_std': '种子成功率样本标准差',
    'source_asr': '代理白盒攻击成功率', 'mean_attack_seconds': '完整集合每种子平均生成秒数',
    'timing_scope': '计时口径', 'seed_index': '种子序号', 'seed': '攻击基础种子',
    'attack_seconds': '该种子完整集合生成秒数', 'method_a': '方法A编号', 'method_b': '方法B编号',
    'attack_seed_count_a': '方法A种子数', 'attack_seed_count_b': '方法B种子数',
    'asr_a': '方法A成功率', 'asr_b': '方法B成功率', 'difference_a_minus_b': '成功率差_A减B_比例',
    'bootstrap_seed': '统计重采样种子', 'bootstrap_requested': '计划统计重采样次数',
    'bootstrap_valid': '有效统计重采样次数',
    'bootstrap_skipped_zero_denominator': '分母为零而跳过的次数', 'resampling_unit': '统计抽样单位',
    'ci95_lower': '图片配对95%区间下限_比例', 'ci95_upper': '图片配对95%区间上限_比例',
    'test_id': '原测试集图片编号', 'label': '真实类别编号', 'clean_prediction': '目标原图预测类别',
    'adversarial_prediction': '目标攻击后预测类别', 'source_clean_prediction': '代理原图预测类别',
    'source_adversarial_prediction': '代理攻击后预测类别', 'linf': '最大绝对像素扰动',
    'in_pilot200': '属于原200张预实验',
}


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    if not rows:
        raise ValueError('Cannot export an empty table')
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def method_label(name, metadata=None):
    metadata = metadata or {}
    if metadata.get('method') == 'bsr' or name.startswith('bsr_'):
        match = re.search(r'bsr_m(\d+)', name)
        views = metadata.get('views', int(match.group(1)) if match else None)
        return f'BSR（{views}视图）' if views is not None else f'BSR（{name}）'
    return 'MI固定步长' if name.endswith('_fixed_step') or metadata.get('alpha_kind', '').startswith('fixed') else 'MI按步数缩放'


def ordered_methods(methods, budget):
    def order(item):
        name, metadata = item
        if metadata['method'] == 'bsr':
            match = re.search(r'bsr_m(\d+)', name)
            return (0, metadata.get('views', int(match.group(1)) if match else 100000), name)
        return (1, 0 if 'fixed' in metadata.get('alpha_kind', '') or name.endswith('_fixed_step') else 1, name)
    selected = [(name, metadata) for name, metadata in methods.items() if metadata['gradient_budget'] == budget]
    return [name for name, _ in sorted(selected, key=order)]


def reverse_comparison(row):
    result = dict(row)
    result['method_a'], result['method_b'] = row['method_b'], row['method_a']
    result['difference_a_minus_b'] = -row['difference_a_minus_b']
    for left, right in [('asr_a', 'asr_b'), ('attack_seed_count_a', 'attack_seed_count_b')]:
        if left in row and right in row:
            result[left], result[right] = row[right], row[left]
    ci = row.get('ci95')
    result['ci95'] = [-ci[1], -ci[0]] if ci is not None else None
    return result


def complete_pairs(context, predictions, replicates):
    """Fill only missing method pairs using the saved per-image predictions."""
    results, config = context['results'], context['config']
    positions = context['positions']
    labels = predictions['labels'][positions]
    recorded = {(r['target'], r['method_a'], r['method_b']): r for r in context['comparisons']}
    budgets = sorted({m['gradient_budget'] for m in results['methods'].values()})
    pairs = []
    for target in results['targets']:
        clean = predictions['clean'][target][positions]
        for budget in budgets:
            for first, second in combinations(ordered_methods(results['methods'], budget), 2):
                key, reverse_key = (target, first, second), (target, second, first)
                if key in recorded:
                    row = dict(recorded[key], comparison_origin='原运行记录')
                elif reverse_key in recorded:
                    row = dict(reverse_comparison(recorded[reverse_key]), comparison_origin='原记录反向表达')
                else:
                    arrays = [np.stack([predictions['adversarial'][(target, name, seed)][positions]
                                        for seed in results['methods'][name]['seeds']]) for name in (first, second)]
                    paired = paired_bootstrap(labels, clean, arrays[0], arrays[1],
                                              seed=config.get('bootstrap_seed', 20261117), n_bootstrap=replicates)
                    row = {'target': target, 'subset': context['subset'], 'method_a': first, 'method_b': second,
                           'gradient_budget': budget, 'comparison_origin': '由保存预测补算', **paired}
                multiplicity.pair_data(context, predictions, row)
                pairs.append(row)
    return pairs


def describe_crossovers(rows, methods):
    """Describe all observed sign changes without assuming monotonicity."""
    grouped = {}
    for row in rows:
        # Labels distinguish method schedules; budget is deliberately excluded.
        key = (row['target'], row['subset'], method_label(row['method_a'], methods[row['method_a']]),
               method_label(row['method_b'], methods[row['method_b']]))
        grouped.setdefault(key, []).append(row)
    output = []
    for (target, subset, first, second), sequence in grouped.items():
        sequence.sort(key=lambda r: r['gradient_budget'])
        flips = []
        for left, right in zip(sequence, sequence[1:]):
            dl, dr = left['difference_a_minus_b'], right['difference_a_minus_b']
            if dl * dr < 0 and min(abs(dl), abs(dr)) > 1e-12:
                lc, rc = left.get('ci95'), right.get('ci95')
                supported = bool(lc and rc and ((lc[1] < -1e-12 and rc[0] > 1e-12) or (lc[0] > 1e-12 and rc[1] < -1e-12)))
                flips.append({'lower_budget': left['gradient_budget'], 'upper_budget': right['gradient_budget'],
                              'direction': '负转正' if dl < 0 else '正转负',
                              'both_endpoint_image_intervals_exclude_zero': supported})
        output.append({'target': target, 'target_cn': TARGET_LABELS.get(target, target), 'subset': subset,
                       'method_a_cn': first, 'method_b_cn': second, 'flips': flips,
                       'all_sampled_means_positive': all(r['difference_a_minus_b'] > 1e-12 for r in sequence),
                       'all_sampled_means_negative': all(r['difference_a_minus_b'] < -1e-12 for r in sequence)})
    return output


def translate_tables(run, output, config):
    filenames = {'summary.csv': '方法汇总_中文.csv', 'per_seed.csv': '种子明细_中文.csv',
                 'comparisons.csv': '原配对比较_中文.csv', 'predictions.csv': '完整逐图预测_中文.csv'}
    counts = {}
    for source, destination in filenames.items():
        rows, translated = read_csv(run / source), []
        counts[source] = len(rows)
        for row in rows:
            result = {}
            for key, value in row.items():
                if key == 'target': value = TARGET_LABELS.get(value, value)
                elif key == 'subset': value = SUBSET_LABELS.get(value, value)
                elif key == 'alpha_kind':
                    value = f"固定步长ε/{config.get('fixed_step_denominator', 10)}" if value.startswith('fixed') else ('按更新步数ε/T' if 'epsilon_over' in value else value)
                elif key == 'timing_scope': value = '完整集合单种子生成成本，跨目标与集合复用；不含预热和评价'
                elif key == 'resampling_unit': value = '按图片配对抽样，保留全部方法与攻击种子'
                elif key == 'in_pilot200': value = '是' if value == 'True' else '否'
                column = HEADERS_CN.get(key, key)
                if key == 'asr_numerator' and source == 'per_seed.csv': column = '该种子攻击成功图片数'
                result[column] = value
            translated.append(result)
        write_csv(output / destination, translated)
    return counts


def write_summary_report(output, manifest, rows, summary):
    methods = manifest['methods']
    lines = ['# 固定梯度预算实验结果', '',
             '本报告只处理已保存预测，没有运行模型、生成攻击或调用 API。CSV 均为副本，原文件保持不变。', '',
             f"代理：`{manifest['source']}`；目标：{', '.join(TARGET_LABELS.get(t,t) for t in manifest['targets'])}；预算：{manifest['gradient_budgets']}。", '',
             '## 数据与口径', '',
             'ASR 只在目标原图认对样本中计算；攻击后准确率按整个集合计算，二者分母不同。BSR 先在每张图内平均种子，不能取最强种子，也不能把 S×N 当成独立图片。', '',
             '原图片配对区间条件于现有权重和已实现攻击种子。另列的 Holm p 来自按原 batch 聚类的 t 近似，属于事后敏感性分析；Bonferroni 近似同时区间是另一种方法，不称 Holm 区间。未拒绝零差异不表示等效。', '',
             '## 主要集合成功率', '',
             '| 目标 | 预算 | 方法 | ASR | 更新步数 | 视图数 | 每种子生成秒数 |',
             '| --- | ---: | --- | ---: | ---: | ---: | ---: |']
    main_subset = manifest['subsets'][0]
    for row in summary:
        if row['subset'] != main_subset: continue
        name = row['method']
        lines.append(f"| {TARGET_LABELS.get(row['target'],row['target'])} | {row['gradient_budget']} | {method_label(name,methods[name])} | {100*float(row['asr']):.2f}% | {row['steps']} | {row['views']} | {float(row['mean_attack_seconds']):.2f} |")
    lines += ['', '## 采样均值翻转', '', '| 目标 | 集合 | 对照 A−B | 观察 |', '| --- | --- | --- | --- |']
    for item in manifest['crossovers']:
        observed = '；'.join(f"G{x['lower_budget']}–G{x['upper_budget']}（{x['direction']}；{'两端逐点区间均排除零' if x['both_endpoint_image_intervals_exclude_zero'] else '边界证据不足'}）" for x in item['flips']) or '已采样点未观察到均值翻转'
        lines.append(f"| {item['target_cn']} | {SUBSET_LABELS.get(item['subset'],item['subset'])} | {item['method_a_cn']}−{item['method_b_cn']} | {observed} |")
    lines += ['', '该范围不是交叉点的置信区间；不能由连接线推出连续、单调或唯一阈值。不同步长规则与目标的翻转应分别解释。', '',
              '## 全部方法对', '', '单位为百分点，正值表示 A 的 ASR 较高。各集合分别定义完整家族；重叠集合不是独立重复。', '',
              '| 目标 | 集合 | G | A−B | 差值／pp | 图片95%区间／pp | Holm p |',
              '| --- | --- | ---: | --- | ---: | --- | ---: |']
    for row in rows:
        ci = '不可估计' if row['ci95_lower'] is None else f"[{100*row['ci95_lower']:+.2f}, {100*row['ci95_upper']:+.2f}]"
        p = '不可估计' if row['p_holm'] is None else f"{row['p_holm']:.3g}"
        lines.append(f"| {row['target_cn']} | {row['subset_cn']} | {row['gradient_budget']} | {row['comparison_cn']} | {100*row['difference_a_minus_b']:+.2f} | {ci} | {p} |")
    lines += ['', '## 如何继续', '',
              '- 优先确认零附近差异的种子／图片敏感性；所有新设置另存配置与输出目录。',
              '- 共同包含四视图时预算须为4的倍数；双视图单独运行可按2细化。更一般地预算须被所有视图数整除。',
              '- 同时保留已经运行的 MI 步长对照，分开评价视图数和步长日程。',
              '- 时间为完整集合的单种子生成成本，跨目标及子集重复的时间不可加总；同 G 不保证同耗时。', '',
              '## 文件入口', '',
              '- [全部配对CSV](data/all_comparisons.csv)、[方法汇总](data/方法汇总_中文.csv)、[种子明细](data/种子明细_中文.csv)、[原配对表](data/原配对比较_中文.csv)、[完整逐图预测](data/完整逐图预测_中文.csv)。',
              '- [来源、哈希和处理口径](analysis.json)。']
    figures = output / 'figures'
    if figures.exists():
        lines += ['', '## 图表', '']
        for image in sorted(figures.glob('*.png')):
            lines += [f'![{image.stem}](figures/{image.name})', '']
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def analyze_run(run, output, *, no_plots=False, bootstrap_replicates=None):
    run, output = Path(run).resolve(), Path(output).resolve()
    if output.exists(): raise FileExistsError(f'Output already exists: {output}')
    if output.is_relative_to(run): raise ValueError('Put reports outside the immutable source run')
    original = multiplicity.read_json(run / 'results.json')
    config = multiplicity.read_json(run / 'config.frozen.json')
    subsets = list(original.get('subsets', {})) or sorted({r['subset'] for r in original['comparisons']})
    if 'full1000' in subsets: subsets = ['full1000', *[s for s in subsets if s != 'full1000']]
    if not subsets: raise ValueError('No recorded subsets')
    replicates = bootstrap_replicates if bootstrap_replicates is not None else config.get('bootstrap_replicates', 10000)
    multiplicity.positive_int(replicates, 'bootstrap_replicates')
    before = {name: multiplicity.sha256(run / name) for name in ('summary.csv','per_seed.csv','comparisons.csv', *multiplicity.INPUT_FILES)}
    base = multiplicity.inspect_run(run, subsets[0], 'all')
    predictions = multiplicity.load_predictions(base)
    # Fail font/dependency checks before writing a partial report.
    if not no_plots:
        from . import plot
        plot.configure_font()
    output.mkdir(parents=True, exist_ok=False)
    (output / 'data').mkdir()
    (output / 'statistics').mkdir()
    all_rows, all_pairs, family_sizes = [], [], {}
    for subset in subsets:
        context = multiplicity.inspect_run(run, subset, 'all')
        pairs = complete_pairs(context, predictions, replicates)
        context['comparisons'], context['family'] = pairs, 'all_recorded_method_pairs'
        stats = multiplicity.analyse(context)
        stats['preprocessor_sha256'] = multiplicity.sha256(__file__)
        stats['joint_control_across_subsets_claimed'] = False
        multiplicity.write_report(output / 'statistics' / subset, stats)
        family_sizes[subset] = len(pairs)
        by_key = {(r['target'], r['method_a'], r['method_b']): r for r in stats['comparisons']}
        for row in pairs:
            item = by_key[(row['target'], row['method_a'], row['method_b'])]
            ci, simultaneous = row.get('ci95'), item['bonferroni_cluster_t_simultaneous_ci']
            first, second = (method_label(row[key], original['methods'][row[key]]) for key in ('method_a', 'method_b'))
            flat = {key: value for key, value in row.items() if key != 'ci95'}
            flat.update(target_cn=TARGET_LABELS.get(row['target'], row['target']), subset_cn=SUBSET_LABELS.get(subset, subset),
                        method_a_cn=first, method_b_cn=second, comparison_cn=first+' − '+second,
                        ci95_lower=ci[0] if ci else None, ci95_upper=ci[1] if ci else None,
                        p_raw_cluster_t=item['p_raw_cluster_t'], p_holm=item['p_holm'],
                        p_bh_exploratory=item['p_bh_exploratory'], reject_holm=item['reject_holm'],
                        cluster_count=item['cluster_count'], cluster_standard_error=item['cluster_standard_error'],
                        degrees_of_freedom=item['degrees_of_freedom'], multiplicity_family_size=len(pairs),
                        bonferroni_ci_lower=simultaneous[0] if simultaneous else None,
                        bonferroni_ci_upper=simultaneous[1] if simultaneous else None)
            all_rows.append(flat)
        all_pairs.extend(pairs)
    write_csv(output / 'data/all_comparisons.csv', all_rows)
    counts = translate_tables(run, output / 'data', config)
    manifest = {
        'run': str(run), 'source': original.get('source', config.get('source_model', '未记录')),
        'targets': list(original['targets']), 'methods': original['methods'], 'subsets': subsets,
        'gradient_budgets': sorted({m['gradient_budget'] for m in original['methods'].values()}),
        'input_sha256': before, 'row_counts': counts, 'family_sizes_per_subset': family_sizes,
        'all_pair_comparison_rows': len(all_rows), 'extra_pairs_bootstrap_replicates': replicates,
        'headers_cn': HEADERS_CN, 'crossovers': describe_crossovers(all_pairs, original['methods']),
        'postprocessing_model_calls': 0, 'postprocessing_attack_runs': 0, 'api_calls': 0,
        'joint_control_across_subsets_claimed': False,
        'notes': multiplicity.NOTES,
    }
    (output / 'analysis.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    if not no_plots:
        plot.generate(run, output / 'figures', comparisons_path=output / 'data/all_comparisons.csv')
    write_summary_report(output, manifest, all_rows, read_csv(run / 'summary.csv'))
    after = {name: multiplicity.sha256(run / name) for name in before}
    if before != after: raise RuntimeError('Source files changed during analysis')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--no-plots', action='store_true', help='Only statistics and Chinese CSV; no font/Matplotlib required')
    parser.add_argument('--bootstrap-replicates', type=int, help='Only affects newly computed pairs; saved intervals remain unchanged')
    args = parser.parse_args(argv)
    result = analyze_run(args.run, args.output, no_plots=args.no_plots, bootstrap_replicates=args.bootstrap_replicates)
    print(f"ANALYSIS_COMPLETE pairs={result['all_pair_comparison_rows']} output={args.output.resolve()}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
