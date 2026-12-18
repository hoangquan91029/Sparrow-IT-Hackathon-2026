"""Draw the saved FT sample-662 task schedule from mau-662.json."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

folder = Path(__file__).resolve().parent
record = json.loads((folder / 'mau-662.json').read_text())
fig, ax = plt.subplots(figsize=(12, 4.3), dpi=180)
fig.patch.set_facecolor('white')
ax.set_facecolor('#f5f8fa')
for job in record['jobs']:
    y = 2 - job['slot']
    a, b, c = (job[k] for k in ['start', 'compression', 'end'])
    ax.broken_barh([(a, b-a)], (y-.29, .58), facecolors='#246c88')
    ax.broken_barh([(b, c-b)], (y-.29, .58), facecolors='#dc8c35')
    label = 'K'+str(job['k'])
    if job['init'] == 'core':
        label += ' Core'
    elif job['init'] == 'original':
        label += ' mặc định'
    ax.text((a+c)/2, y, label, ha='center', va='center', fontsize=10, color='white', weight='bold')
ax.axvline(90, color='#a54632', linestyle='--', linewidth=1.4)
ax.text(89, 2.54, '90 giây\nNgừng mở việc mới', ha='right', va='center', fontsize=10, color='#963f2f')
ax.set_xlim(0,120)
ax.set_ylim(-.6,2.9)
ax.set_yticks([2,1,0],['Luồng 1','Luồng 2','Luồng 3'])
ax.set_xticks(range(0,121,10))
ax.set_xlabel('Thời gian từ đầu lượt chạy (giây)', fontsize=11)
ax.set_title('FT trên mẫu 662 — 8 tác vụ được giao cho 3 luồng', loc='left', fontsize=15, weight='bold', pad=15, color='#183e56')
ax.set_axisbelow(True)
ax.grid(axis='x',color='#dce5e9',linewidth=.7)
for spine in ax.spines.values():
    spine.set_visible(False)
ax.tick_params(length=0,labelsize=10,pad=7)
ax.legend(handles=[Patch(color='#246c88',label='Tìm kiếm / khám phá'),Patch(color='#dc8c35',label='Nén khối')],loc='upper left',bbox_to_anchor=(0,-.23),frameon=False,ncol=2)
fig.tight_layout()
fig.savefig(folder/'ft-lich-662.png',dpi=180,bbox_inches='tight',facecolor='white')
