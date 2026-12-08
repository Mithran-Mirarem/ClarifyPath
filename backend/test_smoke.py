import os
import json
from pathlib import Path

# Keep test records separate from the demo database.
os.environ["CLARIFYPATH_DB"] = str(Path(__file__).with_name(".pytest-clarifypath.sqlite3"))

try:
    from backend.main import app, db
except ImportError:
    from main import app, db

from fastapi.testclient import TestClient

client = TestClient(app)


def test_health():
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'ok'
    assert response.json()['database'] == 'ok'


def test_core_workflow_and_conflict():
    sample = client.get('/api/demo').json()
    created = client.post('/api/projects', json=sample)
    assert created.status_code == 200, created.text
    project = created.json()
    assert len(project['state']['requirements']) >= 5
    assert any(r['status'] == 'missing' for r in project['state']['requirements'])
    assert any(r['status'] == 'unclear' for r in project['state']['requirements'])
    assert len(project['state']['graph']['edges']) > 0
    assert next(r for r in project['state']['requirements'] if r['key']=='source_2')['category'] == 'feature'
    assert all((r['evidence_quote'] is None) or (r['evidence_quote'] in project['request_text']) or r['answer'] == r['evidence_quote'] for r in project['state']['requirements'])
    req = next(r for r in project['state']['requirements'] if r['key'] == 'acceptance')
    answered = client.post(f"/api/projects/{project['id']}/answer", json={'requirement_id':req['id'],'answer':'A customer can find a product, add it to cart and complete a test payment.'})
    assert answered.status_code == 200, answered.text
    answered_req = next(r for r in answered.json()['state']['requirements'] if r['key']=='acceptance')
    assert answered_req['status'] == 'confirmed'
    assert answered_req['evidence_source'] == 'client_answer'
    assert all(q['requirement_id'] != req['id'] for q in answered.json()['state']['questions'])
    conflict = client.post(f"/api/projects/{project['id']}/answer", json={'requirement_id':req['id'],'answer':'All pages must load without errors within two seconds.'})
    assert conflict.status_code == 200, conflict.text
    target = next(r for r in conflict.json()['state']['requirements'] if r['key']=='acceptance')
    assert target['status'] == 'unclear'
    assert target['conflict']['existing'].startswith('A customer')
    resolved = client.post(f"/api/projects/{project['id']}/resolve", json={'requirement_id':req['id'],'choice':'latest'})
    assert resolved.status_code == 200, resolved.text
    target = next(r for r in resolved.json()['state']['requirements'] if r['key']=='acceptance')
    assert target['status'] == 'confirmed' and target['answer'].startswith('All pages')
    assert all(q['requirement_id'] != req['id'] for q in resolved.json()['state']['questions'])
    brief = client.get(f"/api/projects/{project['id']}/brief")
    assert brief.status_code == 200 and 'To be confirmed' in brief.json()['markdown']


def test_revision_comparison():
    sample = client.get('/api/demo').json()
    project = client.post('/api/projects', json=sample).json()
    changed = sample['request_text'].replace('modern e-commerce website','tailored e-commerce platform') + ' The site must support gift cards.'
    revised = client.post(f"/api/projects/{project['id']}/revise", json={'updated_request':changed})
    assert revised.status_code == 200, revised.text
    assert revised.json()['state']['revision_count'] == 2
    assert len(revised.json()['state']['scope_changes']) >= 1
    assert any(r['status']=='unclear' for r in revised.json()['state']['requirements'])
    assert len(revised.json()['state']['questions']) >= 1


def test_static_frontend_is_served():
    assert client.get('/').status_code == 200
    assert 'ClarifyPath' in client.get('/').text
    assert client.get('/app.js').status_code == 200
    assert 'function analyze' in client.get('/app.js').text
    assert client.get('/styles.css').status_code == 200
    assert 'Map this request' in client.get('/').text


def test_exact_source_quote_and_question_queue_refresh():
    text = 'Build a  simple website.\nThe visitor can search products.'
    project = client.post('/api/projects', json={'request_text': text, 'project_type': 'website'}).json()
    source_req = next(r for r in project['state']['requirements'] if r['key'] == 'source_1')
    assert source_req['evidence_quote'] == 'Build a  simple website.'
    # Answer the unclear phrase; it must leave the open question queue.
    answered = client.post(f"/api/projects/{project['id']}/answer", json={'requirement_id':source_req['id'],'answer':'Use a light interface with a maximum of three clicks to reach a product.'}).json()
    assert next(r for r in answered['state']['requirements'] if r['key']=='source_1')['status'] == 'confirmed'
    assert all(q['requirement_id'] != source_req['id'] for q in answered['state']['questions'])


def test_calibration_scenarios_and_mobile_template():
    calibration = client.get('/api/calibration')
    assert calibration.status_code == 200
    data = calibration.json()
    assert len(data['results']) == 3
    assert all('adaptive_first' in item and 'static_first' in item for item in data['results'])
    mobile = client.post('/api/projects', json={'request_text':'Develop an app for field technicians to record inspections and submit reports. Supervisors review each report.', 'project_type':'mobile_app'}).json()
    keys = {r['key'] for r in mobile['state']['requirements']}
    assert {'platform','notifications','acceptance'} <= keys
    assert all(r['acceptance_criteria'] for r in mobile['state']['requirements'])


