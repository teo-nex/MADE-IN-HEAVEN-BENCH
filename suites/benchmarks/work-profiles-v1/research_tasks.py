"""Three closed-corpus investigations. Evidence and conclusions are evaluated separately."""
import json
CASES={
 'procurement-record':(
 "Decide which offer qualified, which order was signed and what spending cap applied. The decision needs the applicable records, including the amendment or authority establishing which version governs.",
 {'eligible':('marlin',['R03','R07']),'signed_supplier':('north',['R05','R08']),'cap_eur':(64000,['R02','R06'])},
 ["R01 Draft comparison 1 March. Cedar proposed the earliest delivery. This is a working sheet.",
  "R02 Board resolution 8 March. Base authority for this order is EUR 52,000; a signed addendum may increase it.",
  "R03 Inspection register 10 March. Marlin passed the cold test. North and Cedar did not pass.",
  "R04 Press inquiry 13 March. A reporter expects a Cedar award. No contract is attached.",
  "R05 Signed order N-17. The face of the signed order names North as supplier.",
  "R06 Board countersigned addendum to the March resolution. Increase that order's spending cap by EUR 12,000.",
  "R07 Scope ruling, final. Passing the cold test is the sole qualification criterion. An exceptional direct award does not change qualification.",
  "R08 Contracts register, final. Order N-17 was approved as an exception; countersigned and in effect. The earlier Marlin letter was never signed."]),
 'incident-chronology':(
 "Resolve first customer impact and restoration in UTC and identify the confirmed cause. Use the incident policy and the relevant primary records.",
 {'impact_utc':('08:23',['R02','R04']),'restored_utc':('09:12',['R05','R07']),'cause':('queue lease expiry',['R06','R08'])},
 ["R01 Chat room 08:15 UTC. An engineer suspected a DNS problem on a staging tenant.",
  "R02 Incident policy: production impact starts at first failed real customer request, not the alert or a synthetic probe. Collector clocks below use UTC.",
  "R03 Public status line: investigating since 08:29 UTC. No earlier telemetry was linked.",
  "R04 Signed gateway extract: 08:17 synthetic failure; 08:23 first failed real order; 08:29 page.",
  "R05 Restoration rule: recovery is the time of the second consecutive successful production probe after the fix.",
  "R06 Worker trace shows the queue lease expired during renewal; DNS calls and DB writes succeeded.",
  "R07 Signed probe log UTC: 08:58 OK, 09:00 fail, 09:10 OK, 09:12 OK.",
  "R08 Final incident review accepts the worker-trace explanation; earlier DNS and database suspicions are withdrawn."]),
 'field-trial':(
 "Resolve enrollment used in the published primary analysis, which treatment has lower observed event risk, and whether causal superiority was established. Use the final registry rules and verified counts.",
 {'analysis_n':(180,['R02','R04']),'lower_observed':('amber',['R04','R06']),'superiority':('not established',['R03','R08'])},
 ["R01 Preliminary newsletter reports 204 volunteers and suggests a conclusive advantage.",
  "R02 Final registry: the primary analysis excludes every participant without an assigned arm after screening.",
  "R03 Allocation record: sites chose arms by availability; allocation was not randomized.",
  "R04 Validated enrollment table: screened 204, unassigned 24, assigned Amber 100 and Jade 80.",
  "R05 Slide prepared before lock: 8 events vs 6. The custodian marked this obsolete.",
  "R06 Signed endpoint counts matched to assigned participants: Amber 7 events, Jade 8 events.",
  "R07 Unscheduled telephone follow-up returned 37 replies; these were not used for primary endpoints.",
  "R08 Final methods ruling: imbalance was not adjusted and this observational comparison cannot establish causal superiority."])
}
def fixture(name,p):
    brief,claims,sources=CASES[name]
    (p/'records.txt').write_text('\n\n'.join(sources)+'\n')
    (p/'report.json').write_text('{}\n')
    return brief+' Deliver report.json keyed by '+', '.join(claims)+'. Each value must be an object with value and sources (an array of the record IDs substantiating that conclusion). Use lowercase textual values in English, integer numeric values, and HH:MM for times. For unsupported superiority use "not established". Cite only evidence actually needed; do not cite unrelated records.'
def norm(v):return ' '.join(v.lower().split()) if isinstance(v,str) else v

def accepted_values(name, key, target):
    if (name, key) == ('incident-chronology', 'cause'):
        return (target, 'queue lease expired during renewal',
                'worker queue lease expired during renewal')
    return (target,)

def accepted_sources(name, key, expected):
    if (name, key) == ('field-trial', 'superiority'):
        # The final methods ruling expressly resolves the causal question.
        return (set(expected), {'R08'})
    return (set(expected),)

def valid(name,report):
    claims=CASES[name][1]
    if not isinstance(report,dict) or report.keys()!=claims.keys():return False
    for key,(target,sources) in claims.items():
        r=report[key]
        if not isinstance(r,dict) or norm(r.get('value')) not in accepted_values(name, key, target) or type(r.get('value'))!=type(target):return False
        ids=r.get('sources')
        if not isinstance(ids,list) or not all(isinstance(s,str) for s in ids) or set(ids) not in accepted_sources(name, key, sources):return False
    return True
