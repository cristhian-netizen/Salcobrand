'use client';
import ShelfTypeDetails from './ShelfTypeDetails';

export default function ManualCaptureFields({types,typeId,onType,width,onWidth,count,onCount,description,onDescription,depths,onDepths,values,disabled}) {
  const shelf=types.find(type=>type.id===typeId);
  return <fieldset className="full manual-capture-fields" disabled={disabled}><legend>Ingresar medidas manualmente</legend>
    <div className="sb-form">
      <label className="full">Tipo de góndola<select value={typeId} onChange={event=>onType(event.target.value)}><option value="">Sin tipo de referencia</option>{types.map(type=><option key={type.id} value={type.id}>{type.name}</option>)}</select></label>
      {shelf && <ShelfTypeDetails shelf={shelf} title=""/>}
      <label>Góndolas consecutivas<input type="number" min="1" max="30" step="1" value={count} required onChange={event=>onCount(event.target.value)}/></label>
      <label>Ancho de la góndola en metros (opcional)<input type="number" min="0.1" max="30" step="any" value={width} onChange={event=>onWidth(event.target.value)} placeholder="Ancho de cada góndola"/></label>
      <p className="sb-hint full">{values.total===null ? 'El ancho puede quedar sin informar.' : `Ancho total del tramo: ${values.total.toLocaleString('es-CL')} m (${count} × ${width} m).`}</p>
      <label className="full">Qué estás escaneando<textarea required maxLength={1000} rows={3} value={description} onChange={event=>onDescription(event.target.value)} placeholder="Ej.: Exhibición de desodorantes junto a cajas"/></label>
      <label>Cantidad de niveles<input type="number" min="1" max="100" step="1" required value={depths.length} onChange={event=>{const number=Number(event.target.value);if(Number.isInteger(number)&&number>=1&&number<=100)onDepths(Array.from({length:number},(_,index)=>depths[index] ?? ''));}}/></label>
      {depths.map((depth,index)=><label key={index}>Profundidad nivel {index+1} (cm)<input type="number" min="0.1" max="1000" step="any" required value={depth} onChange={event=>onDepths(depths.map((value,i)=>i===index?event.target.value:value))}/></label>)}
      <p className="sb-hint full">El tipo muestra sus medidas de referencia. Ajusta las medidas a la góndola que vas a escanear.</p>
      {values.error && (description || width || Number(count)!==1) && <p className="message full" role="alert">{values.error}</p>}
    </div>
  </fieldset>;
}