def test_short_fragment_does_not_create_duplicate_requirement_ids():
    project = client.post('/api/projects', json={'request_text':'Ok. Build a website for a local bakery with a menu and booking form.', 'project_type':'website'}).json()
    ids = [r['id'] for r in project['state']['requirements']]
    assert len(ids) == len(set(ids))


def test_contextual_acceptance_checks_for_field_inspection():
    text = ("Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. "
            "Supervisors should review each report. It must work offline in areas with poor network coverage. "
            "Send a notification when a report is approved. We need an Android release for the first pilot next quarter.")
    project = client.post('/api/projects', json={'request_text': text, 'project_type': 'mobile_app'}).json()
    requirements = project['state']['requirements']
    by_statement = {r['statement']: r for r in requirements}
    inspection = by_statement['Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.']
    review = by_statement['Supervisors should review each report.']
    offline = by_statement['It must work offline in areas with poor network coverage.']
    notification = by_statement['Send a notification when a report is approved.']
    android = by_statement['We need an Android release for the first pilot next quarter.']
    assert 'attach at least one photo' in ' '.join(inspection['acceptance_checks']).lower()
    assert not any('android' in c.lower() for c in inspection['acceptance_checks'])
    assert 'supervisor test account' in ' '.join(review['acceptance_checks']).lower()
    assert 'airplane mode' in ' '.join(offline['acceptance_checks']).lower()
    assert 'does not create a duplicate' in ' '.join(offline['acceptance_checks']).lower()
    assert 'notification' in ' '.join(notification['acceptance_checks']).lower()
    assert not any('supervisor test account' in c.lower() for c in notification['acceptance_checks'])
    assert 'android test device' in ' '.join(android['acceptance_checks']).lower()
    assert all(r['acceptance_criteria_status']=='draft_pending_client_confirmation' for r in requirements)
    assert 'acceptance_criteria_status' in requirements[0]
    brief = client.get(f"/api/projects/{project['id']}/brief").json()['markdown']
    assert 'not agreed acceptance criteria until the client reviews and confirms them' in brief.lower()
    assert 'airplane mode' in brief.lower()
    assert 'verify this requirement against the exact agreed wording' not in brief.lower()


def test_saved_project_receives_acceptance_check_upgrade_on_read():
    sample = client.get('/api/demo').json()
    project = client.post('/api/projects', json=sample).json()
    state = project['state']
    state['acceptance_check_version'] = 1
    for req in state['requirements']:
        req.pop('acceptance_checks', None)
        req.pop('acceptance_criteria_status', None)
        req.pop('acceptance_criteria_label', None)
    with db() as conn:
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(state), project['id']))
    reopened = client.get(f"/api/projects/{project['id']}")
    assert reopened.status_code == 200
    upgraded = reopened.json()['state']['requirements']
    assert all(r.get('acceptance_checks') for r in upgraded)
    assert all(r.get('acceptance_criteria_status') == 'draft_pending_client_confirmation' for r in upgraded)


def test_definition_of_done_is_actionable_and_old_projects_migrate():
    request_text = ("Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. "
                    "Supervisors should review each report. It must work offline in areas with poor network coverage. "
                    "Send a notification when a report is approved. We need an Android release for the first pilot next quarter.")
    project = client.post('/api/projects', json={'request_text': request_text, 'project_type': 'mobile_app'}).json()
    assert project['state']['acceptance_check_version'] == 5
    acceptance = next(r for r in project['state']['requirements'] if r['key'] == 'acceptance')
    checks = acceptance['acceptance_checks']
    combined = ' '.join(checks).lower()
    assert len(checks) == 2
    assert 'supported android device models and android os versions' in combined
    assert 'mandatory end-to-end workflows' in combined
    assert 'measurable performance targets' in combined
    assert 'maximum permitted open-defect severity/count' in combined
    assert 'do not invent' in combined
    assert 'record pass/fail' in combined
    assert '2 seconds' not in combined

    brief = client.get(f"/api/projects/{project['id']}/brief").json()['markdown']
    assert 'supported Android device models and Android OS versions' in brief
    assert 'release-candidate build' in brief
    assert 'pending client confirmation' in brief.lower()

    # Simulate a project stored by the previous ruleset. A read must refresh and persist it.
    with db() as conn:
        row = conn.execute('SELECT state_json FROM projects WHERE id=?', (project['id'],)).fetchone()
        old_state = json.loads(row['state_json'])
        old_state['acceptance_check_version'] = 1
        old_acceptance = next(r for r in old_state['requirements'] if r['key'] == 'acceptance')
        old_acceptance['acceptance_checks'] = ['Agree a short, observable release checklist.']
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(old_state), project['id']))

    migrated = client.get(f"/api/projects/{project['id']}").json()
    migrated_acceptance = next(r for r in migrated['state']['requirements'] if r['key'] == 'acceptance')
    assert migrated['state']['acceptance_check_version'] == 5
    assert 'supported Android device models and Android OS versions' in ' '.join(migrated_acceptance['acceptance_checks'])
    with db() as conn:
        persisted = json.loads(conn.execute('SELECT state_json FROM projects WHERE id=?', (project['id'],)).fetchone()['state_json'])
    assert persisted['acceptance_check_version'] == 5


