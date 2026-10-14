"""Chinese PNG/SVG figures from saved CSV only; no model/runtime imports."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

from .analyze import TARGET_LABELS, method_label


COLORS = ['#365D8D', '#8E6B98', '#D77728', '#268474', '#9B4C6F', '#647435']


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def configure_font(font_path=None):
    explicit = font_path or os.environ.get('BUDGETLAB_FONT')
    candidates = [Path(explicit)] if explicit else [Path('C:/Windows/Fonts/msyh.ttc'), Path('/mnt/c/Windows/Fonts/msyh.ttc')]
    name = None
    for candidate in candidates:
        if candidate.is_file():
            font_manager.fontManager.addfont(str(candidate))
            name = font_manager.FontProperties(fname=str(candidate)).get_name()
            break
    if name is None and explicit:
        raise FileNotFoundError(f'Chinese font not found: {explicit}')
    if name is None:
        available = {font.name for font in font_manager.fontManager.ttflist}
        name = next((value for value in ['Noto Sans CJK SC', 'Noto Sans CJK JP', 'WenQuanYi Micro Hei', 'Microsoft YaHei', 'SimHei'] if value in available), None)
    if name is None:
        raise RuntimeError('Chinese font required. Install fonts-noto-cjk on Ubuntu, set BUDGETLAB_FONT to a font file, or use analyze --no-plots.')
    plt.rcParams.update({'font.family': name, 'font.size': 10, 'axes.unicode_minus': False,
                         'axes.spines.top': False, 'axes.spines.right': False, 'svg.fonttype': 'path',
                         'figure.facecolor': 'white', 'savefig.facecolor': 'white'})
    return name


def method_groups(results):
    grouped = {}
    for name, metadata in results['methods'].items():
        grouped.setdefault(method_label(name, metadata), []).append(name)
    for names in grouped.values(): names.sort(key=lambda name: results['methods'][name]['gradient_budget'])
    return grouped


def index_rows(rows, keys):
    indexed = {}
    for row in rows:
        key = tuple(row[field] for field in keys)
        if key in indexed: raise ValueError(f'Duplicate CSV row: {key}')
        indexed[key] = row
    return indexed


def axes_for(targets, height=4.4):
    figure, axes = plt.subplots(1, len(targets), figsize=(7*len(targets), height), squeeze=False)
    return figure, list(axes[0])


def setup_axis(axis, ylabel, *, zero=False):
    axis.set_ylabel(ylabel)
    axis.set_xlabel('每图梯度预算 G')
    axis.grid(color='#DDE3EA', alpha=.7, linewidth=.65)
    axis.set_axisbelow(True)
    if zero: axis.axhline(0, color='#556171', linestyle=':', linewidth=1.2)


def save(figure, output, name, title, footnote, *, legend=True):
    figure.suptitle(title, fontsize=14, fontweight='bold')
    if legend:
        unique = {}
        for axis in figure.axes:
            handles, labels = axis.get_legend_handles_labels()
            for handle, label in zip(handles, labels): unique.setdefault(label, handle)
        if unique:
            figure.legend(unique.values(), unique.keys(), loc='lower center', bbox_to_anchor=(.5,.055), ncol=min(3,len(unique)), frameon=False)
    figure.text(.5,.012,footnote,ha='center',va='bottom',fontsize=8,color='#596575')
    figure.tight_layout(rect=(0,.19,1,.93))
    figure.savefig(output/f'{name}.png',dpi=300)
    figure.savefig(output/f'{name}.svg')
    plt.close(figure)


def generate(run, output, *, comparisons_path=None, font_path=None):
    run, output = Path(run).resolve(), Path(output).resolve()
    if output.exists(): raise FileExistsError(f'Figure directory already exists: {output}')
    if output.is_relative_to(run): raise ValueError('Put figures outside the immutable source run')
    filenames = ['summary.csv','per_seed.csv','comparisons.csv','results.json','config.frozen.json']
    before = {name:sha(run/name) for name in filenames}
    config = json.loads((run/'config.frozen.json').read_text(encoding='utf-8'))
    results = json.loads((run/'results.json').read_text(encoding='utf-8'))
    targets = list(results['targets'])
    if not targets: raise ValueError('No target models recorded')
    summary_rows, seed_rows = read_csv(run/'summary.csv'), read_csv(run/'per_seed.csv')
    summary = index_rows(summary_rows,('target','subset','method'))
    seed_index = index_rows(seed_rows,('target','subset','method','seed'))
    comparisons = read_csv(comparisons_path or run/'comparisons.csv')
    main_subset = 'full1000' if 'full1000' in results['subsets'] else next(iter(results['subsets']))
    groups = method_groups(results)
    colors = {label:COLORS[i%len(COLORS)] for i,label in enumerate(groups)}
    font = configure_font(font_path)
    output.mkdir(parents=True, exist_ok=False)
    stems = []

    fig, axes = axes_for(targets)
    for target, axis in zip(targets,axes):
        for label, names in groups.items():
            x = [results['methods'][n]['gradient_budget'] for n in names]
            records = [summary[(target,main_subset,n)] for n in names]
            y = [100*float(r['asr']) for r in records]
            axis.plot(x,y,'o-',label=label,color=colors[label],markersize=4)
            if results['methods'][names[0]]['method']=='bsr':
                axis.fill_between(x,[100*float(r['asr_seed_min']) for r in records],
                                  [100*float(r['asr_seed_max']) for r in records],color=colors[label],alpha=.12)
        axis.set_title(TARGET_LABELS.get(target,target)); setup_axis(axis,'条件迁移攻击成功率（%）'); axis.set_ylim(0,100)
    save(fig,output,'01_asr','相同梯度预算下的迁移成功率','BSR阴影为已实现攻击种子的最小–最大范围，不是置信区间。连线仅帮助阅读。')
    stems.append('01_asr')

    def pair_group(rows):
        grouped = {}
        for row in rows:
            a,b=row['method_a'],row['method_b']
            if a not in results['methods'] or b not in results['methods']: raise ValueError('Comparison method missing from metadata')
            key=(method_label(a,results['methods'][a]),method_label(b,results['methods'][b]))
            grouped.setdefault(key,[]).append(row)
        return grouped

    def draw_gains(name,selected,title):
        if not selected: return
        fig,axes=axes_for(targets)
        pair_labels=list(dict.fromkeys(pair_group(selected)))
        for target,axis in zip(targets,axes):
            for index,(pair,records) in enumerate(pair_group([r for r in selected if r['target']==target]).items()):
                records.sort(key=lambda r:int(r['gradient_budget']))
                x=np.array([int(r['gradient_budget']) for r in records])
                y=np.array([100*float(r['difference_a_minus_b']) for r in records])
                lower=np.array([100*float(r['ci95_lower']) if r['ci95_lower'] else np.nan for r in records])
                upper=np.array([100*float(r['ci95_upper']) if r['ci95_upper'] else np.nan for r in records])
                color=COLORS[pair_labels.index(pair)%len(COLORS)]
                # A percentile interval need not contain its point estimate.
                # Draw the saved interval independently rather than clipping it.
                axis.plot(x,y,'o-',linewidth=1.4,markersize=4,color=color,label=pair[0]+' − '+pair[1])
                axis.errorbar(x,(lower+upper)/2,yerr=(upper-lower)/2,fmt='none',capsize=3,
                              elinewidth=.9,color=color,alpha=.7)
            axis.set_title(TARGET_LABELS.get(target,target));setup_axis(axis,'成功率差（百分点）',zero=True)
        save(fig,output,name,title,'误差条为图片配对95%区间，未经多重比较校正；条件于已有模型与攻击种子，不是交叉点区间。')
        stems.append(name)

    original_rows=[r for r in comparisons if r['subset']==main_subset]
    bsr_mi=[r for r in original_rows if results['methods'][r['method_a']]['method']!=results['methods'][r['method_b']]['method']]
    draw_gains('02_gains',bsr_mi,'BSR相对MI的收益与配对区间')
    extra=[r for r in original_rows if results['methods'][r['method_a']]['method']==results['methods'][r['method_b']]['method']]
    draw_gains('03_direct_pairs',extra,'视图数及步长规则的直接对照')
    low=[r for r in bsr_mi if int(r['gradient_budget'])<=40]
    if len({r['gradient_budget'] for r in low})>1: draw_gains('04_low_budget_detail',low,'低预算局部：均值与不确定性')

    bsr_groups={label:names for label,names in groups.items() if results['methods'][names[0]]['method']=='bsr'}
    if bsr_groups:
        fig,axes=plt.subplots(len(targets),len(bsr_groups),figsize=(6.5*len(bsr_groups),4*len(targets)),squeeze=False)
        for row_index,target in enumerate(targets):
            for column,(label,names) in enumerate(bsr_groups.items()):
                axis=axes[row_index,column]
                all_seeds=list(dict.fromkeys(s for n in names for s in results['methods'][n]['seeds']))
                for seed_number,seed in enumerate(all_seeds):
                    observed=[n for n in names if seed in results['methods'][n]['seeds']]
                    x=[results['methods'][n]['gradient_budget'] for n in observed]
                    y=[100*float(seed_index[(target,main_subset,n,str(seed))]['asr']) for n in observed]
                    axis.plot(x,y,'o-',markersize=3,label=f'攻击种子 {seed}',color=COLORS[seed_number%len(COLORS)])
                axis.set_title(TARGET_LABELS.get(target,target)+' | '+label);setup_axis(axis,'条件迁移成功率（%）')
        save(fig,output,'05_seeds','真实攻击种子的结果波动','显示全部已有种子；样本波动不等于总体重复性保证，固定采样种子不承诺CUDA逐位一致。')
        stems.append('05_seeds')

    # Generation costs are repeated across targets/subsets; verify then take once.
    times = {}
    for row in summary_rows:
        value=float(row['mean_attack_seconds']); previous=times.setdefault(row['method'],value)
        if not np.isclose(previous,value,rtol=0,atol=1e-9): raise ValueError('Repeated generation times differ across targets/subsets')
    fig,axes=plt.subplots(1,1+len(targets),figsize=(6.3*(1+len(targets)),4.5),squeeze=False)
    for label,names in groups.items():
        budgets=[results['methods'][n]['gradient_budget'] for n in names]
        seconds=[times[n] for n in names]
        axes[0,0].plot(budgets,seconds,'o-',color=colors[label],label=label,markersize=4)
        for target,axis in zip(targets,axes[0,1:]):
            axis.plot(seconds,[100*float(summary[(target,main_subset,n)]['asr']) for n in names],
                      'o-',color=colors[label],label=label,markersize=4)
    axes[0,0].set_title('生成成本');setup_axis(axes[0,0],'完整集合生成耗时（秒／种子）')
    for target,axis in zip(targets,axes[0,1:]):
        axis.set_title(TARGET_LABELS.get(target,target));axis.set_xlabel('完整集合生成耗时（秒／种子）');axis.set_ylabel('条件迁移成功率（%）');axis.grid(alpha=.3)
    save(fig,output,'06_time','相同梯度预算不等于相同耗时','时间为完整集合每种子平均生成成本，跨目标/子集复用；不含预热与模型评价，时间曲线不是等时间攻击实验。')
    stems.append('06_time')
    # Compare overlapping image subsets without pretending they are repeats.
    subsets=list(results['subsets'])
    other_subset='new800' if main_subset!='new800' and 'new800' in subsets else next((s for s in subsets if s!=main_subset),None)
    if other_subset and bsr_groups:
        mi_candidates={}
        for name,metadata in results['methods'].items():
            if metadata['method']=='mi': mi_candidates.setdefault(metadata['gradient_budget'],[]).append(name)
        baseline={g:sorted(names,key=lambda n:(not n.endswith('_fixed_step'),n))[0] for g,names in mi_candidates.items()}
        subset_index=index_rows(comparisons,('target','subset','method_a','method_b'))
        fig,axes=plt.subplots(len(targets),len(bsr_groups),figsize=(6.5*len(bsr_groups),4*len(targets)),squeeze=False)
        for row_index,target in enumerate(targets):
            for column,(label,names) in enumerate(bsr_groups.items()):
                axis=axes[row_index,column]
                baseline_labels=[]
                for subset,color,style in [(main_subset,'#365D8D','-'),(other_subset,'#D77728','--')]:
                    records=[]
                    for name in names:
                        g=results['methods'][name]['gradient_budget']
                        if g not in baseline: continue
                        key=(target,subset,name,baseline[g])
                        if key in subset_index:
                            records.append(subset_index[key]);baseline_labels.append(method_label(baseline[g],results['methods'][baseline[g]]))
                    if not records: continue
                    x=np.array([int(r['gradient_budget']) for r in records]);y=np.array([100*float(r['difference_a_minus_b']) for r in records])
                    lower=np.array([100*float(r['ci95_lower']) for r in records]);upper=np.array([100*float(r['ci95_upper']) for r in records])
                    axis.plot(x,y,marker='o',linestyle=style,label=subset,color=color,markersize=3)
                    axis.errorbar(x,(lower+upper)/2,yerr=(upper-lower)/2,fmt='none',color=color,capsize=2,alpha=.6)
                axis.set_title(TARGET_LABELS.get(target,target)+' | '+label+' − '+('/'.join(dict.fromkeys(baseline_labels)) or 'MI'))
                setup_axis(axis,'成功率差（百分点）',zero=True)
        save(fig,output,'07_subsets','图片集合敏感性','两集合有重叠，不能作为独立确认；原图片区间条件于已有种子，图示基线优先选固定步长MI。')
        stems.append('07_subsets')
    after={name:sha(run/name) for name in filenames}
    if before!=after: raise RuntimeError('Original files changed while plotting')
    manifest={'source_sha256':before,'script_sha256':sha(__file__),'font':font,'figures':stems,
              'matplotlib':matplotlib.__version__,'real_numeric_budget_spacing':True,
              'model_inference_calls':0,'attacks_generated':0,'api_calls':0,
              'artifacts_sha256':{p.name:sha(p) for p in sorted(output.iterdir()) if p.suffix in ['.png','.svg']}}
    if comparisons_path: manifest['comparisons_sha256']=sha(comparisons_path)
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return manifest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--comparisons',type=Path)
    parser.add_argument('--font',type=Path)
    args=parser.parse_args(argv)
    result=generate(args.run,args.output,comparisons_path=args.comparisons,font_path=args.font)
    print(f"FIGURES_COMPLETE groups={len(result['figures'])} output={args.output.resolve()}")


if __name__=='__main__': main()
