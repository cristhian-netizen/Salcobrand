'use client';
import InstanceClassification from './InstanceClassification';
import {sortByName} from './shared';
import {ErrorBox} from '../sb/ui';

export default function ShelfDistributions({rows,types,categories,quantity,onChange,error}) {
  const edit=(row,values)=>onChange(rows.map(item=>item.key===row.key?{...item,...values}:item),row,values);
  return <fieldset className="full store-instance-editor"><legend>Góndolas de este punto de venta</legend>
    <p className="sb-hint">Cada fila distribuye una cantidad de góndolas físicas del tipo indicado. El nombre es texto libre. Usa otra ubicación para una exhibición separada; las posiciones se organizan automáticamente de izquierda a derecha según el orden de las filas.</p>
    <div className="distribution-capacities">{sortByName(types).map(type=>{
      const used=rows.filter(row=>row.type_id===type.id).reduce((sum,row)=>sum+Number(row.count || 0),0);
      const available=Number(quantity(type));
      return <span key={type.id} className={used>available?'distribution-overflow':''}><b>{type.name}</b>: {used} distribuidas / {available} disponibles</span>;
    })}</div>
    <ErrorBox error={error}/>
    {rows.filter(row=>row.count!==0).map(row=><div className="store-instance-row" key={row.key}>
      <label>Nombre de góndola en este PDV<input maxLength={120} value={row.label} placeholder="Texto libre" onChange={event=>edit(row,{label:event.target.value})}/></label>
      <label>Tipo de góndola<select value={row.type_id} onChange={event=>edit(row,{type_id:event.target.value})}>{sortByName(types).map(type=><option key={type.id} value={type.id} disabled={type.status!=='Activo' && type.id!==row.type_id}>{type.name}</option>)}</select></label>
      <label>Ubicación / conjunto<input maxLength={120} required={Number(row.count)>1} value={row.location} placeholder="Ej.: Pasillo central o junto a cajas" onChange={event=>edit(row,{location:event.target.value})}/></label>
      <label>Góndolas consecutivas<input type="number" min="1" max="10000" step="1" required value={row.count} onChange={event=>edit(row,{count:event.target.value===''?'':event.target.value==='0'?'0':Number(event.target.value)})}/></label>
      <InstanceClassification categories={categories} value={row.classification} onChange={classification=>edit(row,{classification})}/>
      <div className="full sb-actions"><small>{row.members.length ? 'Identidad e historial conservados' : 'Se utilizarán góndolas disponibles del PDV'}</small><button type="button" onClick={()=>edit(row,{count:0})}>Quitar distribución</button></div>
    </div>)}
    {!rows.some(row=>row.count!==0)&&<p className="sb-hint">Las góndolas disponibles aún no tienen una distribución configurada.</p>}
    <div className="sb-actions"><button type="button" disabled={!types.some(type=>type.status==='Activo')} onClick={()=>onChange([...rows,{key:crypto.randomUUID(),type_id:types.find(type=>type.status==='Activo')?.id || '',count:1,label:'',location:'',classification:{},members:[]}])}>Añadir distribución</button></div>
    <p className="sb-hint">Quitar una distribución libera sus góndolas para otra ubicación. Sus mediciones anteriores se conservan. Para disponer de más góndolas, aumenta «Cantidad de góndolas por tipo».</p>
  </fieldset>;
}
