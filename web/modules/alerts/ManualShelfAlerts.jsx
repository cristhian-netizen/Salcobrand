"use client";
import {useEffect,useState} from 'react';
import {api,fmt} from '../../lib/sb';
import {profileOf} from '../../lib/profiles.mjs';
import {useApi,Card,ErrorBox,Modal,Loading} from '../sb/ui';
import SortableTable from '../tables/SortableTable';
import HomeReadingDetail from '../home/HomeReadingDetail';
import IncorporateShelf from './IncorporateShelf';

export default function ManualShelfAlerts({user,go,store=''}) {
  const role=profileOf(user),allowed=['admin','analyst'].includes(role);
  const {data,error,reload}=useApi(()=>allowed?api('/api/manual-shelves?'+new URLSearchParams({store})):Promise.resolve([]),[allowed,store]);
  const [selected,setSelected]=useState(null);
  useEffect(()=>{
    if(!allowed)return;
    const refresh=()=>{if(document.visibilityState==='visible')reload();};
    const timer=setInterval(refresh,30000);window.addEventListener('focus',refresh);
    return()=>{clearInterval(timer);window.removeEventListener('focus',refresh);};
  },[allowed,reload]);
  if(!allowed)return null;
  return <><ErrorBox error={error} onRetry={reload}/>{!!data?.length && <Card title={role==='admin'?'Góndolas nuevas aprobadas pendientes de incorporar':'Góndolas no registradas: mediciones pendientes de revisión'} subtitle={role==='admin'?'El analista aprobó estas mediciones manuales. Revisa los datos para incorporar la góndola y asignarla a sus PDV.':'Se escaneó una góndola que no estaba registrada en el PDV. Revisa la evidencia para aprobar o rechazar la medición.'} body={false}>
    <div className="sb-table"><SortableTable><thead><tr><th>Medición</th><th>PDV</th><th>Descripción ingresada</th><th>Medición hecha por</th><th>Fecha</th><th>Acciones</th></tr></thead><tbody>{data.map(row=><tr key={row.id}><td>#{row.id}</td><td>{row.store_name}<small>{row.store_id}</small></td><td>{row.description}<small>{row.count} góndola(s) · {row.depths.length} niveles</small></td><td>{row.captured_by}</td><td data-sort-value={row.created_at}>{fmt.dateTime(row.created_at)}</td><td><button type="button" onClick={()=>setSelected(row)}>{role==='admin'?'Revisar e incorporar':'Revisar medición'}</button></td></tr>)}</tbody></SortableTable></div>
  </Card>}{selected && (role==='admin'?<IncorporateShelf row={selected} onClose={()=>{setSelected(null);reload();}}/>:<HomeReadingDetail row={selected} user={user} go={go} onClose={()=>{setSelected(null);reload();}}/>)}</>;
}
