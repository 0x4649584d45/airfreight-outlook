"""Score a saved forecast against a later edition of the same monthly DUS table."""

import argparse
import json
from datetime import date
from pathlib import Path

from model import file_hash, load


def receipt(frozen, data, checked_on):
    frozen=Path(frozen)
    record=json.loads(frozen.read_text(encoding='utf-8'))
    if checked_on <= date.fromisoformat(record['as_of']):
        raise ValueError('Scoring date must be later than the frozen forecast')
    target=record['target']
    entry={'target':target,'checked_on':str(checked_on),'forecast_sha256':file_hash(frozen)}
    actual=next((r for r in load(data) if r.month==target and r.known<checked_on),None)
    if actual is None:
        return dict(entry,status='pending',reason='target version is absent or not yet available before checked_on')
    base=record['prices']['last']; y=actual.value
    return dict(entry,status='scored',actual=y,known_on=str(actual.known),actual_archive_sha256=actual.digest,
                observation='current eligible archive version at scoring; its hash identifies the scored release',
                absolute_errors={k:abs(pred-y) for k,pred in record['prices'].items() if pred is not None},
                actual_change_pct=(y/base-1)*100,
                change_errors_pp={k:abs(pred-y)/base*100 for k,pred in record['prices'].items() if pred is not None})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('frozen',type=Path);p.add_argument('data',type=Path)
    p.add_argument('--checked-on',type=date.fromisoformat,required=True)
    p.add_argument('--receipt',type=Path,help='Optional new receipt; an existing file is never overwritten')
    a=p.parse_args(); output=json.dumps(receipt(a.frozen,a.data,a.checked_on),ensure_ascii=False,indent=2)+'\n'
    if a.receipt:
        with a.receipt.open('x',encoding='utf-8') as f: f.write(output)
    print(output,end='')
