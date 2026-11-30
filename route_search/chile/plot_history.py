"""Plot the published monthly aggregate and its release lag; requires matplotlib."""

import csv
from calendar import monthrange
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt


def main():
    base = Path(__file__).parent
    with (base / 'monthly.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r['reference_month'])
    months = [date.fromisoformat(r['reference_month'] + '-01') for r in rows]
    prices = [float(r['usd_per_gross_kg']) for r in rows]
    delay = [(date.fromisoformat(r['conservative_known_on']) -
              m.replace(day=monthrange(m.year, m.month)[1])).days for m,r in zip(months, rows)]
    fig, (price, lag) = plt.subplots(2, 1, figsize=(11.6, 6.4), sharex=True,
                                    gridspec_kw={'height_ratios': (2.4, 1)})
    fig.subplots_adjust(left=.095, right=.965, top=.80, bottom=.17, hspace=.33)
    fig.text(.095,.935, 'Santiago to Miami  |  Declared air freight cost', fontsize=21,
             fontweight='bold',color='#152f40')
    fig.text(.095,.879, 'Monthly freight divided by gross kilograms  ·  USD-denominated DDP declarations',
             fontsize=11, color='#4d6570')
    for ax in (price, lag):
        ax.spines[['top', 'left', 'right']].set_visible(False)
        ax.spines['bottom'].set_color('#bbc7cc')
        ax.tick_params(axis='both', length=0, pad=7, colors='#435866')
        ax.grid(axis='y', color='#dce4e6', lw=.75)
        ax.set_axisbelow(True)
    price.plot(months, prices, color='#007c76', marker='o', lw=2, ms=3.7)
    price.set_ylabel('USD / gross kg', color='#345361')
    i = prices.index(max(prices))
    price.annotate(f'{months[i]:%b %Y}: ${prices[i]:.2f}', (months[i],prices[i]),
                   xytext=(-7,10),textcoords='offset points',ha='right',color='#00655f',fontsize=9)
    price.margins(y=.19,x=.02)
    lag.bar(months, delay, width=16, color='#7f9baa')
    lag.set_ylabel('Release lag\n(days after month-end)',fontsize=9,color='#345361')
    lag.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1,4,7,10)))
    lag.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    fig.text(.095,.045,'Source: Servicio Nacional de Aduanas, Chile. Publication lag uses the later of the portal creation and modification dates.',fontsize=8.5,color='#556b74')
    fig.savefig(base/'history.png', dpi=145, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    main()