def test_evidence_and_acceptance_note_typography_is_readable():
    css = client.get('/styles.css').text
    assert '.evidence-box{font-size:12px;line-height:1.75' in css
    assert '.acceptance-draft li{font-size:12px;line-height:1.8' in css
    assert 'ClarifyPath' in client.get('/').text


def test_dependency_map_uses_readable_wrapped_labels():
    root = Path(__file__).resolve().parents[1]
    js = (root / 'frontend' / 'app.js').read_text(encoding='utf-8')
    css = (root / 'frontend' / 'styles.css').read_text(encoding='utf-8')
    assert 'function wrapGraphLabel' in js
    assert 'aria-label="${escapeHtml(label)}"' in js
    assert 'function calculateGraphLayers' in js
    assert 'marker-end="url(#clarifypath-arrow)"' in js
    assert '<title>${escapeHtml(full)}&#10;' in js
    assert 'width="${nodeW}" height="${nodeH}"' in js
    assert '.graph-node text{font-family:var(--font);fill:#fff9ed' in css
    assert 'min-width:740px' in css


def test_mobile_dependency_graph_links_offline_and_all_scope_to_definition_of_done():
    text = ("Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. "
            "Supervisors should review each report. It must work offline in areas with poor network coverage. "
            "Send a notification when a report is approved. We need an Android release for the first pilot next quarter.")
    project = client.post('/api/projects', json={'request_text': text, 'project_type': 'mobile_app'}).json()
    by_statement = {r['statement']: r for r in project['state']['requirements']}
    offline = by_statement['It must work offline in areas with poor network coverage.']
    acceptance = next(r for r in project['state']['requirements'] if r['key'] == 'acceptance')
    roles = next(r for r in project['state']['requirements'] if r['key'] == 'user_roles')
    inspection = by_statement['Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.']
    supervisor = by_statement['Supervisors should review each report.']
    edge_pairs = {(edge['from'], edge['to']) for edge in project['state']['graph']['edges']}
    assert (offline['id'], acceptance['id']) in edge_pairs
    assert (inspection['id'], acceptance['id']) in edge_pairs
    assert (supervisor['id'], acceptance['id']) in edge_pairs
    assert (roles['id'], inspection['id']) in edge_pairs
    assert (roles['id'], supervisor['id']) in edge_pairs
    assert project['state']['graph']['is_acyclic'] is True
    assert project['state']['dependency_graph_version'] == 4


def test_revision_alignment_survives_sentence_insertions_and_preserves_answers():
    original = "Build a website for a bakery. Customers can browse the menu. Staff can update daily specials."
    project = client.post('/api/projects', json={'request_text': original, 'project_type': 'website'}).json()
    customer_req = next(r for r in project['state']['requirements'] if r['statement'] == 'Customers can browse the menu.')
    answer_response = client.post(
        f"/api/projects/{project['id']}/answer",
        json={'requirement_id': customer_req['id'], 'answer': 'Customers can browse menu categories and item descriptions.'},
    )
    assert answer_response.status_code == 200
    revised_text = "Add a contact form for catering enquiries. " + original
    revised = client.post(f"/api/projects/{project['id']}/revise", json={'updated_request': revised_text})
    assert revised.status_code == 200, revised.text
    state = revised.json()['state']
    preserved = next(r for r in state['requirements'] if r['statement'] == 'Customers can browse the menu.')
    assert preserved['id'] == customer_req['id']
    assert preserved['status'] == 'confirmed'
    assert preserved['answer'] == 'Customers can browse menu categories and item descriptions.'
    source_changes = [change for change in state['scope_changes'] if str(change.get('key', '')).startswith('source_')]
    assert sum(change['type'] == 'added' for change in source_changes) == 1
    assert not any(change['type'] == 'removed' for change in source_changes)
    assert not any(change['type'] == 'changed' for change in source_changes)
    live_ids = {r['id'] for r in state['requirements']}
    for change in state['scope_changes'][-1:]:
        assert set(change['affected_dependencies']) <= live_ids


def test_revision_marks_only_the_changed_sentence_as_unclear():
    original = "Build a website for a bakery. Customers can browse the menu. Staff can update daily specials."
    project = client.post('/api/projects', json={'request_text': original, 'project_type': 'website'}).json()
    revised_text = "Build a website for a bakery. Customers can browse the menu. Staff can create and update daily specials."
    revised = client.post(f"/api/projects/{project['id']}/revise", json={'updated_request': revised_text}).json()
    state = revised['state']
    changed = [r for r in state['requirements'] if r['statement'] == 'Staff can create and update daily specials.']
    assert len(changed) == 1 and changed[0]['status'] == 'unclear'
    assert sum(change['type'] == 'changed' for change in state['scope_changes']) == 1
    unchanged = next(r for r in state['requirements'] if r['statement'] == 'Customers can browse the menu.')
    assert unchanged['status'] == 'confirmed'


