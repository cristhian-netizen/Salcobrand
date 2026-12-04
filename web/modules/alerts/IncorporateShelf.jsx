"use client";
import {useState} from 'react';
import {api,fmt} from '../../lib/sb';
import {useApi,Card,ErrorBox,Modal,Loading} from '../sb/ui';
import ShelfTypeDetails from '../sb/ShelfTypeDetails';

export default function IncorporateShelf({row,onClose}) {
  const {data,error:loadError,loading}=useApi(async()=>{
    const [types,stores]=await Promise.all([api('/api/admin/shelf-types'),api('/api/admin/stores')]);
    return {types:types.filter(t=>t.status==='Activo'),stores:stores.filter(s=>s.status==='Activo')};
  },[]);
  const [form,setForm]=useState({label:row.description.slice(0,120),location:'',type_id:'',name:'',width_cm:row.width_cm??'',height_cm:'',depths:row.depths.map(String),store_codes:[row.store_id]});
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const change=(key,value)=>setForm(previous=>({...previous,[key]:value}));
  async function save(event){
    event.preventDefault();setBusy(true);setError('');
    try{
      const body={review_version:row.review_version,label:form.label,location:form.location,store_codes:form.store_codes,type_id:form.type_id};
      if(!form.type_id)body.new_type={name:form.name,width_cm:Number(form.width_cm),height_cm:Number(form.height_cm),depths:form.depths.map(Number),kind:'Estante',status:'Activo'};
      await api('/api/manual-shelves/'+row.id+'/incorporate',{method:'POST',body});onClose();
    }catch(exception){setError(exception.message);setBusy(false);}
  }
  return <Modal title={'Incorporar góndola · Medición #'+row.id} onClose={()=>{if(!busy)onClose();}} wide>
    <ErrorBox error={error||loadError}/>{loading&&!data?<Loading/>:data&&<form onSubmit={save}>
      <Card title="Datos ingresados al escanear" subtitle={row.store_name+' · '+row.captured_by+' · '+fmt.dateTime(row.created_at)}>
        <p>{row.description}</p><dl className="manual-discovery-data"><div><dt>Góndolas consecutivas</dt><dd>{row.count}</dd></div><div><dt>Ancho por góndola</dt><dd>{row.width_cm==null?'Sin informar':row.width_cm+' cm'}</dd></div><div><dt>Categoría</dt><dd>{row.category||'Sin informar'}</dd></div><div><dt>Subcategorías</dt><dd>{row.subcategories.join(', ')||'Sin informar'}</dd></div></dl>
        <ul>{row.depths.map((d,i)=><li key={i}>Nivel {i+1} · Profundidad {d} cm</li>)}</ul>
      </Card>
      <fieldset disabled={busy} className="sb-form">
        <label className="full">Nombre de góndola en los PDV<input required maxLength={120} value={form.label} onChange={e=>change('label',e.target.value)}/></label>
        <label className="full">Ubicación / conjunto<input required maxLength={120} placeholder="Ej.: Pasillo de desodorantes" value={form.location} onChange={e=>change('location',e.target.value)}/></label>
        <label className="full">Tipo de góndola<select value={form.type_id} onChange={e=>change('type_id',e.target.value)}><option value="">Crear un nuevo tipo</option>{data.types.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        {form.type_id?<ShelfTypeDetails shelf={data.types.find(t=>t.id===form.type_id)}/>:<>
          <label>Nombre del nuevo tipo<input required maxLength={120} value={form.name} onChange={e=>change('name',e.target.value)}/></label>
          <label>Ancho del nuevo tipo (cm)<input required type="number" min="0.1" max="1000" step="any" value={form.width_cm} onChange={e=>change('width_cm',e.target.value)}/></label>
          <label>Alto del nuevo tipo (cm)<input required type="number" min="0.1" max="1000" step="any" value={form.height_cm} onChange={e=>change('height_cm',e.target.value)}/></label>
          {form.depths.map((value,index)=><label key={index}>Profundidad nivel {index+1} (cm)<input required type="number" min="0.1" max="1000" step="any" value={value} onChange={e=>change('depths',form.depths.map((v,i)=>i===index?e.target.value:v))}/></label>)}
        </>}
        <fieldset className="full ct-subcategories"><legend>Asignar a puntos de venta</legend><p className="sb-hint">Se agregarán {row.count} góndola(s) a cada PDV seleccionado. El PDV de origen es obligatorio.</p><div className="ct-subcategory-options">{data.stores.map(s=><label key={s.code}><input type="checkbox" checked={form.store_codes.includes(s.code)} disabled={s.code===row.store_id} onChange={e=>change('store_codes',e.target.checked?[...form.store_codes,s.code]:form.store_codes.filter(code=>code!==s.code))}/><span>{s.name} · {s.code}</span></label>)}</div></fieldset>
        <p className="sb-hint full">La medición quedará vinculada a la góndola registrada y mostrará su nombre. Las medidas y la evidencia originales del escaneo se conservarán.</p>
        <div className="sb-actions full"><button type="button" onClick={onClose}>Cancelar</button><button type="submit" className="action">{busy?'Incorporando…':'Incorporar y asignar góndola'}</button></div>
      </fieldset>
    </form>}
  </Modal>;
}
