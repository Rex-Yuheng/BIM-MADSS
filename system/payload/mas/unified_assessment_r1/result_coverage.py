"""Presentation coverage from saved domain results; no scientific arithmetic."""
MODULES = ('A1-A3', 'B4', 'C3', 'C4')


def module_coverage(env):
    values = (env or {}).get('module_totals') or {}
    coverage = {}
    for key in MODULES:
        row = values.get(key) or {}
        coverage[key] = row.get('coverage_status', row.get('status', 'unknown'))
    return coverage


def combine_module_coverage(metrics):
    result = {}
    for key in MODULES:
        states = [(row.get('module_coverage') or {}).get(key, 'unknown') for row in metrics]
        result[key] = ('available' if states and all(s == 'available' for s in states) else
                       'partial' if any(s in ('available', 'partial') for s in states) else 'unknown')
    return result


def cost_coverage(ledger):
    ledger = ledger or {}
    rows = {row['category']: row for row in ledger.get('categories', [])}
    result = {}
    for name in ('initial_installation', 'replacement_installation', 'maintenance',
                 'scaffolding', 'demolition', 'disposal'):
        row = rows.get(name) or {}
        state = row.get('display_status') or row.get('status') or 'unknown'
        if state == 'unknown' and row.get('known_present_value_subtotal') is not None:
            state = 'partial'
        result[name] = {'project_shared_separately': 'shared', 'inseparable_joint_charge': 'joint',
                        'included_in_installation': 'included'}.get(state, state)
    # A shared amount is referenced, never allocated to an individual component.
    if ledger.get('shared_building_work_packages'):
        result['scaffolding'] = 'shared'
    joint = ledger.get('combined_demolition_disposal') or {}
    if joint.get('cashflow_ids') and joint.get('independently_separable') is False:
        for name in ('demolition', 'disposal'):
            if result[name] not in ('available', 'not_required'):
                result[name] = 'joint_partial' if joint.get('display_status') != 'available' else 'joint'
    return result