def test_conflicting_answers_are_shown_in_brief_and_not_used_for_draft_checks():
    sample = client.get('/api/demo').json()
    project = client.post('/api/projects', json=sample).json()
    acceptance = next(r for r in project['state']['requirements'] if r['key'] == 'acceptance')
    first = client.post(f"/api/projects/{project['id']}/answer", json={
        'requirement_id': acceptance['id'], 'answer': 'The client accepts after reviewing every mandatory checkout flow.'
    }).json()
    second = client.post(f"/api/projects/{project['id']}/answer", json={
        'requirement_id': acceptance['id'], 'answer': 'The client accepts after an independent payment reconciliation.'
    }).json()
    conflict_req = next(r for r in second['state']['requirements'] if r['key'] == 'acceptance')
    assert conflict_req['status'] == 'unclear'
    assert 'resolve the conflicting client answers first' in ' '.join(conflict_req['acceptance_checks']).lower()
    brief = client.get(f"/api/projects/{project['id']}/brief").json()['markdown']
    assert 'Conflicting answers awaiting human resolution' in brief
    assert 'mandatory checkout flow' in brief
    assert 'independent payment reconciliation' in brief


def test_health_reports_packaged_version_and_project_list_endpoint_is_not_exposed():
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json()['version'] == '1.3.5'
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert 'frame-ancestors \'self\'' in response.headers['content-security-policy']
    # Project IDs are retained in this browser's localStorage. The server must
    # not expose an unauthenticated endpoint that lists every saved workspace.
    listing = client.get('/api/projects')
    assert listing.status_code == 404
    assert 'projects' not in listing.text


FIELD_INSPECTION_REQUEST = (
    "Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. "
    "Supervisors should review each report. It must work offline in areas with poor network coverage. "
    "Send a notification when a report is approved. We need an Android release for the first pilot next quarter."
)


def test_field_inspection_classification_and_offline_sync_decision_are_precise():
    project = client.post('/api/projects', json={
        'request_text': FIELD_INSPECTION_REQUEST, 'project_type': 'mobile_app'
    }).json()
    requirements = project['state']['requirements']
    by_statement = {r['statement']: r for r in requirements if r['key'].startswith('source_')}
    build = by_statement['Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.']
    release = by_statement['We need an Android release for the first pilot next quarter.']
    assert build['category'] == 'deliverable'
    assert release['category'] == 'timeline'
    assert release['status'] == 'unclear'
    assert 'exact calendar date' in release['question'].lower()
    data_storage = next(r for r in requirements if r['key'] == 'data_storage')
    assert data_storage['status'] == 'missing'
    assert 'sync/retry behaviour' in data_storage['question'].lower()
    assert 'reconnect' in ' '.join(data_storage['acceptance_checks']).lower()
    graph = project['state']['graph']
    ids = {r['statement']: r['id'] for r in requirements if r['key'].startswith('source_')}
    dod = next(r['id'] for r in requirements if r['key'] == 'acceptance')
    edge_pairs = {(e['from'], e['to']) for e in graph['edges']}
    assert (ids['It must work offline in areas with poor network coverage.'], dod) in edge_pairs
    assert graph['is_acyclic'] is True


def test_whitespace_only_requests_and_revisions_are_rejected():
    create = client.post('/api/projects', json={'request_text': ' ' * 30, 'project_type': 'website'})
    assert create.status_code == 422
    project = client.post('/api/projects', json={
        'request_text': 'Build a small website for a local bakery with menu pages.',
        'project_type': 'website'
    }).json()
    revised = client.post(f"/api/projects/{project['id']}/revise", json={'updated_request': ' ' * 30})
    assert revised.status_code == 422


def test_legacy_project_migration_adds_offline_decision_without_losing_answers():
    old_text = FIELD_INSPECTION_REQUEST
    project = client.post('/api/projects', json={'request_text': old_text, 'project_type': 'mobile_app'}).json()
    req = next(r for r in project['state']['requirements'] if r['key'] == 'source_2')
    answered = client.post(f"/api/projects/{project['id']}/answer", json={
        'requirement_id': req['id'], 'answer': 'Supervisors can review submitted reports and return them for correction.'
    }).json()
    old_state = answered['state']
    old_state.pop('analysis_version', None)
    with db() as conn:
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(old_state), project['id']))
    reopened = client.get(f"/api/projects/{project['id']}").json()
    state = reopened['state']
    assert state['analysis_version'] == 4
    assert any(r['key'] == 'data_storage' and r['status'] == 'missing' for r in state['requirements'])
    assert next(r for r in state['requirements'] if r['key'] == 'acceptance')['id'] == 'R07'
    assert next(r for r in state['requirements'] if r['key'] == 'data_storage')['id'] == 'R08'
    review = next(r for r in state['requirements'] if r['statement'] == 'Supervisors should review each report.')
    assert review['status'] == 'confirmed'
    assert review['answer'].startswith('Supervisors can review')


