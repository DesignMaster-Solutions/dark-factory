#!/usr/bin/env python3
import json
import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

state_lock = threading.Lock()
state = {
    'teams': {},
    'deployments': {},
    'releases': set(),
    'advisories': {},
    'scans': {},
    'changes': {},
    'plans': {},
    'tokens': {},
    'highest_day': 0,
    'idempotency_keys': {},
    'exposures': {},
    'export_data': None
}

def parse_version(v):
    if v is None:
        return None
    parts = v.split('.')
    if len(parts) != 3:
        return None
    for p in parts:
        if not re.match(r'^(0|[1-9][0-9]{0,8})$', p):
            return None
    return tuple(int(p) for p in parts)

def version_in_range(v, r):
    introduced = parse_version(r.get('introduced')) if r.get('introduced') is not None else (0, 0, 0)
    fixed = parse_version(r.get('fixed')) if r.get('fixed') is not None else None
    v_tuple = parse_version(v)
    if v_tuple is None or introduced is None:
        return False
    if v_tuple < introduced:
        return False
    if fixed is not None:
        if v_tuple >= fixed:
            return False
    return True

def version_newer_than(v1, v2):
    p1 = parse_version(v1)
    p2 = parse_version(v2)
    if p1 is None or p2 is None:
        return False
    return p1 > p2

def compare_version(a, b):
    pa = parse_version(a)
    pb = parse_version(b)
    if pa is None or pb is None:
        return 0
    if pa == pb:
        return 0
    return -1 if pa < pb else 1

def get_fix_days(severity):
    if severity >= 90:
        return 7
    elif severity >= 70:
        return 30
    elif severity >= 40:
        return 90
    else:
        return 180

class ExposureHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def get_token_role(self, token):
        if token not in state['tokens']:
            return None
        return state['tokens'][token]

    def check_token(self, token, required_role):
        role = self.get_token_role(token)
        if role is None:
            return False, 401, {'error': {'code': 'unauthenticated', 'message': 'Unknown token'}}
        if required_role == 'feed':
            if role not in ('feed', 'ops'):
                return False, 403, {'error': {'code': 'forbidden', 'message': 'Token not allowed to perform this action'}}
        elif required_role == 'scanner':
            if role not in ('scanner', 'ops'):
                return False, 403, {'error': {'code': 'forbidden', 'message': 'Token not allowed to perform this action'}}
        elif required_role == 'ops':
            if role != 'ops':
                return False, 403, {'error': {'code': 'forbidden', 'message': 'Token not allowed to perform this action'}}
        elif required_role == 'team':
            if role not in ('team', 'ops'):
                return False, 403, {'error': {'code': 'forbidden', 'message': 'Token not allowed to perform this action'}}
        return True, 200, None

    def check_team_access(self, deployment_id, team_id, role):
        if deployment_id not in state['deployments']:
            if role == 'ops':
                return False, 404, {'error': {'code': 'not_found', 'message': 'Deployment not found'}}
            return False, 404, {'error': {'code': 'not_found', 'message': 'Deployment not found'}}
        d = state['deployments'][deployment_id]
        if role == 'team' and d['team_id'] != team_id:
            return False, 404, {'error': {'code': 'not_found', 'message': 'Deployment not found'}}
        return True, 200, None

    def read_json(self, max_size=10000):
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > max_size:
            return None
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        try:
            return json.loads(body.decode('utf-8'))
        except:
            return None

    def send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def send_error_json(self, status_code, code, message):
        self.send_json(status_code, {'error': {'code': code, 'message': message}})

    def parse_query(self, after_path):
        query = after_path.split('?', 1)[1] if '?' in after_path else ''
        params = {}
        if query:
            for pair in query.split('&'):
                if '=' in pair:
                    k, v = pair.split('=', 1)
                    params[k] = v
        return params

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parsed.query
        auth = self.headers.get('Authorization', '')
        if not auth.startswith('Bearer '):
            self.send_error_json(401, 'unauthenticated', 'Missing or invalid authorization header')
            return
        token = auth[7:]
        token_info = self.get_token_role(token)
        if not token_info:
            self.send_error_json(401, 'unauthenticated', 'Unknown token')
            return

        role = token_info['role']
        team_id = token_info.get('team_id')

        if path == '/health':
            self.send_json(200, {'status': 'healthy'})
            return

        if path.startswith('/advisories/'):
            if role not in ('feed', 'ops'):
                self.send_error_json(403, 'forbidden', 'Token not allowed to read advisories')
                return
            parts = path.split('/')
            if len(parts) >= 3:
                advisory_id = parts[2]
                if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', advisory_id):
                    self.send_error_json(404, 'not_found', 'Advisory not found')
                    return
                with state_lock:
                    if advisory_id not in state['advisories']:
                        self.send_error_json(404, 'not_found', 'Advisory not found')
                        return
                    adv = state['advisories'][advisory_id]
                self.send_json(200, {'advisory': adv})
                return

        if path == '/exposures':
            if role == 'feed':
                self.send_error_json(403, 'forbidden', 'Token not allowed to read exposures')
                return
            if role == 'scanner':
                self.send_error_json(403, 'forbidden', 'Token not allowed to read exposures')
                return

            params = {}
            if '?' in path:
                query_str = path.split('?', 1)[1]
                for pair in query_str.split('&'):
                    if '=' in pair:
                        k, v = pair.split('=', 1)
                        params[k] = v
                path = path.split('?', 1)[0]

            with state_lock:
                exposures = []
                for d_id, d in state['deployments'].items():
                    if role == 'team' and d['team_id'] != team_id:
                        continue
                    packages = d.get('packages', [])
                    for pkg in packages:
                        for a_id, adv in state['advisories'].items():
                            if adv['package'] != pkg['package']:
                                continue
                            if 'opened_day' not in adv:
                                continue
                            fix_by = adv['opened_day'] + get_fix_days(adv['severity'])
                            with state_lock:
                                if state['highest_day'] > fix_by:
                                    overdue = True
                                else:
                                    overdue = False
                            if version_in_range(pkg['version'], adv['ranges']):
                                exposures.append({
                                    'deployment_id': d_id,
                                    'advisory_id': a_id,
                                    'package': pkg['package'],
                                    'version': pkg['version'],
                                    'opened_day': adv['opened_day'],
                                    'fix_by': fix_by,
                                    'exploited': adv.get('exploited_day') is not None,
                                    'overdue': overdue
                                })
                exposures.sort(key=lambda x: (x['deployment_id'], x['advisory_id']))

            limit = 100
            after = None
            if 'limit' in params:
                try:
                    limit = int(params['limit'])
                    if limit < 1 or limit > 500:
                        self.send_error_json(422, 'validation_failed', 'Invalid limit')
                        return
                except:
                    self.send_error_json(422, 'validation_failed', 'Invalid limit')
                    return
            if 'deployment_id' in params:
                if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', params['deployment_id']):
                    self.send_error_json(422, 'validation_failed', 'Invalid deployment_id')
                    return
                with state_lock:
                    if params['deployment_id'] not in state['deployments']:
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                    d = state['deployments'][params['deployment_id']]
                    if role == 'team' and d['team_id'] != team_id:
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                filtered = [e for e in exposures if e['deployment_id'] == params['deployment_id']]
                exposures = filtered
            if 'after' in params:
                parts = params['after'].split('/')
                if len(parts) != 2:
                    self.send_error_json(422, 'validation_failed', 'Invalid after parameter')
                    return
                after_deployment, after_advisory = parts
                idx = -1
                for i, e in enumerate(exposures):
                    if e['deployment_id'] == after_deployment:
                        idx = i
                        break
                for i in range(idx + 1, len(exposures)):
                    if exposures[i]['deployment_id'] > after_deployment:
                        idx = i
                        break
                    if exposures[i]['deployment_id'] == after_deployment and exposures[i]['advisory_id'] > after_advisory:
                        idx = i
                        break
                exposures = exposures[idx + 1:] if idx >= 0 else exposures
            exposures = exposures[:limit]
            has_more = len(exposures) == limit
            self.send_json(200, {'exposures': exposures, 'has_more': has_more})
            return

        if path == '/deployments':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to read deployments')
                return
            with state_lock:
                deployments = sorted(state['deployments'].values(), key=lambda d: d['deployment_id'])
            self.send_json(200, {'deployments': deployments})
            return

        if path.startswith('/deployments/') and not path.endswith('/exposures'):
            parts = path.split('/')
            if len(parts) >= 3:
                deployment_id = parts[2]
                if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', deployment_id):
                    self.send_error_json(404, 'not_found', 'Deployment not found')
                    return
                with state_lock:
                    if deployment_id not in state['deployments']:
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                    d = state['deployments'][deployment_id].copy()
                if role == 'team':
                    if d['team_id'] != team_id:
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                self.send_json(200, {'deployment': d})
                return

        if path == '/summary':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to read summary')
                return
            with state_lock:
                day = state['highest_day']
                open_exposures = len(state['exposures'])
                overdue_count = 0
                exploited_open = 0
                risk = 0
                for e_id, e in state['exposures'].items():
                    if e['overdue']:
                        overdue_count += 1
                    if e['exploited']:
                        exploited_open += 1
                    d = state['deployments'].get(e['deployment_id'])
                    if d:
                        criticality = d.get('criticality', 1)
                        w = criticality * e['severity'] * (10 if e['exploited'] else 1) * (5 if day > e['fix_by'] else 1)
                        risk += w
            self.send_json(200, {'day': day, 'open_exposures': open_exposures, 'overdue': overdue_count, 'exploited_open': exploited_open, 'risk': risk})
            return

        self.send_error_json(404, 'not_found', 'Not found')

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        auth = self.headers.get('Authorization', '')
        if not auth.startswith('Bearer '):
            self.send_error_json(401, 'unauthenticated', 'Missing or invalid authorization header')
            return
        token = auth[7:]
        token_info = self.get_token_role(token)
        if not token_info:
            self.send_error_json(401, 'unauthenticated', 'Unknown token')
            return

        if path == '/tokens':
            role_req = 'ops'
            allowed, status, error = self.check_token(token, role_req)
            if not allowed:
                self.send_json(status, error)
                return
            
            idempotency_key = self.headers.get('Idempotency-Key')
            if not idempotency_key:
                self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                return
            if not re.match(r'^.{1,200}$', idempotency_key):
                self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                return
            
            body = self.read_json()
            if not body:
                self.send_error_json(422, 'validation_failed', 'Invalid JSON body')
                return
            
            if 'team_id' not in body or 'day' not in body:
                self.send_error_json(422, 'validation_failed', 'Missing required fields')
                return
            if 'role' in body and 'feed' in body:
                self.send_error_json(422, 'validation_failed', 'Cannot specify both role and feed')
                return
            
            team_id = body['team_id']
            day = body['day']
            
            with state_lock:
                if team_id not in state['teams']:
                    self.send_error_json(404, 'not_found', 'Team not found')
                    return
                
                key = (token, idempotency_key)
                if key in state['idempotency_keys']:
                    entry = state['idempotency_keys'][key]
                    self.send_json(entry['status'], entry['body'])
                    return
                
                new_token = team_id + '_' + str(day) + '_' + str(os.urandom(4).hex())
                if new_token in state['tokens'].values():
                    self.send_error_json(409, 'token_taken', 'Token already exists')
                    return
                
                old_token = None
                for t, info in state['tokens'].items():
                    if info.get('team_id') == team_id and info.get('role') in ('feed', 'scanner', 'team'):
                        if t != token:
                            old_token = t
                            break
                
                if old_token:
                    del state['tokens'][old_token]
                
                role_val = body.get('role') or body.get('feed') or 'team'
                state['tokens'][new_token] = {'team_id': team_id, 'role': role_val, 'day': day}
                state['idempotency_keys'][key] = {'status': 200, 'body': {'token': {'team_id': team_id, 'day': day}}, 'response': 200}
                self.send_json(200, {'token': {'team_id': team_id, 'day': day}})
            return

        if path.startswith('/advisories/'):
            if 'exploited' in path:
                if role != 'feed' and role != 'ops':
                    self.send_error_json(403, 'forbidden', 'Token not allowed to flag advisory exploited')
                    return
                parts = path.split('/')
                if len(parts) >= 4:
                    advisory_id = parts[2]
                    if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', advisory_id):
                        self.send_error_json(404, 'not_found', 'Advisory not found')
                        return
                    
                    idempotency_key = self.headers.get('Idempotency-Key')
                    if not idempotency_key:
                        self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                        return
                    if not re.match(r'^.{1,200}$', idempotency_key):
                        self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                        return
                    
                    body = self.read_json()
                    if not body or 'day' not in body:
                        self.send_error_json(422, 'validation_failed', 'Missing required fields')
                        return
                    day = body['day']
                    
                    with state_lock:
                        key = (token, idempotency_key, 'exploited', advisory_id)
                        if key in state['idempotency_keys']:
                            entry = state['idempotency_keys'][key]
                            self.send_json(entry['status'], entry['body'])
                            return
                        
                        if advisory_id not in state['advisories']:
                            self.send_error_json(404, 'not_found', 'Advisory not found')
                            return
                        
                        if 'exploited_day' in state['advisories'][advisory_id] and state['advisories'][advisory_id]['exploited_day'] is not None:
                            self.send_error_json(409, 'already_exploited', 'Advisory already flagged as exploited')
                            return
                        
                        if day < state['highest_day']:
                            self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                            return
                        
                        state['advisories'][advisory_id]['exploited_day'] = day
                        state['highest_day'] = max(state['highest_day'], day)
                        adv = state['advisories'][advisory_id]
                        state['idempotency_keys'][key] = {'status': 200, 'body': {'advisory': adv}, 'response': 200}
                        self.send_json(200, {'advisory': adv})
                    return
            
            if role != 'feed' and role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to create advisories')
                return
            
            parts = path.split('/')
            if len(parts) >= 3:
                advisory_id = parts[2]
                if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', advisory_id):
                    self.send_error_json(404, 'not_found', 'Advisory not found')
                    return
                
                idempotency_key = self.headers.get('Idempotency-Key')
                if not idempotency_key:
                    self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                    return
                if not re.match(r'^.{1,200}$', idempotency_key):
                    self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                    return
                
                body = self.read_json()
                if not body:
                    self.send_error_json(422, 'validation_failed', 'Invalid JSON body')
                    return
                
                if 'advisory_id' not in body or 'package' not in body or 'ranges' not in body or 'severity' not in body or 'likelihood' not in body or 'day' not in body:
                    self.send_error_json(422, 'validation_failed', 'Missing required fields')
                    return
                
                if body['advisory_id'] != advisory_id:
                    self.send_error_json(422, 'validation_failed', 'Advisory ID mismatch')
                    return
                
                if not re.match(r'^[a-z0-9][a-z0-9-]{0,63}$', body['package']):
                    self.send_error_json(422, 'validation_failed', 'Invalid package name')
                    return
                
                if not isinstance(body['ranges'], list) or len(body['ranges']) < 1 or len(body['ranges']) > 10:
                    self.send_error_json(422, 'validation_failed', 'Ranges must be a list of 1-10 elements')
                    return
                
                if not isinstance(body['severity'], int) or body['severity'] < 0 or body['severity'] > 100:
                    self.send_error_json(422, 'validation_failed', 'Severity must be 0-100')
                    return
                
                if not isinstance(body['likelihood'], int) or body['likelihood'] < 0 or body['likelihood'] > 1000:
                    self.send_error_json(422, 'validation_failed', 'Likelihood must be 0-1000')
                    return
                
                for r in body['ranges']:
                    if 'introduced' in r and r['introduced'] is not None:
                        if not re.match(r'^[0-9]+\.[0-9]+\.[0-9]+$', r['introduced']):
                            self.send_error_json(422, 'validation_failed', 'Invalid version format')
                            return
                    if 'fixed' in r and r['fixed'] is not None:
                        if not re.match(r'^[0-9]+\.[0-9]+\.[0-9]+$', r['fixed']):
                            self.send_error_json(422, 'validation_failed', 'Invalid version format')
                            return
                    if 'introduced' in r and 'fixed' in r and r['introduced'] is not None and r['fixed'] is not None:
                        if not version_newer_than(r['fixed'], r['introduced']):
                            self.send_error_json(422, 'validation_failed', 'Fixed version must be newer than introduced')
                            return
                
                day = body['day']
                
                with state_lock:
                    key = (token, idempotency_key, 'advisory', advisory_id)
                    if key in state['idempotency_keys']:
                        entry = state['idempotency_keys'][key]
                        self.send_json(entry['status'], entry['body'])
                        return
                    
                    if advisory_id in state['advisories']:
                        self.send_error_json(409, 'already_exists', 'Advisory already exists')
                        return
                    
                    if day < state['highest_day']:
                        self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                        return
                    
                    adv = {
                        'advisory_id': advisory_id,
                        'package': body['package'],
                        'ranges': body['ranges'],
                        'severity': body['severity'],
                        'likelihood': body['likelihood'],
                        'published_day': day,
                        'exploited_day': None
                    }
                    state['advisories'][advisory_id] = adv
                    state['highest_day'] = max(state['highest_day'], day)
                    state['idempotency_keys'][key] = {'status': 201, 'body': {'advisory': adv}, 'response': 201}
                    self.send_json(201, {'advisory': adv})
                return

        if path.startswith('/releases'):
            if role not in ('feed', 'ops'):
                self.send_error_json(403, 'forbidden', 'Token not allowed to publish releases')
                return
            
            idempotency_key = self.headers.get('Idempotency-Key')
            if not idempotency_key:
                self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                return
            if not re.match(r'^.{1,200}$', idempotency_key):
                self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                return
            
            body = self.read_json()
            if not body:
                self.send_error_json(422, 'validation_failed', 'Invalid JSON body')
                return
            
            if 'package' not in body or 'version' not in body or 'day' not in body:
                self.send_error_json(422, 'validation_failed', 'Missing required fields')
                return
            
            package = body['package']
            version = body['version']
            day = body['day']
            
            if not re.match(r'^[a-z0-9][a-z0-9-]{0,63}$', package):
                self.send_error_json(422, 'validation_failed', 'Invalid package name')
                return
            if not re.match(r'^[0-9]+\.[0-9]+\.[0-9]+$', version):
                self.send_error_json(422, 'validation_failed', 'Invalid version format')
                return
            
            with state_lock:
                if day < state['highest_day']:
                    self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                    return
                
                key = (token, idempotency_key, 'release', package, version)
                if key in state['idempotency_keys']:
                    entry = state['idempotency_keys'][key]
                    self.send_json(entry['status'], entry['body'])
                    return
                
                if (package, version) in state['releases']:
                    self.send_error_json(409, 'already_released', 'Release already exists')
                    return
                
                state['releases'].add((package, version))
                state['highest_day'] = max(state['highest_day'], day)
                state['idempotency_keys'][key] = {'status': 201, 'body': {'release': {'package': package, 'version': version, 'day': day}}, 'response': 201}
                self.send_json(201, {'release': {'package': package, 'version': version, 'day': day}})
            return

        if path.startswith('/deployments/') and path.endswith('/scans'):
            if role != 'scanner' and role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to report scans')
                return
            
            parts = path.split('/')
            if len(parts) >= 4:
                deployment_id = parts[2]
                if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', deployment_id):
                    self.send_error_json(404, 'not_found', 'Deployment not found')
                    return
                
                idempotency_key = self.headers.get('Idempotency-Key')
                if not idempotency_key:
                    self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                    return
                if not re.match(r'^.{1,200}$', idempotency_key):
                    self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                    return
                
                body = self.read_json()
                if not body or 'day' not in body:
                    self.send_error_json(422, 'validation_failed', 'Missing required fields')
                    return
                
                day = body['day']
                packages = body.get('packages', [])
                
                with state_lock:
                    key = (token, idempotency_key, 'scan', deployment_id)
                    if key in state['idempotency_keys']:
                        entry = state['idempotency_keys'][key]
                        self.send_json(entry['status'], entry['body'])
                        return
                    
                    if deployment_id not in state['deployments']:
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                    
                    if day < state['highest_day']:
                        self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                        return
                    
                    seen = set()
                    for pkg in packages:
                        if 'package' not in pkg or 'version' not in pkg:
                            self.send_error_json(422, 'validation_failed', 'Missing package or version in scan')
                            return
                        p = pkg['package']
                        v = pkg['version']
                        if not re.match(r'^[a-z0-9][a-z0-9-]{0,63}$', p):
                            self.send_error_json(422, 'validation_failed', 'Invalid package name')
                            return
                        if not re.match(r'^[0-9]+\.[0-9]+\.[0-9]+$', v):
                            self.send_error_json(422, 'validation_failed', 'Invalid version format')
                            return
                        if (p, v) in seen:
                            self.send_error_json(422, 'validation_failed', 'Duplicate package in scan')
                            return
                        seen.add((p, v))
                        if (p, v) not in state['releases']:
                            self.send_error_json(409, 'unknown_release', f'Release {p}@{v} not found')
                            return
                    
                    d = state['deployments'][deployment_id]
                    old_packages = list(d.get('packages', []))
                    d['packages'] = [{'package': p['package'], 'version': p['version']} for p in packages]
                    d['last_scan_day'] = day
                    
                    state['highest_day'] = max(state['highest_day'], day)
                    
                    for pkg in old_packages:
                        for a_id, adv in list(state['advisories'].items()):
                            if adv['package'] != pkg['package']:
                                continue
                            if 'opened_day' in adv:
                                if pkg['version'] not in [p['version'] for p in packages if p['package'] == pkg['package']]:
                                    pass
                    
                    for pkg in packages:
                        for a_id, adv in list(state['advisories'].items()):
                            if adv['package'] != pkg['package']:
                                continue
                            if 'opened_day' not in adv:
                                if version_in_range(pkg['version'], adv['ranges']):
                                    adv['opened_day'] = day
                                    state['advisories'][a_id] = adv
                    for a_id, adv in list(state['advisories'].items()):
                        if 'opened_day' in adv and adv.get('opened_day') == day:
                            pkg_name = adv['package']
                            pkg_ver = None
                            for p in packages:
                                if p['package'] == pkg_name:
                                    pkg_ver = p['version']
                                    break
                            if pkg_ver:
                                if not version_in_range(pkg_ver, adv['ranges']):
                                    del state['advisories'][a_id]
                    
                    deployments = sorted(state['deployments'].values(), key=lambda x: x['deployment_id'])
                    
                    state['idempotency_keys'][key] = {'status': 200, 'body': {'deployment': d}, 'response': 200}
                    self.send_json(200, {'deployment': d})
                return

        if path.startswith('/deployments/') and not path.endswith('/scans'):
            if path.endswith('/changes'):
                if role != 'ops':
                    self.send_error_json(403, 'forbidden', 'Token not allowed to change deployments')
                    return
                
                parts = path.split('/')
                if len(parts) >= 4:
                    deployment_id = parts[2]
                    if not re.match(r'^[A-Za-z0-9_.:-]{1,64}$', deployment_id):
                        self.send_error_json(404, 'not_found', 'Deployment not found')
                        return
                    
                    idempotency_key = self.headers.get('Idempotency-Key')
                    if not idempotency_key:
                        self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                        return
                    if not re.match(r'^.{1,200}$', idempotency_key):
                        self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                        return
                    
                    body = self.read_json()
                    if not body or ('criticality' not in body and 'windows' not in body):
                        self.send_error_json(422, 'validation_failed', 'Missing required fields')
                        return
                    
                    if 'day' not in body:
                        self.send_error_json(422, 'validation_failed', 'Missing required fields')
                        return
                    
                    day = body['day']
                    
                    with state_lock:
                        key = (token, idempotency_key, 'change', deployment_id)
                        if key in state['idempotency_keys']:
                            entry = state['idempotency_keys'][key]
                            self.send_json(entry['status'], entry['body'])
                            return
                        
                        if deployment_id not in state['deployments']:
                            self.send_error_json(404, 'not_found', 'Deployment not found')
                            return
                        
                        if day < state['highest_day']:
                            self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                            return
                        
                        d = state['deployments'][deployment_id]
                        if 'criticality' in body:
                            if not isinstance(body['criticality'], int) or body['criticality'] < 1 or body['criticality'] > 5:
                                self.send_error_json(422, 'validation_failed', 'Invalid criticality')
                                return
                            d['criticality'] = body['criticality']
                        if 'windows' in body:
                            if not isinstance(body['windows'], list) or len(body['windows']) == 0:
                                self.send_error_json(422, 'validation_failed', 'Invalid windows')
                                return
                            for w in body['windows']:
                                if not isinstance(w, int) or w < 0 or w > 6:
                                    self.send_error_json(422, 'validation_failed', 'Invalid window')
                                    return
                            if len(set(body['windows'])) != len(body['windows']):
                                self.send_error_json(422, 'validation_failed', 'Duplicate windows')
                                return
                            d['windows'] = body['windows']
                        
                        state['highest_day'] = max(state['highest_day'], day)
                        state['idempotency_keys'][key] = {'status': 200, 'body': {'deployment': d}, 'response': 200}
                        self.send_json(200, {'deployment': d})
                return

        if path == '/plans':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to create plans')
                return
            
            idempotency_key = self.headers.get('Idempotency-Key')
            if not idempotency_key:
                self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                return
            if not re.match(r'^.{1,200}$', idempotency_key):
                self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                return
            
            body = self.read_json()
            if not body or 'day' not in body or 'slots' not in body:
                self.send_error_json(422, 'validation_failed', 'Missing required fields')
                return
            
            day = body['day']
            slots = body['slots']
            
            if not isinstance(slots, int) or slots < 0 or slots > 1000:
                self.send_error_json(422, 'validation_failed', 'Invalid slots')
                return
            
            with state_lock:
                key = (token, idempotency_key, 'plan', day)
                if key in state['idempotency_keys']:
                    entry = state['idempotency_keys'][key]
                    self.send_json(entry['status'], entry['body'])
                    return
                
                if day < state['highest_day']:
                    self.send_error_json(409, 'stale_time', 'Request day is before highest accepted day')
                    return
                
                if day in state['plans']:
                    self.send_error_json(409, 'already_planned', 'Plan already exists for this day')
                    return
                
                exp_list = []
                for e_id, e in state['exposures'].items():
                    d = state['deployments'].get(e['deployment_id'])
                    if d is None:
                        continue
                    if day % 7 not in d['windows']:
                        continue
                    current_ver_info = None
                    current_ver = None
                    for pkg in d.get('packages', []):
                        if pkg['package'] == e['package']:
                            current_ver_info = pkg
                            current_ver = pkg['version']
                            break
                    if current_ver is None:
                        continue
                    closed = False
                    for adv in state['advisories'].values():
                        if adv['advisory_id'] == e['advisory_id']:
                            continue
                        if adv['package'] != e['package']:
                            continue
                        new_ver = None
                        for r in state['releases']:
                            if r[0] == e['package'] and version_newer_than(r[1], current_ver):
                                if new_ver is None or compare_version(r[1], new_ver) < 0:
                                    new_ver = r[1]
                        if new_ver:
                            for r in adv['ranges']:
                                if not version_in_range(new_ver, r):
                                    closed = True
                                    break
                    if not closed:
                        weight = d.get('criticality', 1) * e['severity'] * (10 if e['exploited'] else 1) * (5 if state['highest_day'] > e['fix_by'] else 1)
                        exp_list.append({'deployment_id': e['deployment_id'], 'advisory_id': e['advisory_id'], 'weight': weight, 'package': e['package']})
                
                exp_list.sort(key=lambda x: (-x['weight'], x['deployment_id'], x['advisory_id']))
                
                upgrades = []
                used_deployments = set()
                for exp in exp_list:
                    d_id = exp['deployment_id']
                    pkg = exp['package']
                    if d_id in used_deployments:
                        continue
                    if any(u['deployment_id'] == d_id and u['package'] == pkg for u in upgrades):
                        continue
                    if len(upgrades) >= slots:
                        break
                    
                    d = state['deployments'][d_id]
                    current_ver = None
                    for pkg_info in d.get('packages', []):
                        if pkg_info['package'] == pkg:
                            current_ver = pkg_info['version']
                            break
                    
                    if current_ver is None:
                        continue
                    
                    new_ver = None
                    for r in sorted(state['releases']):
                        if r[0] == pkg and version_newer_than(r[1], current_ver):
                            new_ver = r[1]
                            break
                    
                    if new_ver is None:
                        continue
                    
                    upgrades.append({'deployment_id': d_id, 'package': pkg, 'version': new_ver})
                    if any(u['deployment_id'] == d_id for u in upgrades):
                        used_deployments.add(d_id)
                
                plan = {
                    'day': day,
                    'slots': slots,
                    'upgrades': upgrades
                }
                state['plans'][day] = plan
                state['highest_day'] = max(state['highest_day'], day)
                state['idempotency_keys'][key] = {'status': 201, 'body': {'plan': plan}, 'response': 201}
                self.send_json(201, {'plan': plan})
            return

        if path == '/_test/reset':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to reset')
                return
            
            idempotency_key = self.headers.get('Idempotency-Key')
            if not idempotency_key:
                self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                return
            if not re.match(r'^.{1,200}$', idempotency_key):
                self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                return
            
            body = self.read_json()
            if not body:
                self.send_error_json(422, 'validation_failed', 'Invalid JSON body')
                return
            
            with state_lock:
                key = (token, idempotency_key, 'reset')
                if key in state['idempotency_keys']:
                    entry = state['idempotency_keys'][key]
                    self.send_json(entry['status'], entry['body'])
                    return
                
                if 'teams' not in body or 'deployments' not in body:
                    self.send_error_json(422, 'validation_failed', 'Missing required fields')
                    return
                
                for t in body['teams']:
                    if 'team_id' not in t or 'token' not in t:
                        self.send_error_json(422, 'validation_failed', 'Invalid team')
                        return
                
                for d in body['deployments']:
                    if 'deployment_id' not in d or 'team_id' not in d:
                        self.send_error_json(422, 'validation_failed', 'Invalid deployment')
                        return
                    if d['team_id'] not in [t['team_id'] for t in body['teams']]:
                        self.send_error_json(422, 'validation_failed', 'Deployment team not found in teams')
                        return
                    if 'criticality' in d and (not isinstance(d['criticality'], int) or d['criticality'] < 1 or d['criticality'] > 5):
                        self.send_error_json(422, 'validation_failed', 'Invalid criticality')
                        return
                    if 'windows' in d:
                        if not isinstance(d['windows'], list) or len(d['windows']) == 0:
                            self.send_error_json(422, 'validation_failed', 'Invalid windows')
                            return
                        for w in d['windows']:
                            if not isinstance(w, int) or w < 0 or w > 6:
                                self.send_error_json(422, 'validation_failed', 'Invalid window')
                                return
                        if len(set(d['windows'])) != len(d['windows']):
                            self.send_error_json(422, 'validation_failed', 'Duplicate windows')
                            return
                
                feed_token = body.get('feed_token')
                scanner_token = body.get('scanner_token')
                ops_token = body.get('ops_token')
                
                state['teams'] = {}
                state['deployments'] = {}
                state['releases'] = set()
                state['advisories'] = {}
                state['scans'] = {}
                state['changes'] = {}
                state['plans'] = {}
                state['exposures'] = {}
                state['highest_day'] = 0
                state['idempotency_keys'] = {}
                
                for t in body['teams']:
                    state['teams'][t['team_id']] = t
                
                if feed_token:
                    state['tokens'][feed_token] = {'team_id': None, 'role': 'feed'}
                if scanner_token:
                    state['tokens'][scanner_token] = {'team_id': None, 'role': 'scanner'}
                if ops_token:
                    state['tokens'][ops_token] = {'team_id': None, 'role': 'ops'}
                
                for t in body['teams']:
                    state['tokens'][t['token']] = {'team_id': t['team_id'], 'role': 'team'}
                
                for d in body['deployments']:
                    dd = d.copy()
                    dd['packages'] = []
                    dd['last_scan_day'] = None
                    state['deployments'][d['deployment_id']] = dd
                
                state['idempotency_keys'][key] = {'status': 204, 'body': {}, 'response': 204}
                self.send_response(204)
                self.end_headers()
            return

        if path == '/_test/export':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to export state')
                return
            
            with state_lock:
                export_data = {
                    'teams': list(state['teams'].values()),
                    'deployments': [],
                    'feed_token': None,
                    'scanner_token': None,
                    'ops_token': None,
                    'releases': [{'package': p, 'version': v} for p, v in state['releases']],
                    'advisories': list(state['advisories'].values()),
                    'scans': {},
                    'changes': {},
                    'plans': {k: v for k, v in state['plans'].items()},
                    'highest_day': state['highest_day']
                }
                
                for t_id, t in state['teams'].items():
                    for tok, info in state['tokens'].items():
                        if info.get('team_id') == t_id and info.get('role') == 'feed':
                            export_data['feed_token'] = tok
                        elif info.get('team_id') == t_id and info.get('role') == 'scanner':
                            export_data['scanner_token'] = tok
                        elif info.get('team_id') == t_id and info.get('role') == 'ops':
                            export_data['ops_token'] = tok
                        elif info.get('team_id') == t_id and info.get('role') == 'team':
                            pass
                
                for d_id, d in state['deployments'].items():
                    export_data['deployments'].append({
                        'deployment_id': d_id,
                        'team_id': d['team_id'],
                        'criticality': d.get('criticality', 1),
                        'windows': d.get('windows', [0]),
                        'packages': d.get('packages', []),
                        'last_scan_day': d.get('last_scan_day')
                    })
                
                self.send_json(200, export_data)
            return

        if path == '/_test/import':
            if role != 'ops':
                self.send_error_json(403, 'forbidden', 'Token not allowed to import state')
                return
            
            idempotency_key = self.headers.get('Idempotency-Key')
            if not idempotency_key:
                self.send_error_json(422, 'validation_failed', 'Missing Idempotency-Key')
                return
            if not re.match(r'^.{1,200}$', idempotency_key):
                self.send_error_json(422, 'validation_failed', 'Invalid Idempotency-Key')
                return
            
            body = self.read_json()
            if not body:
                self.send_error_json(422, 'validation_failed', 'Invalid JSON body')
                return
            
            with state_lock:
                key = (token, idempotency_key, 'import')
                if key in state['idempotency_keys']:
                    entry = state['idempotency_keys'][key]
                    self.send_json(entry['status'], entry['body'])
                    return
                
                if 'teams' not in body or 'deployments' not in body:
                    self.send_error_json(422, 'validation_failed', 'Invalid import format')
                    return
                
                for t in body['teams']:
                    if 'team_id' not in t or 'token' not in t:
                        self.send_error_json(422, 'validation_failed', 'Invalid team')
                        return
                
                for d in body['deployments']:
                    if 'deployment_id' not in d or 'team_id' not in d:
                        self.send_error_json(422, 'validation_failed', 'Invalid deployment')
                        return
                    if d['team_id'] not in [t['team_id'] for t in body['teams']]:
                        self.send_error_json(422, 'validation_failed', 'Deployment team not found in teams')
                        return
                
                state['teams'] = {}
                state['deployments'] = {}
                state['releases'] = set()
                state['advisories'] = {}
                state['scans'] = {}
                state['changes'] = {}
                state['plans'] = {}
                state['exposures'] = {}
                state['tokens'] = {}
                state['highest_day'] = body.get('highest_day', 0)
                state['idempotency_keys'] = {}
                
                for t in body['teams']:
                    state['teams'][t['team_id']] = t
                
                for t in body['teams']:
                    state['tokens'][t['token']] = {'team_id': t['team_id'], 'role': 'team'}
                
                if body.get('feed_token'):
                    state['tokens'][body['feed_token']] = {'team_id': None, 'role': 'feed'}
                if body.get('scanner_token'):
                    state['tokens'][body['scanner_token']] = {'team_id': None, 'role': 'scanner'}
                if body.get('ops_token'):
                    state['tokens'][body['ops_token']] = {'team_id': None, 'role': 'ops'}
                
                for d in body['deployments']:
                    dd = d.copy()
                    dd['packages'] = d.get('packages', [])
                    dd['last_scan_day'] = d.get('last_scan_day')
                    dd['criticality'] = d.get('criticality', 1)
                    dd['windows'] = d.get('windows', [0])
                    state['deployments'][d['deployment_id']] = dd
                
                for r in body.get('releases', []):
                    state['releases'].add((r['package'], r['version']))
                
                for a in body.get('advisories', []):
                    state['advisories'][a['advisory_id']] = a
                
                for p_id, p in body.get('plans', {}).items():
                    state['plans'][int(p_id) if isinstance(p_id, int) else p_id] = p
                
                state['idempotency_keys'][key] = {'status': 204, 'body': {}, 'response': 204}
                self.send_response(204)
                self.end_headers()
            return

        self.send_error_json(404, 'not_found', 'Not found')

def run_server():
    port = int(os.environ.get('PORT', 5000))
    server = HTTPServer(('0.0.0.0', port), ExposureHandler)
    print(f'Starting server on port {port}')
    server.serve_forever()

if __name__ == '__main__':
    run_server()