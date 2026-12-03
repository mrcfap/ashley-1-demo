"""Deterministic linear DAG simulation. Assumptions are supplied, not learned."""
import math

def simulate(baseline, edges, interventions):
    if not baseline or len(baseline)>100 or len(edges)>500 or not interventions.keys() <= baseline.keys():
        raise ValueError('Invalid scenario')
    def number(v):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
            raise ValueError('Finite number required')
        return float(v)
    values={k:number(v) for k,v in baseline.items()}
    incoming={k:[] for k in values}
    for source,target,weight in edges:
        if source not in values or target not in values: raise ValueError('Unknown variable')
        incoming[target].append((source,number(weight)))
    changes={}; pending=set(values)
    while pending:
        ready=sorted(k for k in pending if all(s in changes for s,_ in incoming[k]))
        if not ready: raise ValueError('Cyclic graph')
        for k in ready:
            changes[k]=number(interventions[k])-values[k] if k in interventions else number(sum(changes[s]*w for s,w in incoming[k]))
            pending.remove(k)
    return {'values':{k:number(v+changes[k]) for k,v in values.items()},'delta':changes,'status':'conditional_simulation','assumptions_verified':False}