def test_field_inspection_dependency_graph_explains_workflow_links():
    project = client.post('/api/projects', json={
        'request_text': FIELD_INSPECTION_REQUEST, 'project_type': 'mobile_app'
    }).json()
    reqs = project['state']['requirements']
    by_statement = {r['statement']: r['id'] for r in reqs if r['key'].startswith('source_')}
    by_key = {r['key']: r['id'] for r in reqs if r['key'] not in {r['key'] for r in reqs if r['key'].startswith('source_')}}
    edge_map = {(e['from'], e['to']): e['label'] for e in project['state']['graph']['edges']}
    assert edge_map[(by_statement['Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports.'], by_statement['Supervisors should review each report.'])] == 'creates reports reviewed by'
    assert edge_map[(by_statement['Supervisors should review each report.'], by_statement['Send a notification when a report is approved.'])] == 'review outcome can trigger'
    assert (by_statement['It must work offline in areas with poor network coverage.'], by_key['acceptance']) in edge_map
    assert project['state']['graph']['is_acyclic'] is True


def test_identical_revision_does_not_increment_revision_counter():
    project = client.post('/api/projects', json={
        'request_text': 'Build a small website for a local bakery with menu pages.',
        'project_type': 'website'
    }).json()
    revised = client.post(f"/api/projects/{project['id']}/revise", json={
        'updated_request': project['request_text']
    }).json()
    assert revised['state']['revision_count'] == 1
    assert revised['state']['scope_changes'] == []


def test_mobile_release_without_a_date_generates_a_missing_timeline_decision():
    text = "Build a mobile app for a delivery team. We need an Android release for the first pilot."
    project = client.post('/api/projects', json={'request_text': text, 'project_type': 'mobile_app'}).json()
    timeline = next(r for r in project['state']['requirements'] if r['key'] == 'timeline')
    assert timeline['status'] == 'missing'
    assert timeline['evidence_quote'] is None
    assert 'target release date' in timeline['question'].lower()


def test_quickly_before_next_launch_is_an_unclear_timeline_not_a_deliverable():
    text = "Build a website for a local shop. We need it quickly, ideally before our next launch."
    project = client.post('/api/projects', json={'request_text': text, 'project_type': 'website'}).json()
    timeline = next(r for r in project['state']['requirements'] if r['key'] == 'source_2')
    assert timeline['category'] == 'timeline'
    assert timeline['status'] == 'unclear'
    assert 'calendar date' in timeline['question'].lower()
    assert any('calendar date' in check.lower() for check in timeline['acceptance_checks'])


def test_frontend_has_safe_storage_wrappers_and_resets_requirement_filter():
    js = client.get('/app.js').text
    html = client.get('/').text
    assert 'function storageGet(key)' in js
    assert 'function storageSet(key,value)' in js
    assert 'function storageRemove(key)' in js
    assert "state.filter='all'" in js
    assert 'maxlength="90"' in html
    assert 'Enter an answer with at least 2 non-space characters.' in js


def test_health_returns_unavailable_when_database_cannot_be_opened(monkeypatch):
    from backend import main as main_module
    monkeypatch.setattr(main_module, 'DB_PATH', Path('/tmp/clarifypath-missing-parent-131/db.sqlite3'))
    response = client.get('/api/health')
    assert response.status_code == 503
    assert response.json()['detail'] == 'Database is not ready'


def test_changed_requirement_keeps_stable_id_and_current_dependency_references():
    request_text = FIELD_INSPECTION_REQUEST
    project = client.post('/api/projects', json={
        'request_text': request_text, 'project_type': 'mobile_app'
    }).json()
    offline = next(r for r in project['state']['requirements'] if r['key'] == 'source_3')
    acceptance = next(r for r in project['state']['requirements'] if r['key'] == 'acceptance')
    revised_text = (
        'Add a dashboard for regional managers. '
        + request_text.replace(
            'It must work offline in areas with poor network coverage.',
            'It must support offline inspections in locations with poor network coverage.'
        )
    )
    revised = client.post(f"/api/projects/{project['id']}/revise", json={
        'updated_request': revised_text
    })
    assert revised.status_code == 200, revised.text
    state = revised.json()['state']
    changed = next(change for change in state['scope_changes'] if change['type'] == 'changed')
    assert changed['requirement_id'] == offline['id']
    assert acceptance['id'] in changed['affected_dependencies']
    live_ids = {r['id'] for r in state['requirements']}
    assert set(changed['affected_dependencies']) <= live_ids
    revised_offline = next(r for r in state['requirements'] if r['id'] == offline['id'])
    assert revised_offline['status'] == 'unclear'
    assert any(change['type'] == 'added' for change in state['scope_changes'])


