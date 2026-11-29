import { useEffect, useState } from 'react';
import api from '../services/api';
import { formatDhakaDateTime } from '../utils/datetime';
import type { Stats, Slot } from '../types';
import SlotGrid from '../components/SlotGrid';
import StatCard from '../components/StatCard';
import CameraSidebar from '../components/CameraSidebar';
import { 
  Activity,
  CarFront,
  CircleDollarSign,
  ParkingCircle,
  ShieldCheck,
  TicketCheck,
  RefreshCw,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from 'recharts';

type ForecastPoint={hour:string;expected_arrivals:number;expected_occupied_slots:number;expected_occupancy_percent:number;demand:'LOW'|'MODERATE'|'HIGH';sample_weeks:number};

export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [forecast, setForecast] = useState<ForecastPoint[]>([]);
  const [forecastError, setForecastError] = useState('');
  const [refreshing,setRefreshing]=useState(false);
  const [healthStatus,setHealthStatus]=useState<'CHECKING'|'ONLINE'|'DEGRADED'|'OFFLINE'>('CHECKING');
  const [statsError,setStatsError]=useState('');
  const [slotsError,setSlotsError]=useState('');

  const checkHealth=async()=>{
    setHealthStatus('CHECKING');
    const base=(import.meta.env.VITE_API_URL||'http://localhost:8000/api/v1').replace(/\/api\/v1\/?$/,'');
    try{
      const response=await fetch(`${base}/health`);
      if(!response.ok) throw new Error('Health request failed');
      const data=await response.json();
      setHealthStatus(data.database==='connected'?'ONLINE':'DEGRADED');
    }catch{
      setHealthStatus('OFFLINE');
    }
  };

  const loadDashboard = async () => {
    setRefreshing(true);
    setStatsError(''); setSlotsError('');
    await Promise.all([
      api.get('/dashboard/stats').then(r=>{setStats(r.data)}).catch(()=>setStatsError('Dashboard statistics could not be loaded.')),
      api.get('/slots/',{params:{paginated:true,page:1,page_size:200}}).then(r=>setSlots(Array.isArray(r.data)?r.data:r.data.items)).catch(()=>setSlotsError('Parking-slot summary could not be loaded.')),
      checkHealth(),
    ]);
    setLastUpdated(new Date()); setRefreshing(false);
  };

  useEffect(() => {
    loadDashboard();

    const intervalId = setInterval(loadDashboard, 5000);

    return () => clearInterval(intervalId);
  }, []);

  useEffect(() => {
    const loadForecast = () => api.get('/dashboard/forecast?hours=24')
      .then((response) => { setForecast(response.data.forecast); setForecastError(''); })
      .catch(() => setForecastError('Forecast is unavailable. Historical data may be insufficient.'));
    void loadForecast();
    const intervalId = setInterval(loadForecast, 60000);
    return () => clearInterval(intervalId);
  }, []);

  const chartData = (stats?.category_breakdown || []).map((category) => ({
    name: category.category,
    value: category.count,
  }));

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 2xl:flex-row">
      <div className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
        <header className="mb-7 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="text-xs font-bold uppercase tracking-[.2em] text-indigo-300">
              Operations Overview
            </div>
            <h1 className="mt-1 text-3xl font-black text-white">
              Smart Parking Control Center
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              AI-assisted live parking management
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className={`flex items-center gap-2 rounded-full border px-4 py-2 text-xs font-bold ${healthStatus==='ONLINE'?'border-emerald-500/20 bg-emerald-500/10 text-emerald-300':healthStatus==='DEGRADED'?'border-amber-500/20 bg-amber-500/10 text-amber-300':healthStatus==='OFFLINE'?'border-rose-500/20 bg-rose-500/10 text-rose-300':'border-sky-500/20 bg-sky-500/10 text-sky-300'}`}>
              <span className={`h-2 w-2 rounded-full ${healthStatus==='ONLINE'?'bg-emerald-400':healthStatus==='DEGRADED'?'bg-amber-400':healthStatus==='OFFLINE'?'bg-rose-400':'bg-sky-400'}`} />
              SYSTEM {healthStatus}
            </div>
            <button type="button" onClick={()=>void loadDashboard()} disabled={refreshing} className="flex min-h-10 items-center gap-2 rounded-full border border-slate-700 px-3 text-xs font-bold text-slate-300 disabled:opacity-50">
              <RefreshCw size={14} className={refreshing?'animate-spin':''}/> {refreshing?'Refreshing…':'Refresh'}
            </button>
          </div>
        </header>

        {(statsError||slotsError)&&(
          <div className="mb-4 grid gap-2 sm:grid-cols-2">
            {statsError&&<div className="rounded-xl border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-300">{statsError} <button type="button" onClick={()=>void loadDashboard()} className="ml-2 font-bold underline">Retry</button></div>}
            {slotsError&&<div className="rounded-xl border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-300">{slotsError} <button type="button" onClick={()=>void loadDashboard()} className="ml-2 font-bold underline">Retry</button></div>}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
          <StatCard
            label="Total Slots"
            value={stats?.total_slots ?? '—'}
            icon={<ParkingCircle />}
          />
          <StatCard
            label="Available"
            value={stats?.available_slots ?? '—'}
            icon={<CircleDollarSign />}
          />
          <StatCard
            label="Occupied"
            value={stats?.occupied_slots ?? '—'}
            icon={<CarFront />}
          />
          <StatCard
            label="Reserved"
            value={stats?.reserved_slots ?? '—'}
            icon={<TicketCheck />}
          />
          <StatCard
            label="Currently Parked"
            value={stats?.currently_parked ?? '—'}
            icon={<Activity />}
          />
          <StatCard
            label="Today's Revenue"
            value={stats ? `৳${stats.today_revenue.toFixed(0)}` : '—'}
            icon={<ShieldCheck />}
          />
        </div>

        <div className="mt-6 grid gap-5 2xl:grid-cols-[1.6fr_.9fr]">
          <SlotGrid slots={slots} />

          <div className="glass rounded-2xl p-5">
            <div className="mb-4">
              <h3 className="font-bold text-white">Vehicle Category Activity</h3>
              <p className="text-xs text-slate-500">
                Today's entry distribution
              </p>
            </div>

            <section className="glass mt-5 rounded-2xl p-5">
              <div className="mb-4 flex flex-wrap items-end justify-between gap-2"><div><h3 className="font-bold text-white">24-hour Parking Demand Forecast</h3><p className="text-xs text-slate-500">Historical occupancy for the same weekday and hour over the last 56 days</p></div><span className="text-xs text-slate-500">LOW · MODERATE · HIGH expected occupancy</span></div>
              {forecastError?<p className="py-8 text-center text-sm text-amber-300">{forecastError}</p>:<div className="h-64"><ResponsiveContainer width="100%" height="100%"><AreaChart data={forecast}><XAxis dataKey="hour" tickFormatter={(value:string)=>new Date(value).toLocaleTimeString([], {hour:'numeric'})} stroke="var(--muted)" fontSize={10}/><Tooltip contentStyle={{backgroundColor:'var(--surface)',border:'1px solid var(--border)',borderRadius:12,color:'var(--foreground)'}} labelFormatter={(value)=>new Date(String(value)).toLocaleString()} formatter={(value,name)=>[`${value}${name==='expected_occupancy_percent'?'%':''}`,name==='expected_occupancy_percent'?'Expected occupancy':name==='expected_occupied_slots'?'Expected occupied slots':'Expected arrivals']}/><Area type="monotone" dataKey="expected_occupancy_percent" name="Expected occupancy" stroke="var(--secondary)" fill="var(--secondary)" fillOpacity={0.18}/></AreaChart></ResponsiveContainer></div>}
              {forecast.length>0&&<div className="mt-3 grid gap-2 sm:grid-cols-3"><div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3"><span className="text-xs text-slate-500">Peak demand</span><div className="mt-1 font-bold text-white">{forecast.reduce((peak,point)=>point.expected_occupancy_percent>peak.expected_occupancy_percent?point:peak).demand}</div></div><div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3"><span className="text-xs text-slate-500">Peak forecast occupancy</span><div className="mt-1 font-bold text-sky-300">{Math.max(...forecast.map(point=>point.expected_occupancy_percent))}%</div></div><div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3"><span className="text-xs text-slate-500">Historical samples</span><div className="mt-1 font-bold text-white">{Math.max(...forecast.map(point=>point.sample_weeks))} week(s)</div></div></div>}
            </section>

            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <XAxis dataKey="name" stroke="var(--muted)" fontSize={10} />
                  <Tooltip
                    contentStyle={{
                      background: 'var(--surface)',
                      border: '1px solid var(--border)',
                      borderRadius: 12,
                      color: 'var(--foreground)',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke="var(--primary)"
                    fill="var(--primary)"
                    fillOpacity={0.18}
                  />
                </AreaChart>
              </ResponsiveContainer> 
            </div>

            <div className="mt-3 rounded-xl border border-slate-800 bg-slate-950/50 p-4">
              <div className="text-xs text-slate-500">Occupancy</div>
              <div className="mt-2 text-2xl font-black text-white">
                {stats?.occupancy ?? 0}%
              </div>
            </div>
          </div>
        </div>

        <p className="mt-3 text-right text-xs text-slate-600">
          Live occupancy refreshes every 5 seconds
          {lastUpdated ? ` · Updated ${lastUpdated.toLocaleTimeString()}` : ''}
          {(statsError||slotsError)&&' · Showing previously loaded data where available (stale)'}
        </p>

      </div>
      <CameraSidebar />
    </div>
  );
}
