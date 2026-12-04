'use client';

export default function ManualCaptureFields({width,onWidth,count,onCount,description,onDescription,depths,onDepths,values,disabled}) {
  return <fieldset className="full manual-capture-fields" disabled={disabled}><legend>Ingresar medidas manualmente</legend>
    <div className="sb-form">
      <label>Góndolas consecutivas<input type="number" min="1" max="30" step="1" value={count} required onChange={event=>onCount(event.target.value)}/></label>
      <label>Ancho de la góndola en metros (opcional)<input type="number" min="0.1" max="30" step="any" value={width} onChange={event=>onWidth(event.target.value)} placeholder="Ancho de cada góndola"/></label>
      <p className="sb-hint full">{values.total===null ? 'El ancho puede quedar sin informar.' : `Ancho total del tramo: ${values.total.toLocaleString('es-CL')} m (${count} × ${width} m).`}</p>
      <label className="full">Qué estás escaneando<textarea required maxLength={1000} rows={3} value={description} onChange={event=>onDescription(event.target.value)} placeholder="Ej.: Exhibición de desodorantes junto a cajas"/></label>
      <label>Cantidad de niveles<input type="number" min="1" max="100" step="1" required value={depths.length} onChange={event=>{const number=Number(event.target.value);if(Number.isInteger(number)&&number>=1&&number<=100)onDepths(Array.from({length:number},(_,index)=>depths[index] ?? ''));}}/></label>
      {depths.map((depth,index)=><label key={index}>Profundidad nivel {index+1} (cm)<input type="number" min="0.1" max="1000" step="any" required value={depth} onChange={event=>onDepths(depths.map((value,i)=>i===index?event.target.value:value))}/></label>)}
      <p className="sb-hint full">Ingresa las medidas de las góndolas que vas a escanear.</p>
      {values.error && (description || width || Number(count)!==1) && <p className="message full" role="alert">{values.error}</p>}
    </div>
  </fieldset>;
}
