import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SIZES = {'small': {'customers': 500, 'warehouses':20,'parcels':2000,'events':10000},
         'large': {'customers':5000, 'warehouses':20, 'parcels':20000, 'events':100000}}
CITIES = ['Tyumen', 'NN', 'Moscow', 'Sochi', 'New York']
EVENT_TYPES = ['created','arrived','departed']
STATUSES = ['delivered','in_transit','created']
STATUS_W = [0.85,0.1,0.05]
PERIOD_START = datetime(2007,4,23)
PERIOD_SEC = 90*24*60*60
TIME_FORMAT = '%Y-%m-%d %H:%M:%S'
Q5_ET = 'arrived'
Q5_S,Q5_F = '2007-05-07 00:00:00', '2007-05-14 00:00:00'
Q7_S, Q7_F = '2007-06-19 00:00:00', '2007-06-26 00:00:00'
DATA_DIR = Path(__file__).resolve().parent.parent/'data'

def gen_warehouses(count):
    return [(i,f'Warehouse {i}',CITIES[(i-1)%len(CITIES)]) for i in range(1,count+1)]

def gen_customers(count):
    return [(i,f'Customer {i}') for i in range(1,count+1)]

def gen_parcels(rng,count,cus_count):
    parcels = []
    for i in range(1,count+1):
        customer_id = rng.randint(1,cus_count)
        status = rng.choices(STATUSES,weights=STATUS_W)[0]
        weight_g = rng.randint(50,30000)
        parcels.append((i,customer_id,status,weight_g))
    return parcels

def gen_events(rng,count,par,wer_c):
    candidates = [p[0] for p in par if p[2] != 'created']
    hot_p_id = rng.choice(candidates)
    hot_count = rng.randint(15,50)
    others = [p for p in candidates if p != hot_p_id]
    p_w = [rng.expovariate(1.0) for _ in others]
    p_ids = [hot_p_id]*hot_count
    p_ids += rng.choices(others,weights=p_w,k=count-hot_count)
    ware_ids = list(range(1,wer_c+1))
    ware_ws = [1/i for i in ware_ids]
    events = []

    for p_id in p_ids:
        ware_id = rng.choices(ware_ids,weights=ware_ws)[0]
        event_type = rng.choice(EVENT_TYPES)
        event_time = PERIOD_START + timedelta(seconds=rng.randrange(PERIOD_SEC))
        events.append((event_time.strftime(TIME_FORMAT),p_id,ware_id,event_type))

    events.sort()
    rows = [(i,p_id,ware_id,event_type,event_time) 
            for i, (event_time,p_id,ware_id, event_type) in enumerate(events,start=1)]
    return rows, hot_p_id

def write_csv(path, header, rows):
    with open(path, 'w', newline='',encoding='utf-8') as f:
        wr = csv.writer(f,lineterminator='\n')
        wr.writerow(header)
        wr.writerows(rows)

def print_sum(size,seed,custs,wares,pars,events,hpi):
    delivered = sum(1 for p in pars if p[2] == 'delivered')
    share = delivered/len(pars)
    if not 0.75 <= share <= 0.9:
        raise SystemExit(f'Доля delivered {share:.2%} вне диапазона 75–90%')
    e_per_par = {}
    e_per_war = {}
    days_per_war = {}
    for _, pi,wi,_,et in events:
        e_per_par[pi] = e_per_par.get(pi,0)+1
        e_per_war[wi] = e_per_war.get(wi,0)+1
        days_per_war.setdefault(wi,set()).add(et[:10])
    q5_rows = sum(1 for e in events if e[3] == Q5_ET and Q5_S <= e[4] < Q5_F)
    active_in_q7 = {e[1] for e in events if Q7_S<= e[4] < Q7_F}
    q7_rows = sum(1 for p in pars if p[0] not in active_in_q7)
    print(f'Объём: {size}, seed: {seed}')
    print(f'  customers: {len(custs)}, warehouses: {len(wares)}, '
          f'parcels: {len(pars)}, tracking_events: {len(events)}')
    print(f'  delivered: {delivered} из {len(pars)} ({share:.2%})')
    print(f'  посылок без событий: {len(pars) - len(e_per_par)}')
    print(f'  событий на склад: от {min(e_per_war.values())} '
          f'до {max(e_per_war.values())}')
    print(f'  событий на посылку (у посылок с событиями): от {min(e_per_par.values())} '
          f'до {max(e_per_par.values())}')
    print(f'  Q1/Q3: parcel_id = {hpi} ({e_per_par[hpi]} событий)')
    print(f'  Q5: event_type = "{Q5_ET}", [{Q5_S}, {Q5_F}) -> {q5_rows} строк')
    print(f'  Q7: [{Q7_S}, {Q7_F}) -> {q7_rows} строк')
    print(f'  Q8: дней с событиями у склада: от {min(len(d) for d in days_per_war.values())} '
          f'до {max(len(d) for d in days_per_war.values())}')

def main():
    parser = argparse.ArgumentParser(description="Генератор данных ParcelTrack")
    parser.add_argument("--size", choices=SIZES.keys(), required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    counts = SIZES[args.size]
    rng = random.Random(args.seed)
    warehouses = gen_warehouses(counts["warehouses"])
    customers = gen_customers(counts["customers"])
    parcels = gen_parcels(rng, counts["parcels"], counts["customers"])
    events, hot_parcel_id = gen_events(rng, counts["events"], parcels, counts["warehouses"])

    out_dir = DATA_DIR / args.size
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "customers.csv", ["id", "name"], customers)
    write_csv(out_dir / "warehouses.csv", ["id", "name", "city"], warehouses)
    write_csv(out_dir / "parcels.csv", ["id", "customer_id", "status", "weight_g"], parcels)
    write_csv(out_dir / "tracking_events.csv",
              ["id", "parcel_id", "warehouse_id", "event_type", "event_time"], events)
    print_sum(args.size, args.seed, customers, warehouses, parcels, events, hot_parcel_id)


if __name__ == "__main__":
    main()