def test_answer_after_sentence_insertion_keeps_requirement_ids_and_event_reference():
    project = client.post('/api/projects', json={
        'request_text': FIELD_INSPECTION_REQUEST, 'project_type': 'mobile_app'
    }).json()
    revised = client.post(f"/api/projects/{project['id']}/revise", json={
        'updated_request': 'Add a regional manager dashboard. ' + FIELD_INSPECTION_REQUEST
    }).json()
    before_ids = {r['key']: r['id'] for r in revised['state']['requirements']}
    data_decision = next(r for r in revised['state']['requirements'] if r['key'] == 'data_storage')
    answered = client.post(f"/api/projects/{project['id']}/answer", json={
        'requirement_id': data_decision['id'],
        'answer': 'Cache the inspection form and selected photos locally; queue sync and retry safely after reconnect.'
    })
    assert answered.status_code == 200, answered.text
    after_ids = {r['key']: r['id'] for r in answered.json()['state']['requirements']}
    assert after_ids == before_ids
    answered_decision = next(r for r in answered.json()['state']['requirements'] if r['key'] == 'data_storage')
    assert answered_decision['id'] == data_decision['id']
    assert answered_decision['status'] == 'confirmed'
    events = client.get(f"/api/projects/{project['id']}/events").json()['events']
    assert any(e['event_type'] == 'answer_recorded' and e['requirement_id'] == data_decision['id'] for e in events)


def test_migration_after_sentence_insertion_keeps_existing_ids_and_answers():
    project = client.post('/api/projects', json={
        'request_text': FIELD_INSPECTION_REQUEST, 'project_type': 'mobile_app'
    }).json()
    revised = client.post(f"/api/projects/{project['id']}/revise", json={
        'updated_request': 'Add a regional manager dashboard. ' + FIELD_INSPECTION_REQUEST
    }).json()
    before_ids = {r['key']: r['id'] for r in revised['state']['requirements']}
    review = next(r for r in revised['state']['requirements'] if r['key'] == 'source_3')
    answered = client.post(f"/api/projects/{project['id']}/answer", json={
        'requirement_id': review['id'],
        'answer': 'A supervisor reviews the report and can approve it or return it for correction.'
    }).json()
    with db() as conn:
        state = json.loads(conn.execute('SELECT state_json FROM projects WHERE id=?', (project['id'],)).fetchone()['state_json'])
        state.pop('analysis_version', None)
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(state), project['id']))
    migrated = client.get(f"/api/projects/{project['id']}").json()
    after_ids = {r['key']: r['id'] for r in migrated['state']['requirements']}
    assert after_ids == before_ids
    migrated_review = next(r for r in migrated['state']['requirements'] if r['key'] == 'source_3')
    assert migrated_review['id'] == review['id']
    assert migrated_review['status'] == 'confirmed'
    assert migrated_review['answer'].startswith('A supervisor reviews')
    assert migrated['state']['revision_count'] == 2


def test_admin_inventory_management_is_classified_as_application_feature():
    text = "The admin should manage inventory."
    project = client.post('/api/projects', json={
        'request_text': 'Build an inventory website for a local store. ' + text,
        'project_type': 'website'
    }).json()
    requirement = next(r for r in project['state']['requirements'] if r['statement'] == text)
    assert requirement['category'] == 'feature'
    assert any('update the stock quantity' in check.lower() for check in requirement['acceptance_checks'])


def test_client_supplied_product_photos_do_not_imply_file_upload_validation():
    text = "Build a product website for a clothing store. I will provide product photos and descriptions."
    project = client.post('/api/projects', json={
        'request_text': text, 'project_type': 'website'
    }).json()
    requirement = next(r for r in project['state']['requirements'] if r['statement'] == 'I will provide product photos and descriptions.')
    checks = ' '.join(requirement['acceptance_checks']).lower()
    assert requirement['category'] == 'responsibility'
    assert 'agreed content owner' in checks
    assert 'unsupported or oversized' not in checks
    assert 'upload one valid file' not in checks


def test_place_orders_check_does_not_duplicate_cart_payment_provider_test():
    text = "Customers can browse products and place orders."
    project = client.post('/api/projects', json={
        'request_text': 'Build a website for a local store. ' + text,
        'project_type': 'website'
    }).json()
    requirement = next(r for r in project['state']['requirements'] if r['statement'] == text)
    checks = ' '.join(requirement['acceptance_checks']).lower()
    assert 'submit an order using the client-agreed order details' in checks
    assert 'complete a checkout' not in checks
    assert 'test mode' not in checks


def test_v131_saved_website_project_migrates_category_and_acceptance_checks():
    request_text = (
        "Build a modern e-commerce website for our local clothing store. "
        "It should have product pages, a shopping cart, and online payments. "
        "Customers can browse products and place orders. "
        "The admin should manage inventory. "
        "We need it quickly, ideally before our next launch. "
        "I will provide product photos and descriptions. "
        "The site must work on mobile."
    )
    project = client.post('/api/projects', json={
        'request_text': request_text, 'project_type': 'website'
    }).json()
    state = project['state']
    admin = next(r for r in state['requirements'] if r['statement'] == 'The admin should manage inventory.')
    content = next(r for r in state['requirements'] if r['statement'] == 'I will provide product photos and descriptions.')
    admin_id, content_id = admin['id'], content['id']
    admin['category'] = 'responsibility'  # emulate the prior release's classification
    content['acceptance_checks'] = [
        'Upload one valid file and one unsupported or oversized test file; verify the valid file is retained.'
    ]
    content['acceptance_criteria'] = ' '.join(content['acceptance_checks'])
    state['analysis_version'] = 3
    state['acceptance_check_version'] = 3
    with db() as conn:
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(state), project['id']))

    migrated = client.get(f"/api/projects/{project['id']}")
    assert migrated.status_code == 200
    upgraded = migrated.json()['state']
    assert upgraded['analysis_version'] == 4
    assert upgraded['acceptance_check_version'] == 5
    admin_after = next(r for r in upgraded['requirements'] if r['statement'] == 'The admin should manage inventory.')
    content_after = next(r for r in upgraded['requirements'] if r['statement'] == 'I will provide product photos and descriptions.')
    assert admin_after['id'] == admin_id and admin_after['category'] == 'feature'
    assert content_after['id'] == content_id
    assert 'unsupported or oversized' not in ' '.join(content_after['acceptance_checks']).lower()
    assert any('agreed content owner' in check.lower() for check in content_after['acceptance_checks'])



