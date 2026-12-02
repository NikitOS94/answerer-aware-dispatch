"""Transfers that turn infeasible mid-way, from an archive of GTFS-Realtime TripUpdates.

For every pair of trips on different routes that serve the same stop, with a scheduled
transfer window of MIN_GAP..MAX_GAP minutes (arrival of trip A, departure of trip B),
the script asks:
  1. Was the transfer missed? The realised time of each event is approximated by the last
     prediction published before the event dropped out of the feed.
  2. If missed, did the feed still show the transfer as feasible when trip A left its first
     observed stop (the plan looked fine when it was under way)?
  3. How many minutes before the scheduled departure of B did the feed first show the miss
     and keep showing it (the earliest point at which an agent could have known)?
Scheduled times are recovered as predicted time minus the published delay.

Usage: python3 transfers.py ARCHIVE_DIR [--min-gap 3] [--max-gap 10] [--slack 1] [--out results.json]
ARCHIVE_DIR contains YYYY-MM-DD/HHMMSS_tripupdates.pb.gz files written by archiver/archive_kcm.sh.
Requires: pip install gtfs-realtime-bindings
"""
import argparse, glob, gzip, json, os, statistics
from collections import defaultdict
from google.transit import gtfs_realtime_pb2

def snapshots(root):
    for path in sorted(glob.glob(os.path.join(root, '*', '*_tripupdates.pb.gz'))):
        feed = gtfs_realtime_pb2.FeedMessage()
        try:
            feed.ParseFromString(gzip.open(path).read())
        except Exception:
            continue
        yield feed

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('--min-gap', type=float, default=3)
    ap.add_argument('--max-gap', type=float, default=10); ap.add_argument('--slack', type=float, default=1)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    # history[(trip, stop)] = list of (feed_time, predicted_time, kind) ; kind 'arr' or 'dep'
    hist = defaultdict(list)
    sched = {}                 # (trip, stop, kind) -> scheduled time
    route = {}                 # trip -> route
    first_stop = {}            # trip -> (seq, stop)
    n_snap = 0
    for feed in snapshots(a.root):
        n_snap += 1
        T = feed.header.timestamp
        for e in feed.entity:
            if not e.HasField('trip_update'):
                continue
            tu = e.trip_update
            trip = (tu.trip.trip_id, tu.trip.start_date)
            route[trip] = tu.trip.route_id
            for s in tu.stop_time_update:
                key = (trip, s.stop_id)
                if trip not in first_stop or s.stop_sequence < first_stop[trip][0]:
                    first_stop[trip] = (s.stop_sequence, s.stop_id)
                for kind, ev in (('arr', s.arrival), ('dep', s.departure)):
                    if ev.time:
                        hist[key + (kind,)].append((T, ev.time))
                        if (key + (kind,)) not in sched and ev.HasField('delay'):
                            sched[key + (kind,)] = ev.time - ev.delay
    if n_snap < 2:
        raise SystemExit('need at least two snapshots')

    def realised(k):
        h = hist.get(k)
        return h[-1][1] if h else None

    def pred_at(k, t):
        """latest prediction for event k published at or before feed time t"""
        best = None
        for T, v in hist.get(k, ()):
            if T <= t: best = v
            else: break
        return best

    # index scheduled events by stop
    arrs = defaultdict(list); deps = defaultdict(list)
    for (trip, stop, kind), t in sched.items():
        (arrs if kind == 'arr' else deps)[stop].append((t, trip))
    last_feed_time = max(v[-1][0] for v in hist.values())
    pairs = []
    for stop, alist in arrs.items():
        dlist = sorted(deps.get(stop, []))
        for ta, A in alist:
            for td, B in dlist:
                gap = (td - ta) / 60
                if gap < a.min_gap: continue
                if gap > a.max_gap: break
                if route[A] == route[B]: continue
                kA, kB = (A, stop, 'arr'), (B, stop, 'dep')
                # only judge transfers whose events have both passed (dropped out of the feed)
                if hist[kA][-1][0] >= last_feed_time or hist[kB][-1][0] >= last_feed_time:
                    continue
                if len(hist[kA]) < 2 or len(hist[kB]) < 2:
                    continue
                ra, rb = realised(kA), realised(kB)
                missed = ra + a.slack * 60 > rb
                rec = {'stop': stop, 'gap_min': round(gap, 1), 'missed': missed}
                if missed:
                    # moment A left its first observed stop
                    fseq, fstop = first_stop[A]
                    kA0 = (A, fstop, 'dep')
                    t_start = realised(kA0) or hist[kA][0][0]
                    pa, pb = pred_at(kA, t_start), pred_at(kB, t_start)
                    rec['looked_feasible_at_start'] = (pa is not None and pb is not None
                                                       and pa + a.slack * 60 <= pb)
                    # earliest feed time from which the miss was shown continuously
                    times = sorted({T for T, _ in hist[kA]} | {T for T, _ in hist[kB]})
                    reveal = None
                    for T in times:
                        pa, pb = pred_at(kA, T), pred_at(kB, T)
                        if pa is None or pb is None: continue
                        shown = pa + a.slack * 60 > pb
                        if shown and reveal is None: reveal = T
                        elif not shown: reveal = None
                    if reveal is not None:
                        rec['lead_min'] = round((sched[kB] - reveal) / 60, 1)
                pairs.append(rec)
    missed = [p for p in pairs if p['missed']]
    mid = [p for p in missed if p.get('looked_feasible_at_start')]
    leads = [p['lead_min'] for p in missed if 'lead_min' in p]
    out = {
        'snapshots': n_snap, 'transfers_judged': len(pairs), 'missed': len(missed),
        'share_missed': round(len(missed) / len(pairs), 4) if pairs else None,
        'missed_that_looked_feasible_at_start': len(mid),
        'share_of_missed_turning_infeasible_mid_way': round(len(mid) / len(missed), 4) if missed else None,
        'median_lead_min': statistics.median(leads) if leads else None,
        'params': vars(a),
    }
    print(json.dumps(out, indent=2))
    if a.out:
        json.dump({'summary': out, 'pairs': pairs}, open(a.out, 'w'))

if __name__ == '__main__':
    main()
