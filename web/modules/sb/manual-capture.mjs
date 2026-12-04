export function manualValues(width,count,description,depths) {
  const quantity=Number(count);
  const unit=width==='' ? null : Number(width);
  const total=unit===null?null:Math.round(unit*quantity*1000000)/1000000;
  let error='';
  if (!Number.isInteger(quantity) || quantity<1 || quantity>30) error='Indica entre 1 y 30 góndolas consecutivas.';
  else if (unit!==null && (!Number.isFinite(unit) || unit<=0 || total>30)) error='El ancho total del tramo debe ser mayor a cero y hasta 30 metros.';
  else if (!description.trim()) error='Describe qué estás escaneando.';
  const dimensions=depths.length>0 && depths.every(value=>value!=='' && Number(value)>0 && Number(value)<=1000);
  return {quantity,unit,total,error,ready:!error && dimensions};
}