def test_ecommerce_acceptance_checks_remove_duplicate_catalogue_test_and_split_checkout_from_orders():
    response = client.get('/api/demo')
    project = client.post('/api/projects', json=response.json()).json()
    requirements = {r['statement']: r for r in project['state']['requirements']}
    cart = requirements['It should have product pages, a shopping cart, and online payments.']
    orders = requirements['Customers can browse products and place orders.']

    cart_checks = [check.lower() for check in cart['acceptance_checks']]
    order_checks = [check.lower() for check in orders['acceptance_checks']]
    assert len(cart_checks) == 1
    assert 'add an available product to the cart' in cart_checks[0]
    assert 'non-production test environment' in cart_checks[0]
    assert 'duplicate order or charge' in cart_checks[0]
    assert not any('return to the listing' in check for check in cart_checks)

    assert len(order_checks) == 1
    assert 'browse the product catalogue' in order_checks[0]
    assert 'submit an order' in order_checks[0]
    assert 'do not assume a payment provider' in order_checks[0]
    assert not any('complete a checkout' in check for check in order_checks)


def test_vague_modern_deliverable_requires_client_definition_before_scoring():
    project = client.get('/api/demo').json()
    analysed = client.post('/api/projects', json=project).json()
    deliverable = next(r for r in analysed['state']['requirements'] if r['id'] == 'R01')
    checks = ' '.join(deliverable['acceptance_checks']).lower()
    assert deliverable['status'] == 'unclear'
    assert 'ask the client what' in checks
    assert "'modern' means" in checks
    assert 'approved visual references' in checks
    assert 'leave every unspecified item' in checks
    assert 'do not score the site against an assumed definition' in checks
    assert 'main journey described by' not in checks


def test_mobile_website_constraint_has_a_repeatable_responsive_check():
    project = client.get('/api/demo').json()
    analysed = client.post('/api/projects', json=project).json()
    mobile = next(r for r in analysed['state']['requirements'] if r['statement'] == 'The site must work on mobile.')
    checks = ' '.join(mobile['acceptance_checks']).lower()
    assert 'client-approved mobile device, browser and viewport' in checks
    assert 'primary customer journey' in checks
    assert 'controls and form fields are reachable and operable' in checks
    assert 'does not require unintended horizontal scrolling' in checks
    assert 'record each tested device/browser/viewport' in checks


def test_payment_integration_decision_generates_provider_specific_safe_test_plan():
    project = client.get('/api/demo').json()
    analysed = client.post('/api/projects', json=project).json()
    integration = next(r for r in analysed['state']['requirements'] if r['key'] == 'integrations')
    checks = ' '.join(integration['acceptance_checks']).lower()
    assert len(integration['acceptance_checks']) == 2
    assert 'payment provider' in checks
    assert 'merchant-account owner' in checks
    assert 'sandbox/test environment' in checks
    assert 'successful, declined/cancelled' in checks
    assert 'do not create duplicate orders or charges' in checks
    assert 'never place secrets' in checks
    assert integration['status'] == 'missing'


def test_dependency_edges_distinguish_workflow_from_verification_traceability():
    project = client.get('/api/demo').json()
    analysed = client.post('/api/projects', json=project).json()
    edges = analysed['state']['graph']['edges']
    assert any(edge.get('kind') == 'verification' and edge['label'] == 'must be verified by' for edge in edges)
    assert any(edge.get('kind') == 'workflow' and edge['label'] == 'defines integration scope for' for edge in edges)
    js = (Path(__file__).resolve().parents[1] / 'frontend' / 'app.js').read_text(encoding='utf-8')
    html = (Path(__file__).resolve().parents[1] / 'frontend' / 'index.html').read_text(encoding='utf-8')
    assert 'verification-edge' in js and 'workflow-edge' in js
    assert 'Verification</span>' in html and 'Workflow</span>' in html



def test_saved_project_migrates_graph_edge_kinds_without_losing_answers():
    project = client.get('/api/demo').json()
    created = client.post('/api/projects', json=project).json()
    state = created['state']
    state['dependency_graph_version'] = 3
    for edge in state['graph']['edges']:
        edge.pop('kind', None)
    requirement = next(r for r in state['requirements'] if r['statement'] == 'Customers can browse products and place orders.')
    requirement['answer'] = 'Customers can filter products and submit orders.'
    requirement['status'] = 'confirmed'
    with db() as conn:
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(state), created['id']))

    reopened = client.get(f"/api/projects/{created['id']}")
    assert reopened.status_code == 200
    upgraded = reopened.json()['state']
    assert upgraded['dependency_graph_version'] == 4
    assert any(edge.get('kind') == 'verification' for edge in upgraded['graph']['edges'])
    assert any(edge.get('kind') == 'workflow' for edge in upgraded['graph']['edges'])
    retained = next(r for r in upgraded['requirements'] if r['id'] == requirement['id'])
    assert retained['answer'] == 'Customers can filter products and submit orders.'



