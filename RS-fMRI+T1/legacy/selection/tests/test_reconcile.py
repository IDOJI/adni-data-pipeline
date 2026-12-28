"""Exercise the archived IDA comparison independently of study execution."""
from importlib import import_module
from support.tests.test_image_selection import mixed_search, read, selection, write


def test_reconciliation_reports_omitted_ids(tmp_path):
    reconcile = import_module('legacy.selection.code._01_08_reconcile').reconcile
    _, _, out = mixed_search(tmp_path)
    legacy={}
    for mod, keys in [('T1',['100']),('EPI',['201','207','999'])]:
        legacy[mod]=tmp_path/(mod+'-legacy.csv')
        write(legacy[mod],[dict(image_id=i,PTID='999_S_9999',STUDY_DATE='2020-01-01') for i in keys])
    compare=tmp_path/'compare'
    stats=reconcile(out/selection.NAMES['receipt'],legacy,compare)['summary']
    assert stats['changed']==4 and stats['unexplained']==0
    changed={r['IMAGE_ID']:r for r in read(compare/'changed-images.csv')}
    assert changed['100']['REASON'].startswith('not_in_selected_pair;')
    assert changed['999']['REASON']=='absent_from_supplied_search_exports'
    assert 'perfusion' in changed['201']['REASON']
