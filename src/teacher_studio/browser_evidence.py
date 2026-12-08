"""Keep deliberate interruptions separate from settled gameplay observations."""

def observed_actions(report):
    rows=[]
    for a in report.get('action_trace',[]):
        if a.get('status')!='PASS' or not a.get('before') or not a.get('after'):
            continue
        before,after=a['before'],a['after']
        pending=a.get('waited_for_settle') is False
        rows.append({
            'action':a['action'], 'scenario':a.get('scenario','legacy_unspecified'),
            'observation_kind':'intentional_pending_before_reset' if pending else 'settled' if a.get('waited_for_settle') is True else 'legacy_unspecified',
            'behavior_assertions_checked':a.get('behavior_assertions_checked'),
            'interpretation':'Input dispatched without waiting for animation; reset follows intentionally. This snapshot does not assert delivery or completion failure.' if pending else 'Interpret within this scenario; each scenario may reset the game.',
            'before_progress':before['progress'],'after_progress':after['progress'],
            'completed':after['completed'],'busy':after.get('busy'),
            'target_css_bounds':a.get('target_css_bounds'),
            'new_events':after['events'][len(before['events']):],
        })
    return rows