def test_v132_saved_project_gets_v133_acceptance_check_migration_without_losing_state():
    sample = client.get('/api/demo').json()
    created = client.post('/api/projects', json=sample).json()
    state = created['state']
    state['acceptance_check_version'] = 4  # v1.3.2 stored ruleset
    target = next(r for r in state['requirements'] if r['statement'] == 'Customers can browse products and place orders.')
    target['answer'] = 'Customers can browse by category and place orders.'
    target['status'] = 'confirmed'
    target_id = target['id']
    target['acceptance_checks'] = ['Old generic order check.']
    with db() as conn:
        conn.execute('UPDATE projects SET state_json=? WHERE id=?', (json.dumps(state), created['id']))

    response = client.get(f"/api/projects/{created['id']}")
    assert response.status_code == 200
    upgraded = response.json()['state']
    target_after = next(r for r in upgraded['requirements'] if r['id'] == target_id)
    assert upgraded['acceptance_check_version'] == 5
    assert target_after['answer'] == 'Customers can browse by category and place orders.'
    assert target_after['status'] == 'confirmed'
    assert 'browse the product catalogue' in ' '.join(target_after['acceptance_checks']).lower()
    assert 'Old generic order check.' not in ' '.join(target_after['acceptance_checks'])


def test_field_inspection_screenshot_state_and_project_history_isolation():
    field_request = ("Build a mobile app for field technicians to record equipment inspections, attach photos and submit reports. "
                     "Supervisors should review each report. It must work offline in areas with poor network coverage. "
                     "Send a notification when a report is approved. We need an Android release for the first pilot next quarter.")
    field = client.post('/api/projects', json={
        'request_text': field_request,
        'project_type': 'mobile_app',
        'title': 'Field Inspection Mobile App',
    })
    assert field.status_code == 200, field.text
    field_project = field.json()
    field_state = field_project['state']
    requirements = field_state['requirements']
    assert len(requirements) == 8
    assert {status: sum(r['status'] == status for r in requirements)
            for status in ('confirmed', 'unclear', 'missing')} == {
                'confirmed': 4, 'unclear': 1, 'missing': 3,
            }
    assert [q['requirement_id'] for q in field_state['questions']] == ['R07', 'R08', 'R06', 'R05']
    assert field_state['questions'][0]['question'] == 'What device, workflow and performance checks define an acceptable release?'
    assert field_state['questions'][0]['score'] == 0.958
    assert field_state['graph']['is_acyclic'] is True
    assert all(edge.get('kind') in {'workflow', 'verification'}
               for edge in field_state['graph']['edges'])
    brief = client.get(f"/api/projects/{field_project['id']}/brief")
    assert brief.status_code == 200
    assert 'not agreed acceptance criteria' in brief.json()['markdown']
    assert 'Offline data and synchronisation' in brief.json()['markdown']

    # The e-commerce and field-inspection workspaces shown in the screenshots
    # are separate projects. Revising one must not alter the other's history.
    commerce = client.get('/api/demo').json()
    commerce_project = client.post('/api/projects', json=commerce).json()
    revised_text = commerce['request_text'] + ' The site must support gift cards.'
    revised = client.post(f"/api/projects/{commerce_project['id']}/revise",
                          json={'updated_request': revised_text})
    assert revised.status_code == 200, revised.text
    reopened_field = client.get(f"/api/projects/{field_project['id']}").json()
    assert reopened_field['request_text'] == field_request
    assert reopened_field['state']['revision_count'] == 1
    assert all('e-commerce' not in r['statement'].lower()
               for r in reopened_field['state']['requirements'])


def test_v135_root_serves_clarifypath_branding_and_health_identity():
    response = client.get('/')
    assert response.status_code == 200
    html = response.text
    assert '<title>ClarifyPath — The discovery desk</title>' in html
    assert 'BriefMind' not in html
    assert '/api/sessions' not in html
    health = client.get('/api/health')
    assert health.status_code == 200
    assert health.json()['app'] == 'ClarifyPath'
    assert health.json()['version'] == '1.3.5'


def test_v135_frontend_calls_clarifypath_project_routes_not_briefmind_sessions():
    from pathlib import Path
    frontend = Path(__file__).resolve().parents[1] / 'frontend'
    app_js = (frontend / 'app.js').read_text(encoding='utf-8')
    index_html = (frontend / 'index.html').read_text(encoding='utf-8')
    assert '/projects' in app_js
    assert '/api/sessions' not in app_js
    assert 'ClarifyPath' in index_html
    assert 'BriefMind' not in index_html
    assert (frontend / 'favicon.svg').is_file()
